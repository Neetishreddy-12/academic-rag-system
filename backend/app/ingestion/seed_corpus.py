"""Official sample academic PDFs seeder so the AI Assistant works out-of-the-box."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List, Tuple
from sqlalchemy.orm import Session

from app.api.documents import run_document_ingestion
from app.config import settings
from app.database.models import DocumentRecord, EvaluationRunRecord
from app.ingestion.document_validator import compute_file_hash
from app.schemas.document import IngestionRequest


SAMPLE_OFFICIAL_DOCS: List[dict] = [
    {
        "document_id": "doc_reg_2026",
        "filename": "BTech_CSE_Academic_Regulations_2026_27.pdf",
        "title": "B.Tech CSE Academic Regulations 2026-27",
        "category": "Academic Regulations",
        "programme": "B.Tech CSE",
        "academic_year": "2026-27",
        "version": "1.0",
        "source_url": "https://www.lpu.in/official/regulations/btech-cse-2026-27.pdf",
        "effective_from": date(2026, 8, 1),
        "effective_to": date(2027, 7, 31),
        "pages": [
            (
                "Section 1: Programme Duration and Credit Requirements\n"
                "Clause 1.1: The B.Tech Computer Science and Engineering (CSE) programme spans 8 semesters (4 academic years).\n"
                "Clause 1.2: A student must earn a minimum of 160 credits across Core Courses, Departmental Electives, "
                "Open Electives, and Project Work to qualify for the award of the B.Tech CSE degree.\n"
                "Clause 1.3: Promotion from Semester II to Semester III requires passing at least 50% of registered first-year credits."
            ),
            (
                "Section 2: Attendance Policy and Eligibility Conditions\n"
                "Clause 2.1: A minimum of 75% attendance in aggregate and in each registered course is mandatory to appear in End-Term Examinations.\n"
                "Clause 2.2: Medical or Duty Leave condonation up to 10% may be approved by the Dean on submission of verified medical certificates or official event orders within 7 days, subject to a minimum 65% physical attendance floor.\n"
                "Clause 2.3: Students with attendance below 65% in a course are detained and must re-register for the course."
            ),
        ],
    },
    {
        "document_id": "doc_exam_2026",
        "filename": "Examination_Rules_Grading_2026_27.pdf",
        "title": "Examination Rules and Grading Policy 2026-27",
        "category": "Examination Rules",
        "programme": "All Programmes",
        "academic_year": "2026-27",
        "version": "1.0",
        "source_url": "https://www.lpu.in/official/exams/examination-rules-2026-27.pdf",
        "effective_from": date(2026, 8, 1),
        "effective_to": date(2027, 7, 31),
        "pages": [
            (
                "Section 4: Assessment Weightage and Passing Criteria\n"
                "Clause 4.1: Theory courses are evaluated out of 100 marks comprising 25% Continuous Assessment (CA), "
                "25% Mid-Term Examination (MTE), and 50% End-Term Examination (ETE).\n"
                "Clause 4.2: To pass a theory course, a student must obtain at least 30% marks in the End-Term Examination and 40% overall aggregate.\n"
                "Clause 4.3: Relative 10-point letter grading applies: O (10), A+ (9), A (8), B+ (7), B (6), C (5), P (4), F (0 Fail)."
            ),
            (
                "Section 5: Reappear and Backlog Procedures\n"
                "Clause 5.1: Students receiving an F grade or absent in ETE must register for a Reappear Examination via the UMS portal at least 15 days prior to the supplementary exam schedule.\n"
                "Clause 5.2: Reappear examination fee is Rs. 1,000 per course. Maximum permissible duration to clear backlogs is N+2 years."
            ),
        ],
    },
    {
        "document_id": "doc_syl_2026",
        "filename": "BTech_CSE_Syllabus_Sem5_2026_27.pdf",
        "title": "B.Tech CSE Semester V Syllabus & Course Structure",
        "category": "Syllabus",
        "programme": "B.Tech CSE",
        "academic_year": "2026-27",
        "version": "1.0",
        "source_url": "https://www.lpu.in/official/syllabus/btech-cse-sem5-2026-27.pdf",
        "effective_from": date(2026, 8, 1),
        "effective_to": date(2027, 7, 31),
        "pages": [
            (
                "Course Structure: Semester V Core Subjects\n"
                "Course: CSE-301 Operating Systems | Credits: 4 | L-T-P: 3-1-0 | Prerequisite: CSE-202 Computer Organization\n"
                "Course: CSE-302 Database Management Systems | Credits: 4 | L-T-P: 3-0-2 | Prerequisite: CSE-201 Data Structures\n"
                "Course: CSE-305 Computer Networks | Credits: 3 | L-T-P: 3-0-0 | Prerequisite: None\n"
                "Course: CSE-310 Machine Learning Fundamentals | Credits: 4 | L-T-P: 3-0-2 | Prerequisite: MTH-201 Probability"
            ),
            (
                "Syllabus: CSE-301 Operating Systems\n"
                "Unit 1: OS Architecture, system calls, process states, and PCB.\n"
                "Unit 2: CPU Scheduling (FCFS, SJF, Round Robin, Multilevel Queue) and Threads.\n"
                "Unit 3: Process Synchronization, Semaphores, Monitors, Deadlock prevention and Banker's Algorithm.\n"
                "Unit 4: Memory Management, Paging, Segmentation, Virtual Memory, Page Replacement (LRU, Optimal).\n"
                "Unit 5: File Systems, Disk Scheduling, I/O subsystems."
            ),
        ],
    },
    {
        "document_id": "doc_cal_2026",
        "filename": "Academic_Calendar_2026_27.pdf",
        "title": "Official University Academic Calendar 2026-27",
        "category": "Academic Calendar",
        "programme": "All Programmes",
        "academic_year": "2026-27",
        "version": "1.0",
        "source_url": "https://www.lpu.in/official/calendar/academic-calendar-2026-27.pdf",
        "effective_from": date(2026, 8, 1),
        "effective_to": date(2027, 7, 31),
        "pages": [
            (
                "Academic Calendar 2026-27: Autumn & Spring Semester Dates\n"
                "Autumn Semester Registration: July 20, 2026 to July 31, 2026.\n"
                "Autumn Semester Classes Commence: August 3, 2026.\n"
                "Autumn Mid-Term Examinations: October 5, 2026 to October 12, 2026.\n"
                "Autumn End-Term Examinations: December 7, 2026 to December 21, 2026.\n"
                "Winter Break: December 22, 2026 to January 4, 2027.\n"
                "Spring Semester Classes Commence: January 11, 2027."
            ),
        ],
    },
    {
        "document_id": "doc_reg_2024",
        "filename": "BTech_CSE_Academic_Regulations_2024_25.pdf",
        "title": "B.Tech CSE Academic Regulations 2024-25 (Historical)",
        "category": "Academic Regulations",
        "programme": "B.Tech CSE",
        "academic_year": "2024-25",
        "version": "1.0",
        "source_url": "https://www.lpu.in/official/regulations/btech-cse-2024-25.pdf",
        "effective_from": date(2024, 8, 1),
        "effective_to": date(2025, 7, 31),
        "pages": [
            (
                "Historical Regulations (2024-25 Cohort)\n"
                "Clause 2.1 (2024-25): Minimum required attendance was 75%, with maximum medical condonation of 5% (70% floor).\n"
                "Clause 1.2 (2024-25): Total degree credits required for the 2024-25 cohort were 164 credits."
            ),
        ],
    },
]


def _write_pdf_bytes(dest: Path, title: str, pages: List[str]) -> None:
    """Generate a clean multi-page PDF using reportlab (or PyMuPDF fallback)."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        c = canvas.Canvas(str(dest), pagesize=letter)
        _, height = letter
        for page_idx, body in enumerate(pages, start=1):
            c.setFont("Helvetica-Bold", 12)
            c.drawString(50, height - 50, f"{title} — Page {page_idx}")
            c.setFont("Helvetica", 10)
            y = height - 80
            for raw_line in body.splitlines():
                words = raw_line.split()
                line_buf = ""
                for w in words:
                    cand = f"{line_buf} {w}".strip()
                    if len(cand) > 88:
                        c.drawString(50, y, line_buf)
                        y -= 15
                        line_buf = w
                    else:
                        line_buf = cand
                if line_buf:
                    c.drawString(50, y, line_buf)
                    y -= 18
                if y < 60:
                    c.showPage()
                    y = height - 60
            c.showPage()
        c.save()
    except Exception:
        import fitz

        doc = fitz.open()
        for body in pages:
            p = doc.new_page()
            p.insert_text((50, 60), f"{title}\n\n{body}", fontsize=10)
        doc.save(str(dest))
        doc.close()


