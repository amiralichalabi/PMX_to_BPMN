"""Explicit, configurable semantic mapping rules from ProcessMaker to BPMN 2.0."""

# ProcessMaker EVENT (evn_type) -> BPMN 2.0 tag
EVENT_TYPE_MAP: dict[str, str] = {
    "START": "startEvent",
    "END": "endEvent",
    "INTERMEDIATE": "intermediateCatchEvent",
    "INTERMEDIATE_CATCH": "intermediateCatchEvent",
    "INTERMEDIATE_THROW": "intermediateThrowEvent",
    "BOUNDARY": "boundaryEvent",
}

# ProcessMaker EVENT marker -> BPMN 2.0 eventDefinition tag
EVENT_MARKER_MAP: dict[str, str | None] = {
    "EMPTY": None,
    "NONE": None,
    "MESSAGE": "messageEventDefinition",
    "TIMER": "timerEventDefinition",
    "ERROR": "errorEventDefinition",
    "ESCALATION": "escalationEventDefinition",
    "SIGNAL": "signalEventDefinition",
    "TERMINATE": "terminateEventDefinition",
    "CONDITIONAL": "conditionalEventDefinition",
}

# ProcessMaker ACTIVITY (act_task_type) -> BPMN 2.0 Task tag
ACTIVITY_TASK_TYPE_MAP: dict[str, str] = {
    "USERTASK": "userTask",
    "SERVICETASK": "serviceTask",
    "SCRIPTTASK": "scriptTask",
    "MANUALTASK": "manualTask",
    "BUSINESSRULETASK": "businessRuleTask",
    "SENDTASK": "sendTask",
    "RECEIVETASK": "receiveTask",
    "EMPTY": "task",
    "NONE": "task",
}

# ProcessMaker GATEWAY (gat_type) -> BPMN 2.0 Gateway tag
# IMPORTANT: Never silently default unknown gateways to exclusiveGateway.
GATEWAY_TYPE_MAP: dict[str, str] = {
    "EXCLUSIVE": "exclusiveGateway",
    "PARALLEL": "parallelGateway",
    "INCLUSIVE": "inclusiveGateway",
    "COMPLEX": "complexGateway",
    "EVENTBASED": "eventBasedGateway",
}

GATEWAY_DIRECTION_MAP: dict[str, str] = {
    "DIVERGING": "Diverging",
    "CONVERGING": "Converging",
    "MIXED": "Mixed",
    "UNSPECIFIED": "Unspecified",
}
