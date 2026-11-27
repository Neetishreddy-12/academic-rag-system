import React, { useState } from "react";
import { Check, Lock, Play, RefreshCw, Shield, Upload, XCircle } from "lucide-react";
import { triggerIngestion, updateDocumentStatus, uploadDocument } from "../services/api";
import type { ApprovalStatus, DocumentItem } from "../types";

interface Props {
  documents: DocumentItem[];
  adminToken: string;
  onAdminTokenChange: (token: string) => void;
  onRefresh: () => void;
}

export const AdminDashboard: React.FC<Props> = ({
  documents,
  adminToken,
  onAdminTokenChange,
  onRefresh,
}) => {
  const [tokenInput, setTokenInput] = useState(adminToken);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Academic Regulations");
  const [programme, setProgramme] = useState("B.Tech CSE");
  const [academicYear, setAcademicYear] = useState("2026-27");
  const [version, setVersion] = useState("1.0");
  const [sourceUrl, setSourceUrl] = useState("https://www.lpu.in/official/");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !title.trim() || !adminToken) return;
    setBusy(true);
    setMessage(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", title);
      fd.append("category", category);
      fd.append("programme", programme);
      fd.append("academic_year", academicYear);
      fd.append("version", version);
      fd.append("source_url", sourceUrl);
      const created = await uploadDocument(fd, adminToken);
      setMessage(`Uploaded "${created.title}" in Pending status. Trigger ingestion and approve below.`);
      setTitle("");
      setFile(null);
      onRefresh();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  const handleStatus = async (docId: string, status: ApprovalStatus) => {
    setBusy(true);
    try {
      await updateDocumentStatus(docId, status, adminToken);
      setMessage(`Document ${docId} updated to ${status}.`);
      onRefresh();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Status update failed");
    } finally {
      setBusy(false);
    }
  };

  const handleIngest = async (docId: string) => {
    setBusy(true);
    try {
      const res = await triggerIngestion(
        docId,
        { chunk_strategy: "section_aware", chunk_size: 512, chunk_overlap: 64 },
        adminToken
      );
      setMessage(res.message);
      onRefresh();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Ingestion failed");
    } finally {
      setBusy(false);
    }
  };

  if (!adminToken) {
    return (
      <div className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 text-slate-900">
          <Lock className="h-5 w-5 text-blue-600" />
          <h2 className="text-base font-semibold">Administrator Authentication</h2>
        </div>
        <p className="mt-1 text-xs text-slate-500">
          Only authenticated administrators can upload official documents, approve sources, or run
          evaluations. (Default local dev token: <code>change-me-admin-secret</code>)
        </p>
        <div className="mt-4 flex gap-2">
          <input
            type="password"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="Enter Admin API Token"
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            onClick={() => onAdminTokenChange(tokenInput)}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            Unlock
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-2">
          <Shield className="h-5 w-5 text-emerald-600" />
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Administrator Governance & Ingestion Console
            </h2>
            <p className="text-xs text-slate-500">
              Documents stay hidden from students until approved (`approval_status = Approved`).
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={onRefresh}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
          <button
            onClick={() => onAdminTokenChange("")}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Lock Admin
          </button>
        </div>
      </div>

      {message && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs text-blue-900">
          {message}
        </div>
      )}

      {/* Upload Official Document */}
      <form
        onSubmit={handleUpload}
        className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-3"
      >
        <h3 className="sm:col-span-3 text-sm font-semibold text-slate-900 flex items-center gap-2">
          <Upload className="h-4 w-4 text-blue-600" /> Upload Official University Document
        </h3>
        <input
          type="text"
          required
          placeholder="Document Title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        >
          {[
            "Academic Regulations",
            "Attendance",
            "Examination Rules",
            "Syllabus",
            "Course Structures",
            "Academic Calendar",
          ].map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <input
          type="text"
          required
          placeholder="Programme (e.g., B.Tech CSE)"
          value={programme}
          onChange={(e) => setProgramme(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <input
          type="text"
          required
          placeholder="Academic Year (e.g., 2026-27)"
          value={academicYear}
          onChange={(e) => setAcademicYear(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <input
          type="text"
          required
          placeholder="Version (e.g., 1.0)"
          value={version}
          onChange={(e) => setVersion(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <input
          type="url"
          required
          placeholder="Official Source URL"
          value={sourceUrl}
          onChange={(e) => setSourceUrl(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <input
          type="file"
          accept=".pdf,.txt"
          required
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          className="sm:col-span-2 text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-blue-700"
        />
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
        >
          Upload as Pending
        </button>
      </form>

      {/* Governance Table */}
      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-3 font-semibold">Title</th>
              <th className="px-4 py-3 font-semibold">Context</th>
              <th className="px-4 py-3 font-semibold">Approval</th>
              <th className="px-4 py-3 font-semibold">Ingestion</th>
              <th className="px-4 py-3 font-semibold">Chunks</th>
              <th className="px-4 py-3 font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {documents.map((d) => (
              <tr key={d.document_id}>
                <td className="px-4 py-3 font-medium text-slate-900">
                  {d.title}
                  <div className="text-[11px] text-slate-400">v{d.version} · {d.category}</div>
                </td>
                <td className="px-4 py-3 text-slate-600">
                  {d.programme} · {d.academic_year}
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-full px-2 py-0.5 font-semibold ${
                      d.approval_status === "Approved"
                        ? "bg-emerald-100 text-emerald-800"
                        : d.approval_status === "Pending"
                        ? "bg-amber-100 text-amber-800"
                        : "bg-slate-200 text-slate-700"
                    }`}
                  >
                    {d.approval_status}
                  </span>
                </td>
                <td className="px-4 py-3 text-slate-600">
                  {d.ingestion_status}
                  {d.ingestion_error && (
                    <div className="text-[10px] text-rose-600">{d.ingestion_error}</div>
                  )}
                </td>
                <td className="px-4 py-3 text-slate-600">{d.chunk_count}</td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      disabled={busy}
                      onClick={() => handleIngest(d.document_id)}
                      className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-1 text-[11px] font-medium text-slate-800 hover:bg-slate-200"
                    >
                      <Play className="h-3 w-3" /> Ingest
                    </button>
                    {d.approval_status !== "Approved" && (
                      <button
                        disabled={busy}
                        onClick={() => handleStatus(d.document_id, "Approved")}
                        className="inline-flex items-center gap-1 rounded bg-emerald-100 px-2 py-1 text-[11px] font-medium text-emerald-800 hover:bg-emerald-200"
                      >
                        <Check className="h-3 w-3" /> Approve
                      </button>
                    )}
                    {d.approval_status === "Approved" && (
                      <button
                        disabled={busy}
                        onClick={() => handleStatus(d.document_id, "Deprecated")}
                        className="inline-flex items-center gap-1 rounded bg-rose-100 px-2 py-1 text-[11px] font-medium text-rose-800 hover:bg-rose-200"
                      >
                        <XCircle className="h-3 w-3" /> Deprecate
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
