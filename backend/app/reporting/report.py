"""Structured Conversion Report Generator."""

from pydantic import BaseModel, Field
from app.mapping.engine import MappedProcess
from app.model.intermediate import ConversionIssue, IntermediateProcess, NonMigratableItem


class ConversionReport(BaseModel):
    original_filename: str
    process_name: str
    detected_pm_version: str
    schema_variant: str
    detected_tables: list[str] = Field(default_factory=list)
    detected_elements: int
    mapped_elements: int
    unsupported_elements: int
    warning_count: int
    error_count: int
    warnings: list[ConversionIssue] = Field(default_factory=list)
    errors: list[ConversionIssue] = Field(default_factory=list)
    non_migratable_artifacts: dict[str, list[NonMigratableItem]] = Field(default_factory=dict)


class ConversionResponse(BaseModel):
    success: bool
    bpmn_xml: str
    report: ConversionReport


def build_conversion_report(
    filename: str,
    intermediate: IntermediateProcess,
    mapped: MappedProcess,
    validation_issues: list[ConversionIssue],
) -> ConversionReport:
    """Compile all mapping issues, validation errors, and non-migratable items."""
    all_issues = mapped.issues + validation_issues
    warnings = [i for i in all_issues if i.severity == "warning"]
    errors = [i for i in all_issues if i.severity == "error"]

    grouped_non_migratable: dict[str, list[NonMigratableItem]] = {}
    for item in intermediate.non_migratable:
        grouped_non_migratable.setdefault(item.category, []).append(item)

    return ConversionReport(
        original_filename=filename,
        process_name=mapped.process_name,
        detected_pm_version=intermediate.metadata.vendor_version,
        schema_variant=intermediate.metadata.schema_variant.value,
        detected_tables=intermediate.detected_tables,
        detected_elements=mapped.detected_element_count,
        mapped_elements=mapped.mapped_element_count,
        unsupported_elements=mapped.unsupported_element_count,
        warning_count=len(warnings),
        error_count=len(errors),
        warnings=warnings,
        errors=errors,
        non_migratable_artifacts=grouped_non_migratable,
    )
