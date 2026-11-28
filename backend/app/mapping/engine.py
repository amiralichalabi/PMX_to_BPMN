"""Semantic BPMN Mapping Engine."""

import re
from pydantic import BaseModel, Field

from app.mapping.rules import (
    ACTIVITY_TASK_TYPE_MAP,
    EVENT_MARKER_MAP,
    EVENT_TYPE_MAP,
    GATEWAY_DIRECTION_MAP,
    GATEWAY_TYPE_MAP,
)
from app.model.intermediate import (
    Bounds,
    ConversionIssue,
    ElementCategory,
    IntermediateProcess,
    Waypoint,
)


class MappedNode(BaseModel):
    bpmn_id: str
    source_uid: str
    bpmn_tag: str
    name: str = ""
    documentation: str = ""
    gateway_direction: str | None = None
    event_definition_tag: str | None = None
    bounds: Bounds | None = None
    incoming: list[str] = Field(default_factory=list)
    outgoing: list[str] = Field(default_factory=list)


class MappedFlow(BaseModel):
    bpmn_id: str
    source_uid: str
    source_ref: str
    target_ref: str
    name: str = ""  # Only populated from explicit flo_name, NEVER from technical condition
    condition: str = ""
    documentation: str = ""
    waypoints: list[Waypoint] = Field(default_factory=list)


class MappedProcess(BaseModel):
    definitions_id: str
    process_id: str
    diagram_id: str
    plane_id: str
    process_name: str
    documentation: str
    nodes: list[MappedNode] = Field(default_factory=list)
    flows: list[MappedFlow] = Field(default_factory=list)
    issues: list[ConversionIssue] = Field(default_factory=list)
    detected_element_count: int = 0
    mapped_element_count: int = 0
    unsupported_element_count: int = 0


def _safe_id(prefix: str, uid: str, used_ids: set[str]) -> str:
    clean = re.sub(r"[^A-Za-z0-9_.-]", "_", uid or "item")
    candidate = f"{prefix}_{clean}"
    if candidate not in used_ids:
        used_ids.add(candidate)
        return candidate
    idx = 2
    while f"{candidate}_{idx}" in used_ids:
        idx += 1
    final_id = f"{candidate}_{idx}"
    used_ids.add(final_id)
    return final_id


