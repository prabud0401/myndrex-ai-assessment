import React, { useState } from "react";
import { Sparkles, Send, ShieldCheck } from "lucide-react";
import { apiRequest } from "../api";
import type { SystemHealth } from "../types";

interface Props {
  health: SystemHealth | null;
}

interface Message {
  role: "user" | "assistant";
  text: string;
  meta?: string;
}

const SUGGESTED_PROMPTS = [
  "Which buildings are underperforming on occupancy and overdue rent?",
  "Where are the highest overdue rental balances right now?",
  "Summarize monthly collections, operating expenses, and estimated profit.",
  "Identify current maintenance hotspots and held units across the portfolio.",
];

export const AssistantView: React.FC<Props> = ({ health }) => {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);

  const ask = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setQuestion("");
    setLoading(true);
    try {
      const res = await apiRequest<{ answer: string; mode_label: string; scope_buildings: number }>("/api/ai/ask", {
        method: "POST",
        body: JSON.stringify({ question: trimmed }),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.answer,
          meta: `${res.mode_label} · Grounded on ${res.scope_buildings} permitted building(s)`,
        },
      ]);
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: e instanceof Error ? e.message : "Unable to process request." },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl flex flex-col h-[calc(100vh-140px)] overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[#0F4C5C]/10 text-[#0F4C5C] flex items-center justify-center">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Portfolio Intelligence Assistant</h3>
            <p className="text-xs text-slate-500">
              Grounded strictly in live database aggregates scoped to your role permissions
            </p>
          </div>
        </div>
        {health && (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-slate-200 bg-slate-50 text-[11px] font-medium text-slate-700">
            <ShieldCheck className="w-3.5 h-3.5 text-[#0F4C5C]" />
            {health.ai_mode_label}
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.length === 0 && (
          <div className="max-w-2xl mx-auto py-8 space-y-4">
            <div className="text-center">
              <div className="text-sm font-semibold text-slate-900">Ask an executive portfolio question</div>
              <p className="text-xs text-slate-500 mt-1">
                Every response is computed strictly from live financial, occupancy, and maintenance tables.
              </p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {SUGGESTED_PROMPTS.map((p) => (
                <button
                  key={p}
                  onClick={() => ask(p)}
                  className="text-left p-3 rounded-lg border border-slate-200 hover:border-[#0F4C5C] hover:bg-slate-50 text-xs text-slate-700 transition-colors cursor-pointer"
                >
                  {p}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, idx) => (
          <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-2xl rounded-xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                m.role === "user"
                  ? "bg-[#0F172A] text-white"
                  : "bg-slate-50 border border-slate-200 text-slate-800"
              }`}
            >
              {m.meta && <div className="text-[11px] font-medium text-[#0F4C5C] mb-1.5">{m.meta}</div>}
              {m.text}
            </div>
          </div>
        ))}
        {loading && <div className="text-xs text-slate-400">Analyzing live portfolio figures...</div>}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(question);
        }}
        className="p-4 border-t border-slate-200 flex items-center gap-2.5 bg-slate-50/50"
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about occupancy, overdue balances, expenses, or maintenance..."
          className="flex-1 px-3.5 py-2 text-sm bg-white border border-slate-300 rounded-lg focus:outline-none focus:border-[#0F4C5C]"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#0F4C5C] hover:bg-[#0b3b47] text-white text-sm font-medium disabled:opacity-50 cursor-pointer"
        >
          <Send className="w-4 h-4" /> Send
        </button>
      </form>
    </div>
  );
};
