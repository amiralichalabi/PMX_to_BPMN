"""Version-independent Intermediate Process Model using Pydantic v2."""

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class SchemaVariant(str, Enum):
    PM3_BPMN = "pm3_bpmn"
    PM2_CLASSIC = "pm2_classic"
    UNKNOWN = "unknown"


class ElementCategory(str, Enum):
    EVENT = "event"
    ACTIVITY = "activity"
    GATEWAY = "gateway"
    SUBPROCESS = "subprocess"
    PARTICIPANT = "participant"
    LANE = "lane"
    ARTIFACT = "artifact"
    UNKNOWN = "unknown"


class Bounds(BaseModel):
    x: float
    y: float
    width: float
    height: float


class Waypoint(BaseModel):
    x: float
    y: float


class ProcessMetadata(BaseModel):
    project_uid: str = ""
    process_uid: str = ""
    diagram_uid: str = ""
    process_name: str = "Untitled Process"
    vendor_version: str = "unknown"
    vendor_version_code: str = ""
    schema_version: str = ""
    schema_variant: SchemaVariant = SchemaVariant.UNKNOWN
    export_datetime: str = ""
    workspace: str = ""


class IntermediateElement(BaseModel):
    source_uid: str
    bpmn_id: str = ""
    name: str = ""
    category: ElementCategory
    source_type: str = ""
    source_subtype: str = ""
    gateway_direction: str = ""
    event_behavior: str = ""
    is_interrupting: bool = True
    is_subprocess: bool = False
    bounds: Bounds | None = None
    properties: dict[str, Any] = Field(default_factory=dict)


class IntermediateFlow(BaseModel):
    source_uid: str
    bpmn_id: str = ""
    name: str = ""
    flow_type: str = "SEQUENCE"
    origin_uid: str
    dest_uid: str
    condition: str = ""
    waypoints: list[Waypoint] = Field(default_factory=list)
    properties: dict[str, Any] = Field(default_factory=dict)


class NonMigratableItem(BaseModel):
    category: str  # dynaform, trigger, step, variable, assignment, route, permission
    uid: str = ""
    name: str = ""
    details: str = ""


class ConversionIssue(BaseModel):
    severity: str  # "error" | "warning" | "info"
    code: str
    message: str
    element_uid: str | None = None


class IntermediateProcess(BaseModel):
    metadata: ProcessMetadata = Field(default_factory=ProcessMetadata)
    elements: list[IntermediateElement] = Field(default_factory=list)
    flows: list[IntermediateFlow] = Field(default_factory=list)
    non_migratable: list[NonMigratableItem] = Field(default_factory=list)
    detected_tables: list[str] = Field(default_factory=list)
    parse_issues: list[ConversionIssue] = Field(default_factory=list)
