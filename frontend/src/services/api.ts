import type {
  ApprovalStatus,
  DocumentItem,
  EvaluationRun,
  HealthInfo,
  QueryResponse,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api";

async function parseJson<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    const body = await resp.text();
    throw new Error(body || `Request failed with status ${resp.status}`);
  }
  return (await resp.json()) as T;
}

export async function fetchHealth(): Promise<HealthInfo> {
  return parseJson<HealthInfo>(await fetch(`${API_BASE}/health`));
}

export async function fetchDocuments(adminToken?: string): Promise<DocumentItem[]> {
  const url = adminToken
    ? `${API_BASE}/documents?include_unapproved=true`
    : `${API_BASE}/documents`;
  const headers: Record<string, string> = adminToken ? { "X-Admin-Token": adminToken } : {};
  return parseJson<DocumentItem[]>(await fetch(url, { headers }));
}

export async function askAssistant(payload: {
  question: string;
  programme?: string;
  academic_year?: string;
  category?: string;
  retrieval_config?: string;
}): Promise<QueryResponse> {
  const resp = await fetch(`${API_BASE}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<QueryResponse>(resp);
}

export async function submitFeedback(payload: {
  answer_id: string;
  rating: "helpful" | "not_helpful";
  issue_type?: string;
  comment?: string;
}): Promise<void> {
  await parseJson(
    await fetch(`${API_BASE}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    })
  );
}

export async function uploadDocument(formData: FormData, adminToken: string): Promise<DocumentItem> {
  const resp = await fetch(`${API_BASE}/documents`, {
    method: "POST",
    headers: { "X-Admin-Token": adminToken },
    body: formData,
  });
  return parseJson<DocumentItem>(resp);
}

export async function updateDocumentStatus(
  docId: string,
  approval_status: ApprovalStatus,
  adminToken: string
): Promise<DocumentItem> {
  const resp = await fetch(`${API_BASE}/documents/${docId}/status`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      "X-Admin-Token": adminToken,
    },
    body: JSON.stringify({ approval_status, approved_by: "admin" }),
  });
  return parseJson<DocumentItem>(resp);
}

export async function triggerIngestion(
  docId: string,
  config: { chunk_strategy: string; chunk_size: number; chunk_overlap: number },
  adminToken: string
): Promise<{ message: string; chunk_count: number }> {
  const resp = await fetch(`${API_BASE}/ingestion/${docId}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Admin-Token": adminToken,
    },
    body: JSON.stringify(config),
  });
  return parseJson(resp);
}

export async function fetchEvaluations(): Promise<EvaluationRun[]> {
  return parseJson<EvaluationRun[]>(await fetch(`${API_BASE}/evaluation`));
}

export async function runEvaluation(
  payload: {
    experiment_name?: string;
    chunk_strategy: string;
    chunk_size: number;
    chunk_overlap: number;
    retrieval_config: string;
    max_questions?: number;
  },
  adminToken: string
): Promise<EvaluationRun> {
  const resp = await fetch(`${API_BASE}/evaluation/run`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Admin-Token": adminToken,
    },
    body: JSON.stringify(payload),
  });
  return parseJson<EvaluationRun>(resp);
}
