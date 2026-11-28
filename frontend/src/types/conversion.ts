export interface ConversionIssue {
  severity: "error" | "warning" | "info";
  code: string;
  message: string;
  element_uid?: string | null;
}

export interface NonMigratableItem {
  category: string;
  uid: string;
  name: string;
  details: string;
}

export interface ConversionReport {
  original_filename: string;
  process_name: string;
  detected_pm_version: string;
  schema_variant: string;
  detected_tables: string[];
  detected_elements: number;
  mapped_elements: number;
  unsupported_elements: number;
  warning_count: number;
  error_count: number;
  warnings: ConversionIssue[];
  errors: ConversionIssue[];
  non_migratable_artifacts: Record<string, NonMigratableItem[]>;
}

export interface ConversionResponse {
  success: boolean;
  bpmn_xml: string;
  report: ConversionReport;
}
