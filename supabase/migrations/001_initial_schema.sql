-- ============================================================================
-- Academic Intelligence Assistant — Supabase PostgreSQL + pgvector Schema
-- Covers SRS v1.0 Section 7 & Agent Context Document Section 16
-- ============================================================================

-- Extensions (installed in extensions schema per Supabase security best practices)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS "pgcrypto" WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS "vector" WITH SCHEMA extensions;

-- ----------------------------------------------------------------------------
-- 1. User Profiles (Student vs Administrator RBAC synced with Supabase Auth)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
    programme TEXT,
    academic_year TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 2. Documents Registry (Governance + Version Lifecycle)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.documents (
    document_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    university TEXT NOT NULL DEFAULT 'Lovely Professional University',
    category TEXT NOT NULL CHECK (
        category IN (
            'Academic Regulations',
            'Attendance',
            'Examination Rules',
            'Syllabus',
            'Course Structures',
            'Academic Calendar'
        )
    ),
    programme TEXT NOT NULL,
    academic_year TEXT NOT NULL,
    version TEXT NOT NULL DEFAULT '1.0',
    source_url TEXT NOT NULL,
    effective_from DATE,
    effective_to DATE,
    approval_status TEXT NOT NULL DEFAULT 'Pending' CHECK (
        approval_status IN ('Approved', 'Pending', 'Rejected', 'Deprecated')
    ),
    file_hash TEXT NOT NULL UNIQUE,
    storage_path TEXT,
    file_format TEXT NOT NULL DEFAULT 'pdf',
    ingestion_status TEXT NOT NULL DEFAULT 'uploaded' CHECK (
        ingestion_status IN ('uploaded', 'processing', 'indexed', 'failed')
    ),
    ingestion_error TEXT,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    uploaded_by TEXT,
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_documents_filter
    ON public.documents (approval_status, programme, academic_year, category);

-- ----------------------------------------------------------------------------
-- 3. Chunks Table (Text + Metadata + pgvector + Full-Text Search)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES public.documents(document_id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    page_start INTEGER NOT NULL DEFAULT 1,
    page_end INTEGER NOT NULL DEFAULT 1,
    section TEXT NOT NULL DEFAULT 'General',
    parent_chunk_id TEXT,
    token_count INTEGER NOT NULL DEFAULT 0,
    chunk_strategy TEXT NOT NULL DEFAULT 'section_aware',
    embedding_model TEXT NOT NULL DEFAULT 'all-MiniLM-L6-v2',
    embedding extensions.vector(384),
    fts tsvector GENERATED ALWAYS AS (to_tsvector('english', coalesce(section, '') || ' ' || content)) STORED,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chunks_document ON public.chunks (document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_fts ON public.chunks USING GIN (fts);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON public.chunks USING ivfflat (embedding extensions.vector_cosine_ops) WITH (lists = 50);

-- ----------------------------------------------------------------------------
-- 4. Queries, Retrieval Results, Answers, Citations & Feedback
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.queries (
    query_id TEXT PRIMARY KEY,
    user_id UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    question TEXT NOT NULL,
    rewritten_question TEXT,
    category TEXT,
    programme TEXT,
    academic_year TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.retrieval_results (
    retrieval_id TEXT PRIMARY KEY,
    query_id TEXT NOT NULL REFERENCES public.queries(query_id) ON DELETE CASCADE,
    chunk_id TEXT NOT NULL REFERENCES public.chunks(chunk_id) ON DELETE CASCADE,
    retrieval_method TEXT NOT NULL,
    retrieval_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    reranker_score DOUBLE PRECISION,
    rank INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_retrieval_query ON public.retrieval_results (query_id);

CREATE TABLE IF NOT EXISTS public.answers (
    answer_id TEXT PRIMARY KEY,
    query_id TEXT NOT NULL REFERENCES public.queries(query_id) ON DELETE CASCADE,
    answer_text TEXT,
    answer_status TEXT NOT NULL CHECK (answer_status IN ('answered', 'refused', 'clarification_required', 'partial')),
    refusal_reason TEXT,
    confidence_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    conflict_detected BOOLEAN NOT NULL DEFAULT FALSE,
    model_version TEXT NOT NULL,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_answers_query ON public.answers (query_id);

CREATE TABLE IF NOT EXISTS public.citations (
    citation_id TEXT PRIMARY KEY,
    answer_id TEXT NOT NULL REFERENCES public.answers(answer_id) ON DELETE CASCADE,
    document_id TEXT NOT NULL REFERENCES public.documents(document_id) ON DELETE CASCADE,
    chunk_id TEXT NOT NULL REFERENCES public.chunks(chunk_id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL,
    section TEXT NOT NULL,
    excerpt TEXT,
    validation_status TEXT NOT NULL DEFAULT 'valid' CHECK (validation_status IN ('valid', 'invalid', 'unverified'))
);

CREATE INDEX IF NOT EXISTS idx_citations_answer ON public.citations (answer_id);

CREATE TABLE IF NOT EXISTS public.feedback (
    feedback_id TEXT PRIMARY KEY,
    answer_id TEXT NOT NULL REFERENCES public.answers(answer_id) ON DELETE CASCADE,
    rating TEXT NOT NULL CHECK (rating IN ('helpful', 'not_helpful')),
    issue_type TEXT,
    comment TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 5. Audit Logs & Reproducible Evaluation Runs
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.audit_logs (
    log_id TEXT PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    target_id TEXT,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.evaluation_runs (
    evaluation_id TEXT PRIMARY KEY,
    config JSONB NOT NULL,
    metrics JSONB NOT NULL,
    retrieval_results JSONB NOT NULL DEFAULT '[]'::jsonb,
    dataset_version TEXT NOT NULL DEFAULT 'v1.0',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 6. Hybrid Search RPC Function (pgvector Dense + Postgres FTS + RRF)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.hybrid_search_chunks(
    query_text TEXT,
    query_embedding extensions.vector(384),
    filter_programme TEXT DEFAULT NULL,
    filter_academic_year TEXT DEFAULT NULL,
    filter_category TEXT DEFAULT NULL,
    match_count INTEGER DEFAULT 10,
    rrf_k INTEGER DEFAULT 60
)
RETURNS TABLE (
    chunk_id TEXT,
    document_id TEXT,
    document_title TEXT,
    source_url TEXT,
    category TEXT,
    programme TEXT,
    academic_year TEXT,
    version TEXT,
    effective_from DATE,
    effective_to DATE,
    page_start INTEGER,
    page_end INTEGER,
    section TEXT,
    parent_chunk_id TEXT,
    content TEXT,
    dense_score DOUBLE PRECISION,
    bm25_score DOUBLE PRECISION,
    rrf_score DOUBLE PRECISION
)
LANGUAGE sql STABLE
SET search_path = public, extensions
AS $$
WITH approved_chunks AS (
    SELECT
        c.chunk_id,
        c.document_id,
        d.title AS document_title,
        d.source_url,
        d.category,
        d.programme,
        d.academic_year,
        d.version,
        d.effective_from,
        d.effective_to,
        c.page_start,
        c.page_end,
        c.section,
        c.parent_chunk_id,
        c.content,
        c.embedding,
        c.fts
    FROM public.chunks c
    JOIN public.documents d ON d.document_id = c.document_id
    WHERE d.approval_status = 'Approved'
      AND (filter_programme IS NULL OR d.programme = filter_programme OR d.programme = 'All Programmes')
      AND (filter_academic_year IS NULL OR d.academic_year = filter_academic_year)
      AND (filter_category IS NULL OR d.category = filter_category)
),
dense_ranked AS (
    SELECT
        chunk_id,
        1.0 - (embedding <=> query_embedding) AS score,
        ROW_NUMBER() OVER (ORDER BY embedding <=> query_embedding ASC) AS rnk
    FROM approved_chunks
    WHERE query_embedding IS NOT NULL AND embedding IS NOT NULL
    LIMIT match_count * 3
),
fts_ranked AS (
    SELECT
        chunk_id,
        ts_rank_cd(fts, websearch_to_tsquery('english', query_text)) AS score,
        ROW_NUMBER() OVER (ORDER BY ts_rank_cd(fts, websearch_to_tsquery('english', query_text)) DESC) AS rnk
    FROM approved_chunks
    WHERE query_text IS NOT NULL
      AND fts @@ websearch_to_tsquery('english', query_text)
    LIMIT match_count * 3
),
combined AS (
    SELECT
        ac.chunk_id,
        COALESCE(dr.score, 0.0) AS dense_score,
        COALESCE(fr.score, 0.0) AS bm25_score,
        COALESCE(1.0 / (rrf_k + dr.rnk), 0.0) + COALESCE(1.0 / (rrf_k + fr.rnk), 0.0) AS rrf_score
    FROM approved_chunks ac
    LEFT JOIN dense_ranked dr ON dr.chunk_id = ac.chunk_id
    LEFT JOIN fts_ranked fr ON fr.chunk_id = ac.chunk_id
    WHERE dr.chunk_id IS NOT NULL OR fr.chunk_id IS NOT NULL
)
SELECT
    ac.chunk_id,
    ac.document_id,
    ac.document_title,
    ac.source_url,
    ac.category,
    ac.programme,
    ac.academic_year,
    ac.version,
    ac.effective_from,
    ac.effective_to,
    ac.page_start,
    ac.page_end,
    ac.section,
    ac.parent_chunk_id,
    ac.content,
    cb.dense_score,
    cb.bm25_score,
    cb.rrf_score
FROM combined cb
JOIN approved_chunks ac ON ac.chunk_id = cb.chunk_id
ORDER BY cb.rrf_score DESC
LIMIT match_count;
$$;

-- ----------------------------------------------------------------------------
-- 7. Row Level Security (RLS) Policies
-- ----------------------------------------------------------------------------
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.queries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.retrieval_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.citations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evaluation_runs ENABLE ROW LEVEL SECURITY;

-- Profiles: users read own profile; admins manage profiles
CREATE POLICY "Users read own profile"
    ON public.profiles FOR SELECT
    TO authenticated
    USING ((select auth.uid()) = id);

-- Documents & Chunks: students & public read ONLY Approved documents
CREATE POLICY "Read approved documents"
    ON public.documents FOR SELECT
    USING (
        approval_status = 'Approved'
        OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin')
    );

CREATE POLICY "Admin insert documents"
    ON public.documents FOR INSERT
    TO authenticated
    WITH CHECK (EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'));

CREATE POLICY "Admin update documents"
    ON public.documents FOR UPDATE
    TO authenticated
    USING (EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'))
    WITH CHECK (EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'));

CREATE POLICY "Admin delete documents"
    ON public.documents FOR DELETE
    TO authenticated
    USING (EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'));

CREATE POLICY "Read approved chunks"
    ON public.chunks FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.documents d
            WHERE d.document_id = chunks.document_id
              AND (d.approval_status = 'Approved' OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'))
        )
    );

CREATE POLICY "Admin manage chunks"
    ON public.chunks FOR ALL
    TO authenticated
    USING (EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'))
    WITH CHECK (EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'));

-- Queries, Retrieval Results, Answers, Citations: user owns own queries or admin reads all
CREATE POLICY "Users read own queries"
    ON public.queries FOR SELECT
    TO authenticated
    USING (
        user_id = (select auth.uid())
        OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin')
    );

CREATE POLICY "Users read own retrieval results"
    ON public.retrieval_results FOR SELECT
    TO authenticated
    USING (
        EXISTS (SELECT 1 FROM public.queries q WHERE q.query_id = retrieval_results.query_id AND q.user_id = (select auth.uid()))
        OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin')
    );

CREATE POLICY "Users read own answers"
    ON public.answers FOR SELECT
    TO authenticated
    USING (
        EXISTS (SELECT 1 FROM public.queries q WHERE q.query_id = answers.query_id AND q.user_id = (select auth.uid()))
        OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin')
    );

CREATE POLICY "Users read own citations"
    ON public.citations FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.answers a
            JOIN public.queries q ON q.query_id = a.query_id
            WHERE a.answer_id = citations.answer_id AND q.user_id = (select auth.uid())
        )
        OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin')
    );

-- Feedback: bounded insert & admin read
CREATE POLICY "Submit feedback for valid answers"
    ON public.feedback FOR INSERT
    WITH CHECK (answer_id IS NOT NULL AND rating IN ('helpful', 'not_helpful'));

CREATE POLICY "Admin read feedback"
    ON public.feedback FOR SELECT
    TO authenticated
    USING (EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'));

-- Audit Logs & Evaluation Runs
CREATE POLICY "Admin read audit logs"
    ON public.audit_logs FOR SELECT
    TO authenticated
    USING (EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = (select auth.uid()) AND p.role = 'admin'));

CREATE POLICY "Public read evaluation runs"
    ON public.evaluation_runs FOR SELECT
    USING (evaluation_id IS NOT NULL);

-- ----------------------------------------------------------------------------
-- 8. Supabase Storage Bucket for Official PDFs
-- ----------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public)
VALUES ('official-documents', 'official-documents', FALSE)
ON CONFLICT (id) DO NOTHING;
