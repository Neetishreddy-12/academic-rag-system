"""Configurable LLM adapter (Gemini, OpenAI, Ollama, or grounded extractive synthesis)."""

from __future__ import annotations

import logging
import re
from typing import List
import httpx

from app.config import settings
from app.database.vector_store import RetrievedChunk
from app.generation.prompts import MANDATORY_SYSTEM_PROMPT, build_grounded_user_prompt

logger = logging.getLogger("academic_rag.llm")
_WORD_RE = re.compile(r"[a-z0-9]+")


def _extractive_grounded_answer(question: str, chunks: List[RetrievedChunk]) -> str:
    """Deterministic evidence-grounded answer composer using ONLY sentences from retrieved chunks."""
    q_terms = {t for t in _WORD_RE.findall(question.lower()) if len(t) >= 3}
    scored_sentences: List[tuple[float, int, str, RetrievedChunk]] = []

    for idx, ch in enumerate(chunks, start=1):
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", ch.content) if len(s.strip()) > 15]
        for sent in sentences:
            s_terms = set(_WORD_RE.findall(sent.lower()))
            overlap = len(q_terms & s_terms)
            base = ch.reranker_score if ch.reranker_score is not None else ch.score
            score = overlap * 1.5 + base
            scored_sentences.append((score, idx, sent, ch))

    scored_sentences.sort(key=lambda item: item[0], reverse=True)
    selected: List[str] = []
    seen_texts: set[str] = set()
    for _, idx, sent, ch in scored_sentences:
        norm = sent.lower()
        if norm in seen_texts:
            continue
        seen_texts.add(norm)
        selected.append(
            f"- {sent} [C{idx}] ({ch.document_title}, p.{ch.page_number}, {ch.section})"
        )
        if len(selected) >= 4:
            break

    if not selected and chunks:
        ch = chunks[0]
        snippet = ch.content[:260].strip()
        selected.append(f"- {snippet} [C1] ({ch.document_title}, p.{ch.page_number}, {ch.section})")

    return "Based on the approved official university documents:\n\n" + "\n".join(selected)


def generate_answer_text(question: str, chunks: List[RetrievedChunk]) -> tuple[str, str]:
    """Generate an answer using configured LLM provider with safe extractive fallback."""
    provider = (settings.llm_provider or "extractive").lower()
    user_prompt = build_grounded_user_prompt(question, chunks)

    if provider == "gemini" and settings.gemini_api_key:
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
            )
            payload = {
                "system_instruction": {"parts": [{"text": MANDATORY_SYSTEM_PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 650},
            }
            resp = httpx.post(url, json=payload, timeout=25.0)
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                if text:
                    return text, f"gemini:{settings.gemini_model}"
        except Exception as exc:
            logger.warning("Gemini API call failed (%s); falling back to extractive synthesis.", exc)

    elif provider == "openai" and settings.openai_api_key:
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": settings.openai_model,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": MANDATORY_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=25.0,
            )
            if resp.status_code == 200:
                text = resp.json()["choices"][0]["message"]["content"].strip()
                if text:
                    return text, f"openai:{settings.openai_model}"
        except Exception as exc:
            logger.warning("OpenAI API call failed (%s); falling back to extractive synthesis.", exc)

    elif provider == "ollama":
        try:
            resp = httpx.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": settings.ollama_model,
                    "stream": False,
                    "options": {"temperature": 0.1},
                    "messages": [
                        {"role": "system", "content": MANDATORY_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=30.0,
            )
            if resp.status_code == 200:
                text = resp.json()["message"]["content"].strip()
                if text:
                    return text, f"ollama:{settings.ollama_model}"
        except Exception as exc:
            logger.warning("Ollama call failed (%s); falling back to extractive synthesis.", exc)

    return _extractive_grounded_answer(question, chunks), "extractive-grounded-v1"
