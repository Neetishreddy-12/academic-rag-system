export type ApprovalStatus = "Approved" | "Pending" | "Rejected" | "Deprecated";
export type IngestionStatus = "uploaded" | "processing" | "indexed" | "failed";

export interface DocumentItem {
  document_id: string;
  title: string;
  university: string;
  category: string;
  programme: string;
  academic_year: string;
  version: string;
  source_url: string;
  effective_from?: string | null;
  effective_to?: string | null;
  approval_status: ApprovalStatus;
  file_hash: string;
  storage_path?: string | null;
  file_format: string;
  ingestion_status: IngestionStatus;
  ingestion_error?: string | null;
  chunk_count: number;
  approved_by?: string | null;
  created_at?: string | null;
}

export interface CitationItem {
  document: string;
  document_id: string;
  page: number;
  section: string;
  chunk_id: string;
  source_url?: string | null;
  version?: string | null;
  effective_from?: string | null;
  effective_to?: string | null;
  excerpt?: string | null;
  validation_status: "valid" | "invalid" | "unverified";
}

export interface ConflictDetail {
  topic: string;
  summary: string;
  sources: Array<Record<string, unknown>>;
}

export interface QueryResponse {
  query_id?: string | null;
  answer_id?: string | null;
  status: "answered" | "refused" | "clarification_required" | "partial";
  answer?: string | null;
  citations: CitationItem[];
  refusal_reason?: string | null;
  confidence_score: number;
  category?: string | null;
  rewritten_query?: string | null;
  conflict_detected: boolean;
  conflicts: ConflictDetail[];
  latency_ms: number;
  model_version: string;
}

export interface ChatTurn {
  id: string;
  question: string;
  programme: string;
  academicYear: string;
  response?: QueryResponse;
  error?: string;
  feedbackSubmitted?: "helpful" | "not_helpful";
}

export interface HealthInfo {
  status: string;
  app: string;
  approved_documents: number;
  total_documents: number;
  total_chunks: number;
  programmes: string[];
  academic_years: string[];
  supabase_configured: boolean;
  vector_store_backend: string;
  embedding_model: string;
  llm_provider: string;
}

export interface EvaluationRun {
  evaluation_id: string;
  config: Record<string, unknown>;
  metrics: Record<string, number>;
  dataset_version: string;
  created_at?: string | null;
}
