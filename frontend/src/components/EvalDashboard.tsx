import React, { useState } from "react";
import { BarChart3, Play } from "lucide-react";
import { runEvaluation } from "../services/api";
import type { EvaluationRun } from "../types";

interface Props {
  runs: EvaluationRun[];
  adminToken: string;
  onRefresh: () => void;
}

export const EvalDashboard: React.FC<Props> = ({ runs, adminToken, onRefresh }) => {
  const [strategy, setStrategy] = useState("section_aware");
  const [retrievalConfig, setRetrievalConfig] = useState("R5");
  const [maxQuestions, setMaxQuestions] = useState(30);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleRun = async () => {
    if (!adminToken) {
      setError("Unlock Administrator mode first to trigger evaluation experiments.");
      return;
    }
    setRunning(true);
    setError(null);
    try {
      await runEvaluation(
        {
          experiment_name: `exp_${retrievalConfig}_${strategy}_${Date.now().toString().slice(-4)}`,
          chunk_strategy: strategy,
          chunk_size: 512,
          chunk_overlap: 64,
          retrieval_config: retrievalConfig,
          max_questions: maxQuestions,
        },
        adminToken
      );
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center gap-2.5">
          <div className="rounded-xl bg-indigo-50 p-2 text-indigo-700">
            <BarChart3 className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              RAG Research & Evaluation Dashboard
            </h2>
            <p className="text-xs text-slate-500">
              Benchmark R1–R5 retrieval & C1–C4 chunking against the 150-question academic corpus.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={strategy}
            onChange={(e) => setStrategy(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          >
            <option value="section_aware">Section-Aware</option>
            <option value="semantic">Recursive/Semantic</option>
            <option value="fixed">Fixed</option>
            <option value="parent_child">Parent-Child</option>
          </select>
          <select
            value={retrievalConfig}
            onChange={(e) => setRetrievalConfig(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          >
            <option value="R5">R5: Hybrid + RRF + Rerank</option>
            <option value="R4">R4: Hybrid + RRF</option>
            <option value="R3">R3: Hybrid Blend</option>
            <option value="R2">R2: Dense Only</option>
            <option value="R1">R1: BM25 Only</option>
          </select>
          <input
            type="number"
            min={5}
            max={150}
            value={maxQuestions}
            onChange={(e) => setMaxQuestions(Number(e.target.value))}
            className="w-20 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
          />
          <button
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" /> {running ? "Running..." : "Run Benchmark"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      {/* Target Legend */}
      <div className="grid gap-3 sm:grid-cols-4">
        {[
          { label: "Recall@5 Target", val: "≥ 85%" },
          { label: "Precision@5 Target", val: "≥ 70%" },
          { label: "Citation Coverage", val: "100%" },
          { label: "Refusal Accuracy", val: "≥ 90%" },
        ].map((t) => (
          <div
            key={t.label}
            className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs shadow-sm"
          >
            <span className="text-slate-500">{t.label}</span>
            <p className="mt-1 text-base font-bold text-slate-900">{t.val}</p>
          </div>
        ))}
      </div>

      {/* Results Table */}
      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-3 font-semibold">Experiment ID</th>
              <th className="px-4 py-3 font-semibold">Config</th>
              <th className="px-4 py-3 font-semibold">Recall@5</th>
              <th className="px-4 py-3 font-semibold">Precision@5</th>
              <th className="px-4 py-3 font-semibold">MRR</th>
              <th className="px-4 py-3 font-semibold">Citation Cov</th>
              <th className="px-4 py-3 font-semibold">Refusal Acc</th>
              <th className="px-4 py-3 font-semibold">p95 Latency</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {runs.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-4 py-6 text-center text-slate-500">
                  No evaluation runs recorded yet. Unlock Admin and click "Run Benchmark".
                </td>
              </tr>
            ) : (
              runs.map((r) => (
                <tr key={r.evaluation_id}>
                  <td className="px-4 py-3 font-medium text-slate-900">{r.evaluation_id}</td>
                  <td className="px-4 py-3 text-slate-600">
                    {String(r.config.retrieval_config)} · {String(r.config.chunk_strategy)}
                  </td>
                  <td className="px-4 py-3">
                    {((r.metrics.recall_at_5 || 0) * 100).toFixed(1)}%
                  </td>
                  <td className="px-4 py-3">
                    {((r.metrics.precision_at_5 || 0) * 100).toFixed(1)}%
                  </td>
                  <td className="px-4 py-3">{(r.metrics.mrr || 0).toFixed(3)}</td>
                  <td className="px-4 py-3">
                    {((r.metrics.citation_coverage || 0) * 100).toFixed(1)}%
                  </td>
                  <td className="px-4 py-3">
                    {((r.metrics.refusal_accuracy || 0) * 100).toFixed(1)}%
                  </td>
                  <td className="px-4 py-3">{r.metrics.p95_latency_ms || 0} ms</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
