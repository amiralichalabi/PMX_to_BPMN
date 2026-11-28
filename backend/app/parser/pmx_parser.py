"""Secure, version-aware ProcessMaker PMX XML parser.

Security guarantees:
- External entity resolution (XXE) is disabled.
- Network access during XML parsing is disabled.
- Embedded PHP triggers and DynaForm JS scripts are never executed.
"""

import json
import re
from lxml import etree

from app.model.intermediate import (
    Bounds,
    ConversionIssue,
    ElementCategory,
    IntermediateElement,
    IntermediateFlow,
    IntermediateProcess,
    NonMigratableItem,
    SchemaVariant,
    Waypoint,
)
from app.parser.schema_detector import detect_schema


class PMXParseError(Exception):
    """Raised when the uploaded file is empty, malformed, or not a PMX XML."""


def _text(record: etree._Element, tag: str, default: str = "") -> str:
    el = record.find(tag)
    if el is None or el.text is None:
        return default
    return el.text.strip()


def _float(record: etree._Element, tag: str) -> float | None:
    val = _text(record, tag)
    if not val:
        return None
    try:
        return float(val)
    except ValueError:
        return None


def _parse_bounds_from_record(record: etree._Element) -> Bounds | None:
    x = _float(record, "bou_x")
    y = _float(record, "bou_y")
    w = _float(record, "bou_width")
    h = _float(record, "bou_height")
    if None not in (x, y, w, h):
        return Bounds(x=x, y=y, width=w, height=h)
    return None


def _parse_waypoints(record: etree._Element) -> list[Waypoint]:
    state_raw = _text(record, "flo_state")
    waypoints: list[Waypoint] = []
    if state_raw:
        try:
            pts = json.loads(state_raw)
            if isinstance(pts, list):
                for pt in pts:
                    if isinstance(pt, dict) and "x" in pt and "y" in pt:
                        waypoints.append(Waypoint(x=float(pt["x"]), y=float(pt["y"])))
        except (json.JSONDecodeError, ValueError, TypeError):
            pass

    if len(waypoints) < 2:
        x1, y1 = _float(record, "flo_x1"), _float(record, "flo_y1")
        x2, y2 = _float(record, "flo_x2"), _float(record, "flo_y2")
        if None not in (x1, y1, x2, y2):
            waypoints = [Waypoint(x=x1, y=y1), Waypoint(x=x2, y=y2)]
    return waypoints


def _clean_whitespace(val: str) -> str:
    return re.sub(r"\s+", " ", val).strip()


def parse_pmx_bytes(content: bytes) -> IntermediateProcess:
    """Parse raw PMX XML bytes into an IntermediateProcess."""
    if not content or not content.strip():
        raise PMXParseError("Uploaded file is empty.")

    # Strict secure XML parser: no XXE, no DTD loading, no network access
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        dtd_validation=False,
        load_dtd=False,
        huge_tree=False,
    )

    try:
        root = etree.fromstring(content, parser=parser)
    except etree.XMLSyntaxError as exc:
        raise PMXParseError(f"Malformed XML: {exc}") from exc

    root_tag = etree.QName(root).localname if isinstance(root.tag, str) else ""
    if root_tag.lower() not in ("processmaker-project", "pmx"):
        raise PMXParseError(
            f"Unsupported XML root element '<{root_tag}>'. Expected '<ProcessMaker-Project>'."
        )

    metadata = detect_schema(root)
    result = IntermediateProcess(metadata=metadata)

    # Collect all table names for reporting
    for tbl in root.xpath(".//table[@name]"):
        tname = tbl.get("name", "")
        if tname:
            result.detected_tables.append(tname)

    if metadata.schema_variant == SchemaVariant.PM3_BPMN:
        _parse_pm3_bpmn(root, result)
        _parse_workflow_artifacts(root, result)
    elif metadata.schema_variant == SchemaVariant.PM2_CLASSIC:
        result.parse_issues.append(
            ConversionIssue(
                severity="warning",
                code="PM2_CLASSIC_SCHEMA",
                message="ProcessMaker 2.x classic schema detected (no BPMN definition block). Attempting fallback extraction from workflow tables.",
            )
        )
        _parse_pm2_classic(root, result)
        _parse_workflow_artifacts(root, result)
    else:
        raise PMXParseError("Unable to identify a valid ProcessMaker BPMN or workflow definition.")

    return result


def _get_table_records(parent: etree._Element, table_name: str) -> list[etree._Element]:
    return parent.xpath(f"./table[@name='{table_name}']/record")


