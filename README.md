# Academic Intelligence Assistant (`academic-rag-system`)

An evidence-grounded Retrieval-Augmented Generation (RAG) system for querying official university academic regulations, attendance policies, examination rules, course structures, syllabi, and academic calendars—built with **FastAPI**, **React + TypeScript + Tailwind CSS**, **Supabase (PostgreSQL + pgvector + Storage + Auth)**, and **Vercel**.

---

## Core Guarantees (Non-Negotiable)
1. **Official Approved Documents Only**: Documents enter the student-facing knowledge base only after administrator verification and approval (`approval_status = 'Approved'`).
2. **Evidence-Grounded Answers + Mandatory Citations**: Every factual claim must cite an approved document (`document`, `page`, `section`, `chunk_id`), validated before display.
3. **Strict Refusal & Clarification Logic**: Never invents attendance percentages, deadlines, credits, or rules. Returns `REFUSE` when evidence is missing, weak, or conflicting, and `CLARIFICATION_REQUIRED` when programme or academic year is missing.
4. **Academic Context & Version Filtering**: Respects `programme`, `academic_year`, `category`, and `effective_from`/`effective_to` dates.
5. **Reproducible Research & Evaluation**: Supports C1–C4 chunk sizes, 4 chunking strategies, 4 embedding models, and R1–R5 retrieval configurations (BM25, Dense, Hybrid, Hybrid+RRF, Hybrid+RRF+CrossEncoder) with reproducible `experiments/experiment_NNN/` outputs.

---

## Project Structure

```text
academic-rag-system/
├── api/                         # Lightweight Vercel Serverless Python entrypoint
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entrypoint
│   │   ├── config.py            # Environment & Supabase/LLM settings
│   │   ├── api/                 # documents.py, query.py, admin.py, evaluation.py
│   │   ├── ingestion/           # parser.py, pdf_loader.py, ocr.py, cleaner.py, table_extractor.py, document_validator.py
│   │   ├── chunking/            # fixed_chunker.py, semantic_chunker.py, section_chunker.py, parent_child.py
│   │   ├── embeddings/          # embedding_service.py, model_registry.py
│   │   ├── retrieval/           # dense_search.py, bm25_search.py, hybrid_search.py, fusion.py, reranker.py
│   │   ├── generation/          # llm_service.py, prompts.py, answer_generator.py
│   │   ├── validation/          # evidence_validator.py, citation_validator.py, confidence.py, conflict_detector.py
│   │   ├── evaluation/          # benchmark.py, retrieval_metrics.py, rag_metrics.py, experiment_runner.py
│   │   ├── database/            # models.py, db.py, vector_store.py, supabase_client.py
│   │   └── schemas/             # document.py, query.py, response.py
│   ├── tests/                   # pytest unit, integration, refusal, version & security tests
│   ├── requirements.txt
│   └── .env.example
├── frontend/                    # React + TypeScript + Tailwind CSS (Student Dashboard, AI Assistant, Source Viewer, Admin & Eval Dashboards)
├── supabase/
│   ├── config.toml
│   └── migrations/001_initial_schema.sql
├── documents/                   # raw/, approved/, processed/
├── evaluation/                  # questions.json (~150 questions), gold_evidence.json, results/
├── experiments/                 # Reproducible experiment_NNN/ runs
├── docker-compose.yml
├── vercel.json
└── README.md
```

---

## Quick Start

### 1. Supabase Setup
1. Create a Supabase project and run [`supabase/migrations/001_initial_schema.sql`](supabase/migrations/001_initial_schema.sql) in the Supabase SQL Editor.
2. Copy `.env.example` to `backend/.env` and set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, and `DATABASE_URL` (plus `GEMINI_API_KEY` or `OPENAI_API_KEY` if using cloud LLM generation).

### 2. Run Backend Locally
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Run Frontend Locally
```bash
cd frontend
npm install
npm run dev
```

### 4. Run Tests & Evaluation
```bash
cd backend
pytest -v
python -m app.evaluation.experiment_runner --suite quick
```
