import React, { useCallback, useEffect, useState } from "react";
import { BarChart3, Bot, Database, GraduationCap, Shield } from "lucide-react";
import { AIAssistantChat } from "./components/AIAssistantChat";
import { AdminDashboard } from "./components/AdminDashboard";
import { EvalDashboard } from "./components/EvalDashboard";
import { SourceViewerModal } from "./components/SourceViewerModal";
import { StudentDashboard } from "./components/StudentDashboard";
import { fetchDocuments, fetchEvaluations, fetchHealth } from "./services/api";
import type { CitationItem, DocumentItem, EvaluationRun, HealthInfo } from "./types";

type Tab = "assistant" | "dashboard" | "admin" | "evaluation";

export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>("assistant");
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [evalRuns, setEvalRuns] = useState<EvaluationRun[]>([]);
  const [adminToken, setAdminToken] = useState("");
  const [programme, setProgramme] = useState("B.Tech CSE");
  const [academicYear, setAcademicYear] = useState("2026-27");
  const [queuedPrompt, setQueuedPrompt] = useState<string | undefined>(undefined);
  const [selectedCitation, setSelectedCitation] = useState<CitationItem | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [h, docs, evals] = await Promise.all([
        fetchHealth(),
        fetchDocuments(adminToken || undefined),
        fetchEvaluations(),
      ]);
      setHealth(h);
      setDocuments(docs);
      setEvalRuns(evals);
    } catch {
      // backend may still be starting
    }
  }, [adminToken]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAskFromDashboard = (q: string) => {
    setQueuedPrompt(q);
    setActiveTab("assistant");
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="rounded-xl bg-blue-600 p-2 text-white">
              <GraduationCap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold text-slate-900">
                Academic Intelligence Assistant
              </h1>
              <p className="text-[11px] text-slate-500">
                Evidence-Grounded University RAG ·{" "}
                {health
                  ? `${health.approved_documents} approved docs · ${health.total_chunks} chunks`
                  : "Connecting..."}
              </p>
            </div>
          </div>

          <nav className="flex flex-wrap items-center gap-1.5">
            {[
              { id: "assistant" as Tab, label: "AI Assistant", icon: Bot },
              { id: "dashboard" as Tab, label: "Student Hub", icon: GraduationCap },
              { id: "admin" as Tab, label: "Admin Console", icon: Shield },
              { id: "evaluation" as Tab, label: "Evaluations", icon: BarChart3 },
            ].map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    active
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
        {activeTab === "assistant" && (
          <AIAssistantChat
            programme={programme}
            academicYear={academicYear}
            onProgrammeChange={setProgramme}
            onYearChange={setAcademicYear}
            programmes={health?.programmes || []}
            years={health?.academic_years || []}
            initialQuestion={queuedPrompt}
            onInspectCitation={setSelectedCitation}
          />
        )}
        {activeTab === "dashboard" && (
          <StudentDashboard
            documents={documents.filter((d) => d.approval_status === "Approved")}
            onAskPrompt={handleAskFromDashboard}
          />
        )}
        {activeTab === "admin" && (
          <AdminDashboard
            documents={documents}
            adminToken={adminToken}
            onAdminTokenChange={setAdminToken}
            onRefresh={loadData}
          />
        )}
        {activeTab === "evaluation" && (
          <EvalDashboard
            runs={evalRuns}
            adminToken={adminToken}
            onRefresh={loadData}
          />
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white px-4 py-3 text-center text-[11px] text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <Database className="h-3.5 w-3.5 text-emerald-600" />
          Supabase Ready · Approved Official Documents Only · Strict Citation Validation & Refusal Gate
        </span>
      </footer>

      <SourceViewerModal
        citation={selectedCitation}
        onClose={() => setSelectedCitation(null)}
      />
    </div>
  );
}
