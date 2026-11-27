import React from "react";
import { ExternalLink, FileText, X } from "lucide-react";
import type { CitationItem } from "../types";

interface Props {
  citation: CitationItem | null;
  onClose: () => void;
}

export const SourceViewerModal: React.FC<Props> = ({ citation, onClose }) => {
  if (!citation) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm">
      <div className="w-full max-w-2xl rounded-2xl bg-white shadow-2xl border border-slate-200 overflow-hidden">
        <div className="flex items-start justify-between border-b border-slate-200 bg-slate-50 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-blue-100 p-2 text-blue-700">
              <FileText className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-slate-900">{citation.document}</h3>
              <p className="text-xs text-slate-500">
                Page {citation.page} · {citation.section} · Chunk {citation.chunk_id}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-200 hover:text-slate-700"
            aria-label="Close source viewer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-4 p-6">
          <div className="grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-4 text-xs text-slate-600 border border-slate-200">
            <div>
              <span className="font-semibold text-slate-800">Version:</span>{" "}
              {citation.version || "1.0"}
            </div>
            <div>
              <span className="font-semibold text-slate-800">Validation:</span>{" "}
              <span className="inline-flex items-center rounded-full bg-emerald-100 px-2 py-0.5 text-emerald-800 font-medium">
                {citation.validation_status}
              </span>
            </div>
            <div>
              <span className="font-semibold text-slate-800">Effective From:</span>{" "}
              {citation.effective_from || "Official Cycle"}
            </div>
            <div>
              <span className="font-semibold text-slate-800">Effective To:</span>{" "}
              {citation.effective_to || "Current"}
            </div>
          </div>

          <div>
            <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Supporting Official Excerpt
            </h4>
            <blockquote className="rounded-xl border-l-4 border-blue-600 bg-blue-50/60 p-4 text-sm leading-relaxed text-slate-800 whitespace-pre-wrap">
              {citation.excerpt || "Excerpt available in approved document."}
            </blockquote>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
            {citation.source_url && (
              <a
                href={citation.source_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700 hover:underline"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                Official University Source URL
              </a>
            )}
            <a
              href={`/api/documents/${citation.document_id}/file`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-700"
            >
              Open Approved PDF
            </a>
          </div>
        </div>
      </div>
    </div>
  );
};