def _parse_pm3_bpmn(root: etree._Element, result: IntermediateProcess) -> None:
    bpmn_defs = root.xpath("./definition[@class='BPMN']")
    if not bpmn_defs:
        result.parse_issues.append(
            ConversionIssue(
                severity="error",
                code="MISSING_BPMN_DEFINITION",
                message="Missing <definition class='BPMN'> block.",
            )
        )
        return

    bpmn_def = bpmn_defs[0]

    # Process & Diagram metadata
    proc_records = _get_table_records(bpmn_def, "PROCESS")
    if proc_records:
        rec = proc_records[0]
        result.metadata.process_uid = _text(rec, "pro_uid") or result.metadata.project_uid
        result.metadata.diagram_uid = _text(rec, "dia_uid")
        pro_name = _clean_whitespace(_text(rec, "pro_name"))
        if pro_name:
            result.metadata.process_name = pro_name
    else:
        result.parse_issues.append(
            ConversionIssue(
                severity="warning",
                code="MISSING_PROCESS_TABLE",
                message="PROCESS table is empty or missing; using project metadata.",
            )
        )
        result.metadata.process_uid = result.metadata.project_uid or "default_process"

    if not result.metadata.diagram_uid:
        dia_records = _get_table_records(bpmn_def, "DIAGRAM")
        if dia_records:
            result.metadata.diagram_uid = _text(dia_records[0], "dia_uid")

    # Index standalone BOUND table by element_uid
    bounds_map: dict[str, Bounds] = {}
    for rec in _get_table_records(bpmn_def, "BOUND"):
        el_uid = _text(rec, "element_uid")
        b = _parse_bounds_from_record(rec)
        if el_uid and b:
            bounds_map[el_uid] = b

    # Parse EVENT
    for rec in _get_table_records(bpmn_def, "EVENT"):
        uid = _text(rec, "evn_uid")
        if not uid:
            result.parse_issues.append(
                ConversionIssue(severity="warning", code="MISSING_UID", message="Skipped EVENT record without evn_uid.")
            )
            continue
        bounds = _parse_bounds_from_record(rec) or bounds_map.get(uid)
        result.elements.append(
            IntermediateElement(
                source_uid=uid,
                name=_clean_whitespace(_text(rec, "evn_name")),
                category=ElementCategory.EVENT,
                source_type=_text(rec, "evn_type").upper(),
                source_subtype=_text(rec, "evn_marker").upper() or "EMPTY",
                event_behavior=_text(rec, "evn_behavior").upper(),
                is_interrupting=_text(rec, "evn_is_interrupting", "1") == "1",
                bounds=bounds,
                properties={
                    "attached_to": _text(rec, "evn_attached_to"),
                    "message": _text(rec, "evn_message"),
                    "time_date": _text(rec, "evn_time_date"),
                    "time_cycle": _text(rec, "evn_time_cycle"),
                    "time_duration": _text(rec, "evn_time_duration"),
                },
            )
        )

    # Parse ACTIVITY
    for rec in _get_table_records(bpmn_def, "ACTIVITY"):
        uid = _text(rec, "act_uid")
        if not uid:
            result.parse_issues.append(
                ConversionIssue(severity="warning", code="MISSING_UID", message="Skipped ACTIVITY record without act_uid.")
            )
            continue
        act_type = _text(rec, "act_type").upper()
        act_task_type = _text(rec, "act_task_type").upper() or "EMPTY"
        is_sub = act_type == "SUB_PROCESS"
        bounds = _parse_bounds_from_record(rec) or bounds_map.get(uid)
        result.elements.append(
            IntermediateElement(
                source_uid=uid,
                name=_clean_whitespace(_text(rec, "act_name")),
                category=ElementCategory.SUBPROCESS if is_sub else ElementCategory.ACTIVITY,
                source_type=act_type,
                source_subtype=act_task_type,
                is_subprocess=is_sub,
                bounds=bounds,
                properties={
                    "loop_type": _text(rec, "act_loop_type"),
                    "is_for_compensation": _text(rec, "act_is_for_compensation") == "1",
                    "default_flow": _text(rec, "act_default_flow"),
                },
            )
        )

    # Parse GATEWAY
    for rec in _get_table_records(bpmn_def, "GATEWAY"):
        uid = _text(rec, "gat_uid")
        if not uid:
            result.parse_issues.append(
                ConversionIssue(severity="warning", code="MISSING_UID", message="Skipped GATEWAY record without gat_uid.")
            )
            continue
        bounds = _parse_bounds_from_record(rec) or bounds_map.get(uid)
        result.elements.append(
            IntermediateElement(
                source_uid=uid,
                name=_clean_whitespace(_text(rec, "gat_name")),
                category=ElementCategory.GATEWAY,
                source_type=_text(rec, "gat_type").upper(),
                source_subtype=_text(rec, "gat_event_gateway_type").upper(),
                gateway_direction=_text(rec, "gat_direction").upper(),
                bounds=bounds,
                properties={
                    "default_flow": _text(rec, "gat_default_flow"),
                    "instantiate": _text(rec, "gat_instantiate") == "1",
                },
            )
        )

    # Parse FLOW
    for rec in _get_table_records(bpmn_def, "FLOW"):
        uid = _text(rec, "flo_uid")
        origin = _text(rec, "flo_element_origin")
        dest = _text(rec, "flo_element_dest")
        if not uid or not origin or not dest:
            result.parse_issues.append(
                ConversionIssue(
                    severity="warning",
                    code="INCOMPLETE_FLOW",
                    message=f"Skipped FLOW record (uid={uid}) due to missing origin or destination.",
                    element_uid=uid or None,
                )
            )
            continue
        result.flows.append(
            IntermediateFlow(
                source_uid=uid,
                name=_clean_whitespace(_text(rec, "flo_name")),
                flow_type=_text(rec, "flo_type").upper() or "SEQUENCE",
                origin_uid=origin,
                dest_uid=dest,
                condition=_text(rec, "flo_condition"),
                waypoints=_parse_waypoints(rec),
                properties={
                    "origin_type": _text(rec, "flo_element_origin_type"),
                    "dest_type": _text(rec, "flo_element_dest_type"),
                    "position": _text(rec, "flo_position"),
                },
            )
        )


