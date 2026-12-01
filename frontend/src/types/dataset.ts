export interface DatasetColumn {
  id: string;
  dataset_version_id: string;
  column_name: string;
  ordinal_position: number;
  data_type: string;
  semantic_type: string | null;
  is_nullable: boolean;
  profile_summary: {
    total_count: number;
    null_count: number;
    unique_count: number;
    min?: number;
    max?: number;
    mean?: number;
  } | null;
}

export interface DatasetVersion {
  id: string;
  dataset_id: string;
  version_number: number;
  parent_version_id: string | null;
  storage_uri: string;
  row_count: number;
  column_count: number;
  checksum_sha256: string;
  change_summary: string | null;
  created_at: string;
  updated_at: string;
}

export interface Dataset {
  id: string;
  name: string;
  description: string | null;
  domain: string | null;
  storage_uri: string;
  format: string;
  owner_id: string | null;
  created_at: string;
  updated_at: string;
  versions?: DatasetVersion[];
}

export interface FormulaInjectionAlert {
  row_index: number;
  column_index: number;
  value_preview: string;
}

export interface DatasetPreview {
  dataset_id: string;
  version_id: string;
  version_number: number;
  headers: string[];
  rows: (string | number | boolean | null)[][];
  total_rows: number;
  total_columns: number;
  detected_encoding: string;
  detected_delimiter: string;
  formula_injections_detected: FormulaInjectionAlert[];
}
