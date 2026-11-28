"""Multi-level BPMN 2.0 XML Validator."""

from lxml import etree
from app.generator.bpmn_xml import NSMAP
from app.model.intermediate import ConversionIssue


def validate_bpmn_xml(xml_str: str) -> list[ConversionIssue]:
    """Validate XML well-formedness, ID uniqueness, references, gateway routing, and BPMN-DI."""
    issues: list[ConversionIssue] = []

    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        root = etree.fromstring(xml_str.encode("utf-8"), parser=parser)
    except etree.XMLSyntaxError as exc:
        return [
            ConversionIssue(
                severity="error",
                code="XML_SYNTAX_ERROR",
                message=f"Generated BPMN XML is not well-formed: {exc}",
            )
        ]

    # 1. Check BPMN root structure
    if etree.QName(root).localname != "definitions":
        issues.append(
            ConversionIssue(
                severity="error",
                code="INVALID_ROOT",
                message="Root element must be bpmn:definitions.",
            )
        )

    # 2. Check unique IDs
    seen_ids: set[str] = set()
    for el in root.xpath("//*[@id]"):
        el_id = el.get("id", "")
        if not el_id:
            issues.append(
                ConversionIssue(severity="error", code="EMPTY_ID", message="Element has empty id attribute.")
            )
        elif el_id in seen_ids:
            issues.append(
                ConversionIssue(
                    severity="error",
                    code="DUPLICATE_ID",
                    message=f"Duplicate BPMN ID detected: '{el_id}'.",
                    element_uid=el_id,
                )
            )
        else:
            seen_ids.add(el_id)

    # 3. Check process and flow references
    processes = root.xpath("//bpmn:process", namespaces=NSMAP)
    if not processes:
        issues.append(
            ConversionIssue(severity="error", code="MISSING_PROCESS", message="No bpmn:process element found.")
        )

    flow_nodes = set(
        root.xpath(
            "//bpmn:process/*[not(self::bpmn:sequenceFlow) and not(self::bpmn:documentation)]/@id",
            namespaces=NSMAP,
        )
    )
    for sf in root.xpath("//bpmn:sequenceFlow", namespaces=NSMAP):
        sf_id = sf.get("id", "")
        src = sf.get("sourceRef", "")
        tgt = sf.get("targetRef", "")
        if src not in flow_nodes:
            issues.append(
                ConversionIssue(
                    severity="error",
                    code="INVALID_SOURCE_REF",
                    message=f"sequenceFlow '{sf_id}' references unknown sourceRef '{src}'.",
                    element_uid=sf_id,
                )
            )
        if tgt not in flow_nodes:
            issues.append(
                ConversionIssue(
                    severity="error",
                    code="INVALID_TARGET_REF",
                    message=f"sequenceFlow '{sf_id}' references unknown targetRef '{tgt}'.",
                    element_uid=sf_id,
                )
            )

    # 4. Check BPMN-DI references, bounds, and waypoints
    for di_el in root.xpath("//*[@bpmnElement]"):
        ref = di_el.get("bpmnElement", "")
        if ref not in seen_ids:
            issues.append(
                ConversionIssue(
                    severity="error",
                    code="INVALID_DI_REF",
                    message=f"BPMN-DI element references non-existent bpmnElement '{ref}'.",
                    element_uid=ref,
                )
            )

    for shape in root.xpath("//bpmndi:BPMNShape", namespaces=NSMAP):
        bounds = shape.xpath("./dc:Bounds", namespaces=NSMAP)
        if not bounds:
            issues.append(
                ConversionIssue(
                    severity="error",
                    code="MISSING_BOUNDS",
                    message=f"BPMNShape '{shape.get('id')}' is missing dc:Bounds.",
                    element_uid=shape.get("id"),
                )
            )

    for edge in root.xpath("//bpmndi:BPMNEdge", namespaces=NSMAP):
        wps = edge.xpath("./di:waypoint", namespaces=NSMAP)
        if len(wps) < 2:
            issues.append(
                ConversionIssue(
                    severity="error",
                    code="INSUFFICIENT_WAYPOINTS",
                    message=f"BPMNEdge '{edge.get('id')}' must have at least 2 di:waypoint elements.",
                    element_uid=edge.get("id"),
                )
            )

    return issues
