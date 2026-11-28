"""Automated pytest suite for PMX to BPMN Converter."""

from pathlib import Path
import pytest
from lxml import etree

from app.generator.bpmn_xml import NSMAP, generate_bpmn_xml
from app.mapping.engine import map_to_bpmn
from app.parser.pmx_parser import PMXParseError, parse_pmx_bytes
from app.reporting.report import build_conversion_report
from app.validation.validator import validate_bpmn_xml

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_pm3.pmx"


def test_valid_pm3_conversion_end_to_end():
    content = FIXTURE_PATH.read_bytes()
    intermediate = parse_pmx_bytes(content)
    assert intermediate.metadata.vendor_version == "3.2.1-community"
    assert intermediate.metadata.process_name == "Sample Approval Process"
    assert len(intermediate.elements) == 6
    assert len(intermediate.flows) == 4
    assert len(intermediate.non_migratable) == 2  # 1 dynaform + 1 trigger

    mapped = map_to_bpmn(intermediate)
    xml_str = generate_bpmn_xml(mapped)
    val_issues = validate_bpmn_xml(xml_str)
    report = build_conversion_report("sample_pm3.pmx", intermediate, mapped, val_issues)

    assert report.error_count == 0
    assert report.mapped_elements == 10
    assert "dynaform" in report.non_migratable_artifacts
    assert "trigger" in report.non_migratable_artifacts
    # Orphan task should trigger a warning
    assert any(w.code == "ORPHAN_ELEMENT" for w in report.warnings)

    # Verify BPMN structure and user preference (no technical condition in sequenceFlow @name)
    root = etree.fromstring(xml_str.encode("utf-8"))
    assert len(root.xpath("//bpmn:exclusiveGateway", namespaces=NSMAP)) == 1
    assert len(root.xpath("//bpmn:parallelGateway", namespaces=NSMAP)) == 1
    assert len(root.xpath("//bpmn:userTask", namespaces=NSMAP)) == 1
    assert len(root.xpath("//bpmn:sequenceFlow[@name]", namespaces=NSMAP)) == 0
    conds = root.xpath("//bpmn:sequenceFlow/bpmn:conditionExpression", namespaces=NSMAP)
    assert len(conds) == 1
    assert conds[0].text == "@@approved == '1'"
    assert len(root.xpath("//bpmndi:BPMNShape", namespaces=NSMAP)) == 6
    assert len(root.xpath("//bpmndi:BPMNEdge", namespaces=NSMAP)) == 4


def test_empty_file_raises_parse_error():
    with pytest.raises(PMXParseError, match="empty"):
        parse_pmx_bytes(b"")


def test_invalid_xml_raises_parse_error():
    with pytest.raises(PMXParseError, match="Malformed XML"):
        parse_pmx_bytes(b"<ProcessMaker-Project><unclosed>")


def test_invalid_root_element_raises_parse_error():
    with pytest.raises(PMXParseError, match="Unsupported XML root"):
        parse_pmx_bytes(b"<OtherRoot><item/></OtherRoot>")


def test_missing_process_table_handled_gracefully():
    xml = b"""<?xml version="1.0" encoding="utf-8"?>
    <ProcessMaker-Project version="3.0">
      <definition class="BPMN">
        <table name="EVENT">
          <record><evn_uid>111</evn_uid><evn_type>START</evn_type><evn_marker>EMPTY</evn_marker></record>
        </table>
      </definition>
    </ProcessMaker-Project>"""
    intermediate = parse_pmx_bytes(xml)
    assert any(i.code == "MISSING_PROCESS_TABLE" for i in intermediate.parse_issues)
    mapped = map_to_bpmn(intermediate)
    xml_str = generate_bpmn_xml(mapped)
    assert len(validate_bpmn_xml(xml_str)) == 0


def test_unknown_gateway_not_defaulted_to_exclusive():
    xml = b"""<?xml version="1.0" encoding="utf-8"?>
    <ProcessMaker-Project version="3.0">
      <definition class="BPMN">
        <table name="GATEWAY">
          <record><gat_uid>999</gat_uid><gat_type>MYSTERY_GW</gat_type><gat_direction>DIVERGING</gat_direction></record>
        </table>
      </definition>
    </ProcessMaker-Project>"""
    intermediate = parse_pmx_bytes(xml)
    mapped = map_to_bpmn(intermediate)
    assert len(mapped.nodes) == 0
    assert mapped.unsupported_element_count == 1
    assert any(i.code == "UNSUPPORTED_GATEWAY_TYPE" for i in mapped.issues)


def test_broken_flow_reference_and_duplicate_uid():
    xml = b"""<?xml version="1.0" encoding="utf-8"?>
    <ProcessMaker-Project version="3.0">
      <definition class="BPMN">
        <table name="ACTIVITY">
          <record><act_uid>101</act_uid><act_name>Task A</act_name><act_type>TASK</act_type><act_task_type>USERTASK</act_task_type></record>
          <record><act_uid>101</act_uid><act_name>Task A Dup</act_name><act_type>TASK</act_type><act_task_type>USERTASK</act_task_type></record>
        </table>
        <table name="FLOW">
          <record>
            <flo_uid>201</flo_uid>
            <flo_type>SEQUENCE</flo_type>
            <flo_element_origin>101</flo_element_origin>
            <flo_element_dest>999_MISSING</flo_element_dest>
          </record>
        </table>
      </definition>
    </ProcessMaker-Project>"""
    intermediate = parse_pmx_bytes(xml)
    mapped = map_to_bpmn(intermediate)
    assert any(i.code == "DUPLICATE_SOURCE_UID" for i in mapped.issues)
    assert any(i.code == "BROKEN_FLOW_REFERENCE" for i in mapped.issues)
    xml_str = generate_bpmn_xml(mapped)
    assert len(validate_bpmn_xml(xml_str)) == 0
