import React, { useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  CheckCircle2,
  HelpCircle,
  Send,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { askAssistant, submitFeedback } from "../services/api";
import type { ChatTurn, CitationItem } from "../types";

interface Props {
  programme: string;
  academicYear: string;
  onProgrammeChange: (v: string) => void;
  onYearChange: (v: string) => void;
  programmes: string[];
  years: string[];
  initialQuestion?: string;
  onInspectCitation: (citation: CitationItem) => void;
}

const SUGGESTED_QUESTIONS = [
  "What is the minimum attendance requirement to appear in end-term exams?",
  "How many credits are required to graduate in B.Tech CSE?",
  "What are the passing marks and CA/MTE/ETE weightage for theory courses?",
  "What topics are covered in CSE-301 Operating Systems?",
  "What is the hostel Wi-Fi password for Block C?",
];

export const AIAssistantChat: React.FC<Props> = ({
  programme,
  academicYear,
  onProgrammeChange,
  onYearChange,
  programmes,
  years,
  initialQuestion,
  onInspectCitation,
}) => {
  const [question, setQuestion] = useState(initialQuestion || "");
  const [retrievalConfig, setRetrievalConfig] = useState("R5");
  const [loading, setLoading] = useState(false);
  const [turns, setTurns] = useState<ChatTurn[]>([]);

  React.useEffect(() => {
    if (initialQuestion) {
      setQuestion(initialQuestion);
    }
  }, [initialQuestion]);

  const sendQuestion = async (qText?: string) => {
    const trimmed = (qText ?? question).trim();
    if (!trimmed || loading) return;

    const turnId = `turn_${Date.now()}`;
    setTurns((prev) => [
      ...prev,
      { id: turnId, question: trimmed, programme, academicYear },
    ]);
    if (!qText) setQuestion("");
    setLoading(true);

    try {
      const response = await askAssistant({
        question: trimmed,
        programme: programme || undefined,
        academic_year: academicYear || undefined,
        retrieval_config: retrievalConfig,
      });
      setTurns((prev) =>
        prev.map((t) => (t.id === turnId ? { ...t, response } : t))
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to query assistant";
      setTurns((prev) =>
        prev.map((t) => (t.id === turnId ? { ...t, error: msg } : t))
      );
    } finally {
      setLoading(false);
    }
  };

  const handleFeedback = async (turnId: string, answerId: string, rating: "helpful" | "not_helpful") => {
    try {
      await submitFeedback({
        answer_id: answerId,
        rating,
        issue_type: rating === "not_helpful" ? "student_reported_issue" : undefined,
      });
      setTurns((prev) =>
        prev.map((t) => (t.id === turnId ? { ...t, feedbackSubmitted: rating } : t))
      );
    } catch {
      // ignore transient feedback errors
    }
  };

  return (
    <div className="flex flex-col gap-4">
      {/* Context Controls */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="rounded-xl bg-blue-600 p-2 text-white">
              <Bot className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Academic Intelligence AI Assistant
              </h2>
              <p className="text-xs text-slate-500">
                Evidence-grounded answers strictly from approved official university PDFs.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={programme}
              onChange={(e) => onProgrammeChange(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
              aria-label="Programme"
            >
              <option value="">Programme (Select)</option>
              {(programmes.length ? programmes : ["B.Tech CSE", "All Programmes"]).map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>

            <select
              value={academicYear}
              onChange={(e) => onYearChange(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
              aria-label="Academic Year"
            >
              <option value="">Academic Year (Select)</option>
              {(years.length ? years : ["2026-27", "2024-25"]).map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>

            <select
              value={retrievalConfig}
              onChange={(e) => setRetrievalConfig(e.target.value)}
              className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700"
              aria-label="Retrieval Mode"
            >
              <option value="R5">R5: Hybrid + RRF + Rerank</option>
              <option value="R4">R4: Hybrid + RRF</option>
              <option value="R3">R3: Hybrid Blend</option>
              <option value="R2">R2: Dense Only</option>
              <option value="R1">R1: BM25 Only</option>
            </select>
          </div>
        </div>
      </div>

      {/* Chat Stream */}
      <div className="min-h-[380px] space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        {turns.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <Sparkles className="mb-3 h-9 w-9 text-blue-600" />
            <h3 className="text-sm font-semibold text-slate-900">
              Ask any academic regulation, attendance, exam, or syllabus question
            </h3>
            <p className="mt-1 max-w-lg text-xs text-slate-500">
              If official evidence is missing, conflicting, or lacks your academic year, the
              AI Assistant will safely refuse or ask for clarification rather than guessing.
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-2">
              {SUGGESTED_QUESTIONS.map((sq) => (
                <button
                  key={sq}
                  onClick={() => sendQuestion(sq)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 transition"
                >
                  {sq}
                </button>
              ))}
            </div>
          </div>
        ) : (
          turns.map((turn) => (
            <div key={turn.id} className="space-y-3 border-b border-slate-100 pb-4 last:border-none">
              <div className="flex justify-end">
                <div className="max-w-2xl rounded-2xl rounded-tr-sm bg-blue-600 px-4 py-2.5 text-sm text-white shadow-sm">
                  <p>{turn.question}</p>
                  <p className="mt-1 text-[10px] text-blue-100">
                    {turn.programme || "No programme"} · {turn.academicYear || "No year"}
                  </p>
                </div>
              </div>

              {!turn.response && !turn.error && (
                <div className="text-xs text-slate-500 animate-pulse">
                  Searching approved official documents & validating citations...
                </div>
              )}

              {turn.error && (
                <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                  {turn.error}
                </div>
              )}

              {turn.response && (
                <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  {/* Status Header */}
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {turn.response.status === "answered" && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Evidence-Grounded Answer
                        </span>
                      )}
                      {turn.response.status === "refused" && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                          <ShieldAlert className="h-3.5 w-3.5" /> Refused (Safety Gate)
                        </span>
                      )}
                      {turn.response.status === "clarification_required" && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-2.5 py-0.5 text-xs font-semibold text-blue-800">
                          <HelpCircle className="h-3.5 w-3.5" /> Clarification Required
                        </span>
                      )}
                      {turn.response.category && (
                        <span className="rounded-full bg-slate-200 px-2 py-0.5 text-[11px] text-slate-700">
                          {turn.response.category}
                        </span>
                      )}
                    </div>

                    <span className="text-[11px] text-slate-500">
                      Confidence: {(turn.response.confidence_score * 100).toFixed(0)}% ·{" "}
                      {turn.response.latency_ms} ms · {turn.response.model_version}
                    </span>
                  </div>

                  {/* Body */}
                  {turn.response.answer ? (
                    <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800">
                      {turn.response.answer}
                    </div>
                  ) : (
                    <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                      {turn.response.refusal_reason}
                    </div>
                  )}

                  {/* Conflict Alert */}
                  {turn.response.conflict_detected && turn.response.conflicts.length > 0 && (
                    <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                      <div className="flex items-center gap-1.5 font-semibold">
                        <AlertTriangle className="h-4 w-4" /> Conflicting Official Policies Detected
                      </div>
                      {turn.response.conflicts.map((cf, i) => (
                        <p key={i} className="mt-1">
                          {cf.summary}
                        </p>
                      ))}
                    </div>
                  )}

                  {/* Clickable Citations */}
                  {turn.response.citations.length > 0 && (
                    <div>
                      <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Verified Citations (Click to inspect source)
                      </p>
                      <div className="flex flex-wrap gap-2">
                        {turn.response.citations.map((cit, idx) => (
                          <button
                            key={cit.chunk_id}
                            onClick={() => onInspectCitation(cit)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-white px-2.5 py-1.5 text-xs font-medium text-blue-700 hover:bg-blue-50 shadow-sm"
                          >
                            <BookOpen className="h-3.5 w-3.5" />
                            [C{idx + 1}] {cit.document} · p.{cit.page} · {cit.section}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Feedback */}
                  {turn.response.answer_id && (
                    <div className="flex items-center justify-end gap-2 pt-1 text-xs text-slate-500">
                      <span>Was this helpful?</span>
                      <button
                        disabled={!!turn.feedbackSubmitted}
                        onClick={() =>
                          handleFeedback(turn.id, turn.response!.answer_id!, "helpful")
                        }
                        className={`inline-flex items-center gap-1 rounded px-2 py-1 ${
                          turn.feedbackSubmitted === "helpful"
                            ? "bg-emerald-100 text-emerald-800"
                            : "hover:bg-slate-200"
                        }`}
                      >
                        <ThumbsUp className="h-3.5 w-3.5" /> Helpful
                      </button>
                      <button
                        disabled={!!turn.feedbackSubmitted}
                        onClick={() =>
                          handleFeedback(turn.id, turn.response!.answer_id!, "not_helpful")
                        }
                        className={`inline-flex items-center gap-1 rounded px-2 py-1 ${
                          turn.feedbackSubmitted === "not_helpful"
                            ? "bg-rose-100 text-rose-800"
                            : "hover:bg-slate-200"
                        }`}
                      >
                        <ThumbsDown className="h-3.5 w-3.5" /> Report Issue
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {/* Input Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion();
        }}
        className="flex gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-sm"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about attendance, exam eligibility, CSE-301 syllabus, credits, or academic calendar..."
          className="flex-1 bg-transparent px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          Ask AI
        </button>
      </form>
    </div>
  );
};
