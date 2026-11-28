"""BPMN Diagram Interchange (BPMN-DI) Layout Generator."""

from lxml import etree

from app.config import settings
from app.mapping.engine import MappedNode, MappedProcess
from app.model.intermediate import Bounds, Waypoint

NS_BPMNDI = "http://www.omg.org/spec/BPMN/20100524/DI"
NS_DC = "http://www.omg.org/spec/DD/20100524/DC"
NS_DI = "http://www.omg.org/spec/DD/20100524/DI"


def _q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def _fallback_bounds(node: MappedNode, index: int) -> Bounds:
    col = index % 5
    row = index // 5
    x = 120.0 + col * 220.0
    y = 100.0 + row * 150.0
    if "Event" in node.bpmn_tag:
        return Bounds(x=x, y=y, width=settings.default_event_size, height=settings.default_event_size)
    if "Gateway" in node.bpmn_tag:
        return Bounds(x=x, y=y, width=settings.default_gateway_size, height=settings.default_gateway_size)
    return Bounds(x=x, y=y, width=settings.default_task_width, height=settings.default_task_height)


def _center(b: Bounds) -> Waypoint:
    return Waypoint(x=round(b.x + b.width / 2.0, 1), y=round(b.y + b.height / 2.0, 1))


def append_bpmn_di(definitions: etree._Element, mapped: MappedProcess) -> None:
    """Append BPMNDiagram, BPMNPlane, BPMNShape, and BPMNEdge elements."""
    diagram_el = etree.SubElement(
        definitions,
        _q(NS_BPMNDI, "BPMNDiagram"),
        attrib={"id": mapped.diagram_id, "name": mapped.process_name},
    )
    plane_el = etree.SubElement(
        diagram_el,
        _q(NS_BPMNDI, "BPMNPlane"),
        attrib={"id": mapped.plane_id, "bpmnElement": mapped.process_id},
    )

    resolved_bounds: dict[str, Bounds] = {}

    for idx, node in enumerate(mapped.nodes):
        bounds = node.bounds or _fallback_bounds(node, idx)
        resolved_bounds[node.bpmn_id] = bounds

        shape_attrib = {
            "id": f"BPMNShape_{node.bpmn_id}",
            "bpmnElement": node.bpmn_id,
        }
        if node.bpmn_tag == "exclusiveGateway":
            shape_attrib["isMarkerVisible"] = "true"

        shape_el = etree.SubElement(plane_el, _q(NS_BPMNDI, "BPMNShape"), attrib=shape_attrib)
        etree.SubElement(
            shape_el,
            _q(NS_DC, "Bounds"),
            attrib={
                "x": str(int(bounds.x) if bounds.x.is_integer() else bounds.x),
                "y": str(int(bounds.y) if bounds.y.is_integer() else bounds.y),
                "width": str(int(bounds.width) if bounds.width.is_integer() else bounds.width),
                "height": str(int(bounds.height) if bounds.height.is_integer() else bounds.height),
            },
        )

    for fl in mapped.flows:
        edge_el = etree.SubElement(
            plane_el,
            _q(NS_BPMNDI, "BPMNEdge"),
            attrib={
                "id": f"BPMNEdge_{fl.bpmn_id}",
                "bpmnElement": fl.bpmn_id,
            },
        )
        waypoints = fl.waypoints
        if len(waypoints) < 2:
            src_b = resolved_bounds.get(fl.source_ref)
            tgt_b = resolved_bounds.get(fl.target_ref)
            if src_b and tgt_b:
                waypoints = [_center(src_b), _center(tgt_b)]
            else:
                waypoints = [Waypoint(x=0, y=0), Waypoint(x=100, y=100)]

        for wp in waypoints:
            etree.SubElement(
                edge_el,
                _q(NS_DI, "waypoint"),
                attrib={
                    "x": str(int(wp.x) if wp.x.is_integer() else wp.x),
                    "y": str(int(wp.y) if wp.y.is_integer() else wp.y),
                },
            )
