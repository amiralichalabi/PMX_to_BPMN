"""Detect ProcessMaker PMX XML schema variant and version."""

from lxml import etree
from app.model.intermediate import ProcessMetadata, SchemaVariant


def detect_schema(root: etree._Element) -> ProcessMetadata:
    """Inspect XML root and metadata tags to determine ProcessMaker version and schema."""
    root_tag = etree.QName(root).localname if isinstance(root.tag, str) else ""
    schema_version = root.get("version", "")

    meta_map: dict[str, str] = {}
    for meta in root.xpath("./metadata/meta"):
        key = meta.get("key")
        if key:
            meta_map[key] = (meta.text or "").strip()

    bpmn_defs = root.xpath("./definition[@class='BPMN']")
    workflow_defs = root.xpath("./definition[@class='workflow']")

    if bpmn_defs:
        variant = SchemaVariant.PM3_BPMN
    elif workflow_defs or root_tag.lower() in ("processmaker-project", "pmx"):
        variant = SchemaVariant.PM2_CLASSIC
    else:
        variant = SchemaVariant.UNKNOWN

    return ProcessMetadata(
        project_uid=meta_map.get("uid", ""),
        process_name=meta_map.get("name", "") or "Untitled Process",
        vendor_version=meta_map.get("vendor_version", "unknown"),
        vendor_version_code=meta_map.get("vendor_version_code", ""),
        schema_version=schema_version,
        schema_variant=variant,
        export_datetime=meta_map.get("export_datetime", ""),
        workspace=meta_map.get("workspace", ""),
    )
