"""Standards-compliant BPMN 2.0 XML Generator."""

from lxml import etree

from app.config import settings
from app.generator.layout import NS_BPMNDI, NS_DC, NS_DI, append_bpmn_di
from app.mapping.engine import MappedProcess

NS_BPMN = "http://www.omg.org/spec/BPMN/20100524/MODEL"
NS_XSI = "http://www.w3.org/2001/XMLSchema-instance"

NSMAP = {
    "bpmn": NS_BPMN,
    "bpmndi": NS_BPMNDI,
    "dc": NS_DC,
    "di": NS_DI,
    "xsi": NS_XSI,
}


def _q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def generate_bpmn_xml(mapped: MappedProcess) -> str:
    """Serialize a MappedProcess to pretty-printed UTF-8 BPMN 2.0 XML."""
    definitions = etree.Element(
        _q(NS_BPMN, "definitions"),
        nsmap=NSMAP,
        attrib={
            "id": mapped.definitions_id,
            "targetNamespace": "http://bpmn.io/schema/bpmn",
            "exporter": settings.app_name,
            "exporterVersion": settings.app_version,
        },
    )

    process_el = etree.SubElement(
        definitions,
        _q(NS_BPMN, "process"),
        attrib={
            "id": mapped.process_id,
            "name": mapped.process_name,
            "isExecutable": "false",
        },
    )
    etree.SubElement(process_el, _q(NS_BPMN, "documentation")).text = mapped.documentation

    for node in mapped.nodes:
        attrib = {"id": node.bpmn_id}
        if node.name:
            attrib["name"] = node.name
        if node.gateway_direction:
            attrib["gatewayDirection"] = node.gateway_direction

        el = etree.SubElement(process_el, _q(NS_BPMN, node.bpmn_tag), attrib=attrib)
        if node.documentation:
            etree.SubElement(el, _q(NS_BPMN, "documentation")).text = node.documentation

        for inc in node.incoming:
            etree.SubElement(el, _q(NS_BPMN, "incoming")).text = inc
        for out in node.outgoing:
            etree.SubElement(el, _q(NS_BPMN, "outgoing")).text = out

        if node.event_definition_tag:
            etree.SubElement(el, _q(NS_BPMN, node.event_definition_tag))

    for fl in mapped.flows:
        attrib = {
            "id": fl.bpmn_id,
            "sourceRef": fl.source_ref,
            "targetRef": fl.target_ref,
        }
        if fl.name:
            attrib["name"] = fl.name

        fl_el = etree.SubElement(process_el, _q(NS_BPMN, "sequenceFlow"), attrib=attrib)
        if fl.documentation:
            etree.SubElement(fl_el, _q(NS_BPMN, "documentation")).text = fl.documentation
        if fl.condition:
            cond_el = etree.SubElement(
                fl_el,
                _q(NS_BPMN, "conditionExpression"),
                attrib={_q(NS_XSI, "type"): "bpmn:tFormalExpression"},
            )
            cond_el.text = etree.CDATA(fl.condition)

    append_bpmn_di(definitions, mapped)

    xml_bytes = etree.tostring(
        definitions,
        pretty_print=True,
        xml_declaration=True,
        encoding="UTF-8",
    )
    return xml_bytes.decode("utf-8")