def seed_official_corpus_if_empty(db: Session) -> None:
    """Seed approved official sample PDFs once on first boot if no documents exist."""
    if db.query(DocumentRecord).count() > 0:
        return
    settings.ensure_dirs()
    for spec in SAMPLE_OFFICIAL_DOCS:
        pdf_path = settings.documents_dir / "approved" / spec["filename"]
        _write_pdf_bytes(pdf_path, spec["title"], spec["pages"])
        file_hash = compute_file_hash(pdf_path)
        rec = DocumentRecord(
            document_id=spec["document_id"],
            title=spec["title"],
            university="Lovely Professional University",
            category=spec["category"],
            programme=spec["programme"],
            academic_year=spec["academic_year"],
            version=spec["version"],
            source_url=spec["source_url"],
            effective_from=spec["effective_from"],
            effective_to=spec["effective_to"],
            approval_status="Approved",
            file_hash=file_hash,
            storage_path=str(pdf_path),
            file_format="pdf",
            ingestion_status="uploaded",
            uploaded_by="system_seed",
            approved_by="registrar_office",
            approved_at=datetime.now(timezone.utc),
        )
        db.add(rec)
        db.flush()
        run_document_ingestion(
            db,
            rec,
            pdf_path,
            IngestionRequest(
                chunk_strategy=settings.chunk_strategy,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
                embedding_model=settings.embedding_model,
            ),
        )
    db.commit()


def seed_evaluation_runs_if_empty(db: Session) -> None:
    """Load precomputed experiment artifacts into DB if evaluation_runs is empty."""
    if db.query(EvaluationRunRecord).count() > 0 or not settings.experiments_dir.exists():
        return
    for exp_dir in sorted(settings.experiments_dir.glob("experiment_*")):
        cfg_path = exp_dir / "config.json"
        metrics_path = exp_dir / "metrics.json"
        if not (cfg_path.exists() and metrics_path.exists()):
            continue
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        eval_id = cfg.get("evaluation_id") or exp_dir.name
        if db.get(EvaluationRunRecord, eval_id):
            continue
        db.add(
            EvaluationRunRecord(
                evaluation_id=eval_id,
                config_json=cfg,
                metrics_json=metrics,
                retrieval_results_json=[],
                dataset_version="v1.0",
            )
        )
    db.commit()