def map_to_bpmn(process: IntermediateProcess) -> MappedProcess:
    """Transform an IntermediateProcess into a semantically mapped BPMN model."""
    used_ids: set[str] = set()
    issues: list[ConversionIssue] = list(process.parse_issues)

    proj_uid = process.metadata.project_uid or "project"
    proc_uid = process.metadata.process_uid or proj_uid
    dia_uid = process.metadata.diagram_uid or proc_uid

    mapped = MappedProcess(
        definitions_id=_safe_id("Definitions", proj_uid, used_ids),
        process_id=_safe_id("Process", proc_uid, used_ids),
        diagram_id=_safe_id("BPMNDiagram", dia_uid, used_ids),
        plane_id=_safe_id("BPMNPlane", dia_uid, used_ids),
        process_name=process.metadata.process_name,
        documentation=(
            f"Converted from ProcessMaker {process.metadata.vendor_version} "
            f"(prj_uid={proj_uid}, pro_uid={proc_uid})"
        ),
        detected_element_count=len(process.elements) + len(process.flows),
    )

    uid_to_node: dict[str, MappedNode] = {}

    for el in process.elements:
        if el.source_uid in uid_to_node:
            issues.append(
                ConversionIssue(
                    severity="warning",
                    code="DUPLICATE_SOURCE_UID",
                    message=f"Duplicate source UID '{el.source_uid}' detected; skipping duplicate.",
                    element_uid=el.source_uid,
                )
            )
            mapped.unsupported_element_count += 1
            continue

        node: MappedNode | None = None

        if el.category == ElementCategory.EVENT:
            ev_key = el.source_type
            if ev_key == "INTERMEDIATE" and el.event_behavior == "THROW":
                ev_key = "INTERMEDIATE_THROW"
            bpmn_tag = EVENT_TYPE_MAP.get(ev_key)
            if not bpmn_tag:
                issues.append(
                    ConversionIssue(
                        severity="warning",
                        code="UNSUPPORTED_EVENT_TYPE",
                        message=f"Unsupported ProcessMaker event type '{el.source_type}' (uid={el.source_uid}).",
                        element_uid=el.source_uid,
                    )
                )
                mapped.unsupported_element_count += 1
                continue

            ev_def = EVENT_MARKER_MAP.get(el.source_subtype)
            if el.source_subtype not in EVENT_MARKER_MAP:
                issues.append(
                    ConversionIssue(
                        severity="warning",
                        code="UNSUPPORTED_EVENT_MARKER",
                        message=f"Unknown event marker '{el.source_subtype}' on event '{el.source_uid}'; mapped without eventDefinition.",
                        element_uid=el.source_uid,
                    )
                )

            node = MappedNode(
                bpmn_id=_safe_id("Event", el.source_uid, used_ids),
                source_uid=el.source_uid,
                bpmn_tag=bpmn_tag,
                name=el.name,
                documentation=f"Source ProcessMaker evn_uid={el.source_uid}, type={el.source_type}/{el.source_subtype}",
                event_definition_tag=ev_def,
                bounds=el.bounds,
            )

        elif el.category == ElementCategory.ACTIVITY:
            bpmn_tag = ACTIVITY_TASK_TYPE_MAP.get(el.source_subtype)
            if not bpmn_tag:
                issues.append(
                    ConversionIssue(
                        severity="warning",
                        code="AMBIGUOUS_ACTIVITY_TYPE",
                        message=f"Unknown activity subtype '{el.source_subtype}' on '{el.name or el.source_uid}'; mapped to generic bpmn:task.",
                        element_uid=el.source_uid,
                    )
                )
                bpmn_tag = "task"

            node = MappedNode(
                bpmn_id=_safe_id("Activity", el.source_uid, used_ids),
                source_uid=el.source_uid,
                bpmn_tag=bpmn_tag,
                name=el.name,
                documentation=f"Source ProcessMaker act_uid={el.source_uid}, type={el.source_type}/{el.source_subtype}",
                bounds=el.bounds,
            )

        elif el.category == ElementCategory.SUBPROCESS:
            node = MappedNode(
                bpmn_id=_safe_id("SubProcess", el.source_uid, used_ids),
                source_uid=el.source_uid,
                bpmn_tag="subProcess",
                name=el.name,
                documentation=f"Source ProcessMaker act_uid={el.source_uid}, type=SUB_PROCESS",
                bounds=el.bounds,
            )

        elif el.category == ElementCategory.GATEWAY:
            bpmn_tag = GATEWAY_TYPE_MAP.get(el.source_type)
            if not bpmn_tag:
                issues.append(
                    ConversionIssue(
                        severity="warning",
                        code="UNSUPPORTED_GATEWAY_TYPE",
                        message=f"Unsupported gateway type '{el.source_type}' (uid={el.source_uid}); skipped rather than defaulting to ExclusiveGateway.",
                        element_uid=el.source_uid,
                    )
                )
                mapped.unsupported_element_count += 1
                continue

            direction = GATEWAY_DIRECTION_MAP.get(el.gateway_direction, "Unspecified")
            node = MappedNode(
                bpmn_id=_safe_id("Gateway", el.source_uid, used_ids),
                source_uid=el.source_uid,
                bpmn_tag=bpmn_tag,
                name=el.name,
                gateway_direction=direction,
                documentation=f"Source ProcessMaker gat_uid={el.source_uid}, type={el.source_type}/{el.gateway_direction}",
                bounds=el.bounds,
            )
        else:
            issues.append(
                ConversionIssue(
                    severity="warning",
                    code="UNSUPPORTED_ELEMENT",
                    message=f"Unsupported element category '{el.category}' (uid={el.source_uid}).",
                    element_uid=el.source_uid,
                )
            )
            mapped.unsupported_element_count += 1
            continue

        if node:
            uid_to_node[el.source_uid] = node
            mapped.nodes.append(node)
            mapped.mapped_element_count += 1

    # Map sequence flows
    for fl in process.flows:
        if fl.flow_type not in ("SEQUENCE", ""):
            issues.append(
                ConversionIssue(
                    severity="warning",
                    code="UNSUPPORTED_FLOW_TYPE",
                    message=f"Flow '{fl.source_uid}' has unsupported type '{fl.flow_type}'; skipped.",
                    element_uid=fl.source_uid,
                )
            )
            mapped.unsupported_element_count += 1
            continue

        src_node = uid_to_node.get(fl.origin_uid)
        tgt_node = uid_to_node.get(fl.dest_uid)
        if not src_node or not tgt_node:
            issues.append(
                ConversionIssue(
                    severity="warning",
                    code="BROKEN_FLOW_REFERENCE",
                    message=(
                        f"Flow '{fl.source_uid}' references missing element "
                        f"(origin={fl.origin_uid}, dest={fl.dest_uid}); skipped."
                    ),
                    element_uid=fl.source_uid,
                )
            )
            mapped.unsupported_element_count += 1
            continue

        flow_id = _safe_id("Flow", fl.source_uid, used_ids)
        # User preference: keep technical conditions in conditionExpression only,
        # NOT in sequenceFlow @name. Only use explicit flo_name if non-empty.
        mapped_flow = MappedFlow(
            bpmn_id=flow_id,
            source_uid=fl.source_uid,
            source_ref=src_node.bpmn_id,
            target_ref=tgt_node.bpmn_id,
            name=fl.name,
            condition=fl.condition,
            documentation=f"Source ProcessMaker flo_uid={fl.source_uid}",
            waypoints=fl.waypoints,
        )
        src_node.outgoing.append(flow_id)
        tgt_node.incoming.append(flow_id)
        mapped.flows.append(mapped_flow)
        mapped.mapped_element_count += 1

    # Detect isolated / orphan elements
    for node in mapped.nodes:
        if not node.incoming and not node.outgoing:
            issues.append(
                ConversionIssue(
                    severity="warning",
                    code="ORPHAN_ELEMENT",
                    message=f"Element '{node.name or node.bpmn_id}' has no incoming or outgoing sequence flows.",
                    element_uid=node.source_uid,
                )
            )

    mapped.issues = issues
    return mapped
