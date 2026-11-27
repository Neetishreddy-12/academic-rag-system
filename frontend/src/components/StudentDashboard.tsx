import React from "react";
import { BookMarked, Calendar, ClipboardCheck, FileText, GraduationCap, ShieldCheck } from "lucide-react";
import type { DocumentItem } from "../types";

interface Props {
  documents: DocumentItem[];
  onAskPrompt: (question: string) => void;
}

const CATEGORIES = [
  {
    name: "Academic Regulations",
    icon: GraduationCap,
    prompt: "What are the degree credit and promotion rules for B.Tech CSE?",
    desc: "Programme rules, progression, credit totals, cohort ordinances",
  },
  {
    name: "Attendance",
    icon: ClipboardCheck,
    prompt: "What is the minimum attendance requirement and condonation policy?",
    desc: "Minimum %, medical/duty leave condonation, detention limits",
  },
  {
    name: "Examination Rules",
    icon: ShieldCheck,
    prompt: "What are the passing criteria and reappear examination rules?",
    desc: "CA/MTE/ETE weightage, grading scale, reappear fees & deadlines",
  },
  {
    name: "Syllabus",
    icon: BookMarked,
    prompt: "What units and topics are covered in CSE-301 Operating Systems?",
    desc: "Unit-wise course topics, outcomes, lab & theory modules",
  },
  {
    name: "Course Structures",
    icon: FileText,
    prompt: "What are the Semester V core courses, credits, and prerequisites?",
    desc: "Semester courses, credit distribution, prerequisites",
  },
  {
    name: "Academic Calendar",
    icon: Calendar,
    prompt: "When do Autumn semester classes and end-term exams start in 2026-27?",
    desc: "Registration dates, exam schedules, semester breaks",
  },
];

export const StudentDashboard: React.FC<Props> = ({ documents, onAskPrompt }) => {
  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-gradient-to-r from-blue-700 to-indigo-700 p-6 text-white shadow-md">
        <h2 className="text-xl font-bold">Welcome to Academic Intelligence Assistant</h2>
        <p className="mt-1 max-w-2xl text-sm text-blue-100">
          Query official university regulations, attendance rules, examination policies, syllabi,
          and academic calendars—grounded exclusively in administrator-approved documents.
        </p>
      </div>

      <div>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-500">
          Academic Knowledge Categories
        </h3>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {CATEGORIES.map((cat) => {
            const Icon = cat.icon;
            return (
              <button
                key={cat.name}
                onClick={() => onAskPrompt(cat.prompt)}
                className="flex flex-col items-start rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-blue-400 hover:shadow-md"
              >
                <div className="rounded-lg bg-blue-50 p-2 text-blue-700">
                  <Icon className="h-5 w-5" />
                </div>
                <h4 className="mt-3 text-sm font-semibold text-slate-900">{cat.name}</h4>
                <p className="mt-1 text-xs text-slate-500">{cat.desc}</p>
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-slate-500">
          Approved Official Documents ({documents.length})
        </h3>
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-semibold">Document</th>
                <th className="px-4 py-3 font-semibold">Category</th>
                <th className="px-4 py-3 font-semibold">Programme</th>
                <th className="px-4 py-3 font-semibold">Year</th>
                <th className="px-4 py-3 font-semibold">Version</th>
                <th className="px-4 py-3 font-semibold">PDF</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {documents.map((doc) => (
                <tr key={doc.document_id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">{doc.title}</td>
                  <td className="px-4 py-3 text-slate-600">{doc.category}</td>
                  <td className="px-4 py-3 text-slate-600">{doc.programme}</td>
                  <td className="px-4 py-3 text-slate-600">{doc.academic_year}</td>
                  <td className="px-4 py-3 text-slate-600">v{doc.version}</td>
                  <td className="px-4 py-3">
                    <a
                      href={`/api/documents/${doc.document_id}/file`}
                      target="_blank"
                      rel="noreferrer"
                      className="font-medium text-blue-600 hover:underline"
                    >
                      View PDF
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