def _parse_pm2_classic(root: etree._Element, result: IntermediateProcess) -> None:
    """Fallback extractor for classic ProcessMaker 2.x workflow-only exports."""
    wf_defs = root.xpath("./definition[@class='workflow']")
    if not wf_defs:
        return
    wf_def = wf_defs[0]

    for rec in _get_table_records(wf_def, "tasks"):
        uid = _text(rec, "tas_uid")
        if not uid:
            continue
        x = _float(rec, "tas_posx") or 100.0
        y = _float(rec, "tas_posy") or 100.0
        w = _float(rec, "tas_width") or 120.0
        h = _float(rec, "tas_height") or 70.0
        result.elements.append(
            IntermediateElement(
                source_uid=uid,
                name=_clean_whitespace(_text(rec, "tas_title")),
                category=ElementCategory.ACTIVITY,
                source_type="TASK",
                source_subtype="USERTASK",
                bounds=Bounds(x=x, y=y, width=w, height=h),
            )
        )


def _parse_workflow_artifacts(root: etree._Element, result: IntermediateProcess) -> None:
    """Extract non-migratable ProcessMaker workflow artifacts safely (never executing code)."""
    wf_defs = root.xpath("./definition[@class='workflow']")
    if not wf_defs:
        return
    wf_def = wf_defs[0]

    # DynaForms (metadata only; never execute embedded JS/HTML)
    for rec in _get_table_records(wf_def, "dynaforms"):
        result.non_migratable.append(
            NonMigratableItem(
                category="dynaform",
                uid=_text(rec, "dyn_uid"),
                name=_text(rec, "dyn_title") or "Unnamed DynaForm",
                details=f"type={_text(rec, 'dyn_type')}, version={_text(rec, 'dyn_version')}",
            )
        )

    # PHP Triggers (metadata only; strictly never executed)
    for tbl_name in ("triggers", "TRIGGERS"):
        for rec in _get_table_records(wf_def, tbl_name):
            result.non_migratable.append(
                NonMigratableItem(
                    category="trigger",
                    uid=_text(rec, "tri_uid"),
                    name=_text(rec, "tri_title") or "Unnamed PHP Trigger",
                    details="PHP script trigger (not executed; requires manual migration)",
                )
            )

    # Steps
    for tbl_name in ("steps", "STEP"):
        for rec in _get_table_records(wf_def, tbl_name):
            result.non_migratable.append(
                NonMigratableItem(
                    category="step",
                    uid=_text(rec, "step_uid"),
                    name=_text(rec, "step_type_obj") or "Step",
                    details=f"task={_text(rec, 'tas_uid')}, mode={_text(rec, 'step_mode')}",
                )
            )

    # Process Variables
    for tbl_name in ("process_variables", "PROCESS_VARIABLES"):
        for rec in _get_table_records(wf_def, tbl_name):
            result.non_migratable.append(
                NonMigratableItem(
                    category="variable",
                    uid=_text(rec, "var_uid"),
                    name=_text(rec, "var_name") or "Variable",
                    details=f"type={_text(rec, 'var_field_type')}",
                )
            )

    # Task Assignments
    for rec in _get_table_records(wf_def, "tasks"):
        assign_type = _text(rec, "tas_assign_type")
        if assign_type:
            result.non_migratable.append(
                NonMigratableItem(
                    category="assignment",
                    uid=_text(rec, "tas_uid"),
                    name=_clean_whitespace(_text(rec, "tas_title")),
                    details=f"assign_type={assign_type}",
                )
            )
