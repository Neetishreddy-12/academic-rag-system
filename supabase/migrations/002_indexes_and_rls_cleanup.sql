CREATE INDEX IF NOT EXISTS idx_citations_chunk ON public.citations (chunk_id);
CREATE INDEX IF NOT EXISTS idx_citations_document ON public.citations (document_id);
CREATE INDEX IF NOT EXISTS idx_feedback_answer ON public.feedback (answer_id);
CREATE INDEX IF NOT EXISTS idx_queries_user ON public.queries (user_id);
CREATE INDEX IF NOT EXISTS idx_retrieval_chunk ON public.retrieval_results (chunk_id);
