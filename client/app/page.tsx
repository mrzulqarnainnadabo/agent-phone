"use client";

import { useState, useEffect, useRef } from "react";
import MarketsPanel from "./MarketsPanel";
import WorkspacePanel from "./WorkspacePanel";
import AuthScreen from "./AuthScreen";
import { clearSessionToken, expireSession, getSessionToken } from "./auth";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type Tab = "home" | "workspace" | "agents" | "goals" | "approvals" | "markets";
type Agent = { id: string; name: string; handle: string; purpose: string; personality?: string; status: string; approval_mode: string };
type Approval = { id: string; agent_id: string; title: string; description: string; proposed_output?: string; status: string; created_at: string };
type ApprovalDetail = Approval & {
  action_type?: string; action_level?: string; action_payload_json?: string | null;
  payload_hash?: string | null; expires_at?: string | null;
  payload_verified?: boolean; payload_error?: string | null; payload_expired?: boolean;
};
type Goal = { id: string; title: string; description?: string; status: string; created_at: string; updated_at: string; agents?: GoalAgent[] };
type GoalAgent = { agent_id: string; name: string; handle: string; role: string; joined_at: string };
type Handoff = { id: string; goal_id: string; from_agent_id: string; from_handle: string; to_agent_id: string; to_handle: string; title: string; instruction: string; context?: string; status: string; created_at: string; completed_at?: string };
type Message = { id: string; role: "user" | "assistant"; content: string };

async function api(path: string, options: RequestInit = {}) {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${getSessionToken()}`, ...(options.headers || {}) },
  });
  if (!res.ok) {
    if (res.status === 401) expireSession();
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export default function Home() {
  const [authReady, setAuthReady] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [tab, setTab] = useState<Tab>("home");
  const [agents, setAgents] = useState<Agent[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [goals, setGoals] = useState<Goal[]>([]);
  const [pendingCount, setPendingCount] = useState(0);
  const [approvalNotice, setApprovalNotice] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [showCreateGoal, setShowCreateGoal] = useState(false);
  const [activeGoalId, setActiveGoalId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<Message[]>([{ id: "welcome", role: "assistant", content: "Welcome to Agent Phone.\n\nYour control room for trusted AI workers." }]);
  const [input, setInput] = useState("");
  const [threadId, setThreadId] = useState<string | null>(null);
  const [chatLoading, setChatLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setAuthenticated(Boolean(getSessionToken()));
    setAuthReady(true);
    const onExpired = () => setAuthenticated(false);
    window.addEventListener("agent-phone-session-expired", onExpired);
    return () => window.removeEventListener("agent-phone-session-expired", onExpired);
  }, []);
  useEffect(() => {
    if (authenticated) { loadAgents(); loadApprovals(); loadGoals(); loadConversation(); }
  }, [authenticated]);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  if (!authReady) return <main className="min-h-dvh bg-gray-950 text-gray-400 flex items-center justify-center text-sm">Loading Agent Phone…</main>;
  if (!authenticated) return <AuthScreen onAuthenticated={() => setAuthenticated(true)} />;


  async function loadAgents() { try { setAgents(await api("/api/v1/agents")); } catch (e) { console.error(e); } }
  async function loadApprovals() {
    try {
      const [list, count] = await Promise.all([api("/api/v1/approvals?status=pending"), api("/api/v1/approvals/count")]);
      setApprovals(list); setPendingCount(count.pending || 0);
    } catch (e) { console.error(e); }
  }
  async function loadGoals() { try { setGoals(await api("/api/v1/goals")); } catch (e) { console.error(e); } }

  async function loadConversation() {
    try {
      const threads = await api("/api/v1/threads");
      if (!threads.length) return;
      const latest = threads[0];
      const history = await api(`/api/v1/threads/${latest.id}/messages`);
      if (history.length) {
        setThreadId(latest.id);
        setMessages(history.map((message: any) => ({
          id: message.id, role: message.role, content: message.content,
        })));
      }
    } catch (e) { console.error(e); }
  }

  async function signOut() {
    try { await api("/api/v1/auth/logout", { method: "POST" }); }
    catch (error) { console.error(error); }
    finally { clearSessionToken(); setAuthenticated(false); }
  }

  function startNewChat() {
    setThreadId(null);
    setMessages([{ id: "welcome", role: "assistant", content: "Welcome back. What should we work on?" }]);
  }

  async function sendChat() {
    const text = input.trim();
    if (!text || chatLoading) return;
    setMessages((m) => [...m, { id: `u-${Date.now()}`, role: "user", content: text }]);
    setInput(""); setChatLoading(true);
    try {
      const data = await api("/api/v1/chat", { method: "POST", body: JSON.stringify({ thread_id: threadId, message: text }) });
      setThreadId(data.thread_id);
      setMessages((m) => [...m, { id: data.message_id, role: "assistant", content: data.reply }]);
    } catch (err: any) {
      setMessages((m) => [...m, { id: `err-${Date.now()}`, role: "assistant", content: err.message }]);
    } finally { setChatLoading(false); }
  }

  async function decideApproval(id: string, action: "approve" | "reject") {
    setLoading(true);
    try {
      const result = await api(`/api/v1/approvals/${id}/${action}`, { method: "POST", body: JSON.stringify({ note: action === "approve" ? "Approved" : "Rejected" }) });
      setApprovalNotice(action === "approve" && result.execution_status === "not_executed" ? "Approval recorded. No external action has been executed." : action === "approve" ? "Approval recorded." : "Proposal rejected.");
      await loadApprovals();
    } catch (e) {
      setApprovalNotice(e instanceof Error ? e.message : "Could not record approval decision.");
    } finally { setLoading(false); }
  }

  async function simulateProposal() {
    setLoading(true);
    try {
      await api("/api/v1/approvals/demo", { method: "POST" });
      await loadApprovals();
    } catch (e: any) { alert(e.message || "Failed"); } finally { setLoading(false); }
  }

  if (showCreate) return <CreateAgentWizard onClose={() => setShowCreate(false)} onCreated={() => { setShowCreate(false); loadAgents(); setTab("agents"); }} />;
  if (showCreateGoal) return <CreateGoalForm agents={agents} onClose={() => setShowCreateGoal(false)} onCreated={(goalId) => { setShowCreateGoal(false); loadGoals(); setActiveGoalId(goalId); setTab("goals"); }} />;
  if (activeGoalId) return <GoalRoom goalId={activeGoalId} agents={agents} onBack={() => { setActiveGoalId(null); loadGoals(); }} onApprovalsChange={loadApprovals} />;

  return (
    <div className="flex flex-col h-dvh max-w-lg mx-auto bg-gray-950 text-gray-100">
      <main className="flex-1 overflow-y-auto">
        {tab === "home" && (
          <div className="flex flex-col h-full">
            <header className="px-4 py-3 border-b border-gray-800 flex items-center justify-between gap-3">
              <div>
                <h1 className="text-lg font-semibold">Agent Phone</h1>
                <p className="text-xs text-gray-400">Personal operations</p>
              </div>
              <div className="flex items-center gap-2"><button onClick={startNewChat} className="rounded-full border border-gray-700 px-3 py-1.5 text-xs text-gray-300">New chat</button><button onClick={signOut} className="rounded-full border border-gray-800 px-3 py-1.5 text-xs text-gray-500">Sign out</button></div>
            </header>
            <div className="flex-1 px-3 py-4 space-y-3 overflow-y-auto">
              {messages.map((msg) => (
                <div key={msg.id} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                  <div className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-[15px] whitespace-pre-wrap ${msg.role === "user" ? "bg-sky-600 text-white rounded-br-md" : "bg-gray-800 rounded-bl-md"}`}>{msg.content}</div>
                </div>
              ))}
              {chatLoading && <div className="flex justify-start"><div className="bg-gray-800 rounded-2xl px-4 py-3 text-gray-400 text-sm">Thinking…</div></div>}
              <div ref={bottomRef} />
            </div>
            <div className="border-t border-gray-800 px-3 py-3">
              <div className="flex gap-2 items-end">
                <textarea value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendChat(); } }} rows={1} placeholder="Message…" className="flex-1 resize-none bg-gray-900 border border-gray-700 rounded-2xl px-4 py-3 text-[15px] focus:outline-none focus:border-sky-500 max-h-28" />
                <button onClick={sendChat} disabled={chatLoading || !input.trim()} className="bg-sky-600 disabled:opacity-40 text-white rounded-full w-11 h-11 flex items-center justify-center shrink-0">↑</button>
              </div>
            </div>
          </div>
        )}
        {tab === "agents" && (
          <div className="p-4 space-y-4">
            <div className="flex items-center justify-between">
              <h1 className="text-lg font-semibold">Agents</h1>
              <button onClick={() => setShowCreate(true)} className="bg-sky-600 text-white text-sm px-3 py-1.5 rounded-full font-medium">+ New</button>
            </div>
            {agents.length === 0 && <p className="text-gray-400 text-sm">No agents yet.</p>}
            {agents.map((a) => (
              <div key={a.id} className="bg-gray-900 border border-gray-800 rounded-2xl p-4">
                <div className="font-medium">{a.name} <span className="text-xs text-gray-400">@{a.handle}</span></div>
                <p className="text-sm text-gray-400 mt-1">{a.purpose}</p>
              </div>
            ))}
          </div>
        )}
        {tab === "goals" && (
          <div className="p-4 space-y-4">
            <div className="flex items-center justify-between">
              <h1 className="text-lg font-semibold">Goals</h1>
              <button onClick={() => setShowCreateGoal(true)} className="bg-sky-600 text-white text-sm px-3 py-1.5 rounded-full font-medium">+ New</button>
            </div>
            {goals.length === 0 && <p className="text-gray-400 text-sm">No goals yet.</p>}
            {goals.map((g) => (
              <button key={g.id} onClick={() => setActiveGoalId(g.id)} className="w-full text-left bg-gray-900 border border-gray-800 rounded-2xl p-4">
                <div className="font-medium">{g.title}</div>
                <div className="text-xs text-gray-500">{g.status}</div>
              </button>
            ))}
          </div>
        )}
        {tab === "approvals" && (
          <div className="p-4 space-y-4">
            <div className="flex items-center justify-between">
              <h1 className="text-lg font-semibold">Approvals</h1>
              <button onClick={simulateProposal} disabled={loading} className="text-xs bg-gray-800 border border-gray-700 px-3 py-1.5 rounded-full">Simulate proposal</button>
            </div>
            <p className="text-xs text-gray-500">Review the exact stored payload before you approve. Execution is a separate server step that uses only that stored payload.</p>
            {approvalNotice && <p role="status" className="rounded-xl border border-gray-700 bg-gray-900 p-3 text-xs text-gray-300">{approvalNotice}</p>}
            {approvals.map((a) => (
              <ApprovalCard key={a.id} approval={a} busy={loading} onDecide={decideApproval} />
            ))}
          </div>
        )}
        {tab === "workspace" && <WorkspacePanel />}
        {tab === "markets" && <MarketsPanel />}
      </main>
      <nav className="border-t border-gray-800 bg-gray-950 px-2 py-2 flex justify-around">
        {([{ id: "home", label: "Home" }, { id: "workspace", label: "Work" }, { id: "agents", label: "Agents" }, { id: "goals", label: "Goals" }, { id: "approvals", label: "Approvals" }, { id: "markets", label: "Markets" }] as const).map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)} className={`relative flex flex-col items-center px-2 py-1.5 rounded-xl text-xs font-medium ${tab === t.id ? "text-sky-500" : "text-gray-500"}`}>
            <span className="text-lg leading-none mb-0.5">{t.id === "home" ? "⌂" : t.id === "workspace" ? "▤" : t.id === "agents" ? "◎" : t.id === "goals" ? "◇" : t.id === "approvals" ? "✓" : "◈"}</span>
            {t.label}
            {t.id === "approvals" && pendingCount > 0 && (
              <span className="absolute -top-0.5 right-0 bg-red-500 text-white text-[10px] w-4 h-4 rounded-full flex items-center justify-center">{pendingCount}</span>
            )}
          </button>
        ))}
      </nav>
    </div>
  );
}

function ApprovalCard({ approval, busy, onDecide }: { approval: Approval; busy: boolean; onDecide: (id: string, action: "approve" | "reject") => void }) {
  const [detail, setDetail] = useState<ApprovalDetail | null>(null);
  const [loadError, setLoadError] = useState("");
  const [loadingDetail, setLoadingDetail] = useState(true);
  const [reviewed, setReviewed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoadingDetail(true); setLoadError(""); setDetail(null); setReviewed(false);
    api(`/api/v1/approvals/${approval.id}`)
      .then((data: ApprovalDetail) => { if (!cancelled) setDetail(data); })
      .catch((err: unknown) => { if (!cancelled) setLoadError(err instanceof Error ? err.message : "Could not load the exact action payload"); })
      .finally(() => { if (!cancelled) setLoadingDetail(false); });
    return () => { cancelled = true; };
  }, [approval.id]);

  let parsedPayload: Record<string, unknown> | null = null;
  let parseError = "";
  if (detail?.action_payload_json) {
    try {
      const value = JSON.parse(detail.action_payload_json);
      if (value && typeof value === "object" && !Array.isArray(value)) {
        parsedPayload = value as Record<string, unknown>;
      } else {
        parseError = "Stored action payload is not a JSON object.";
      }
    } catch {
      parseError = "Stored action payload is not valid JSON.";
    }
  }
  const errorMessage = loadError || detail?.payload_error || parseError;
  const payloadReady = Boolean(
    !loadingDetail && detail && detail.payload_verified === true && !detail.payload_expired && parsedPayload && !parseError
  );

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-2xl p-4 space-y-3">
      <div className="font-medium">{approval.title}</div>
      <p className="text-sm text-gray-400">{approval.description}</p>
      {loadingDetail && <p className="text-xs text-gray-500">Loading exact action payload…</p>}
      {errorMessage && (
        <p role="alert" className="rounded-xl border border-red-900 bg-red-950/40 p-3 text-xs text-red-200">
          {errorMessage} Approval is disabled until the exact payload can be verified.
        </p>
      )}
      {detail && !loadingDetail && (
        <div className="space-y-2">
          <dl className="grid grid-cols-1 gap-2 rounded-xl border border-gray-800 bg-gray-950 p-3 text-xs">
            <div><dt className="text-gray-500">Action type</dt><dd className="break-words text-gray-200">{detail.action_type || "—"}</dd></div>
            <div><dt className="text-gray-500">Action level</dt><dd className="break-words text-gray-200">{detail.action_level || "—"}</dd></div>
            <div><dt className="text-gray-500">Expires at</dt><dd className="break-words text-gray-200">{detail.expires_at || "—"}</dd></div>
            <div><dt className="text-gray-500">Payload hash</dt><dd className="break-all text-gray-200">{detail.payload_hash || "—"}</dd></div>
          </dl>
          {parsedPayload && (
            <dl className="space-y-2 rounded-xl border border-gray-800 bg-gray-950 p-3 text-xs">
              {Object.keys(parsedPayload).map((key) => {
                const value = parsedPayload![key];
                const rendered = typeof value === "string" ? value : JSON.stringify(value, null, 2);
                return (
                  <div key={key}>
                    <dt className="text-gray-500">{key}</dt>
                    <dd className="whitespace-pre-wrap break-words text-gray-200">{rendered}</dd>
                  </div>
                );
              })}
            </dl>
          )}
          <div className="space-y-1">
            <p className="text-xs text-gray-500">Exact stored payload (canonical JSON)</p>
            <pre className="max-w-full overflow-x-auto whitespace-pre-wrap break-words rounded-xl bg-gray-950 p-3 text-xs text-gray-200">{detail.action_payload_json || ""}</pre>
          </div>
        </div>
      )}
      {payloadReady && (
        <label className="flex items-start gap-2 text-xs text-gray-300">
          <input type="checkbox" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} className="mt-0.5" />
          <span>I reviewed this exact action payload, action type, hash and expiry.</span>
        </label>
      )}
      <div className="flex gap-2">
        <button onClick={() => onDecide(approval.id, "reject")} disabled={busy} className="flex-1 py-2 rounded-xl border border-gray-700 text-sm disabled:opacity-40">Reject</button>
        <button onClick={() => onDecide(approval.id, "approve")} disabled={busy || !payloadReady || !reviewed} className="flex-1 py-2 rounded-xl bg-sky-600 text-sm disabled:opacity-40">Authorize proposal</button>
      </div>
    </div>
  );
}

function CreateGoalForm({ agents, onClose, onCreated }: { agents: Agent[]; onClose: () => void; onCreated: (goalId: string) => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [selected, setSelected] = useState<{ agent_id: string; role: string }[]>([]);
  const [saving, setSaving] = useState(false);
  async function create() {
    if (!title.trim()) return;
    setSaving(true);
    try {
      const goal = await api("/api/v1/goals", { method: "POST", body: JSON.stringify({ title: title.trim(), description: description.trim() }) });
      for (const s of selected) {
        await api(`/api/v1/goals/${goal.id}/agents`, { method: "POST", body: JSON.stringify({ agent_id: s.agent_id, role: s.role || "Member" }) });
      }
      onCreated(goal.id);
    } catch (e) { console.error(e); } finally { setSaving(false); }
  }
  return (
    <div className="flex flex-col h-dvh max-w-lg mx-auto bg-gray-950 text-gray-100 p-4">
      <button onClick={onClose} className="text-sm text-gray-400 mb-4">Cancel</button>
      <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Goal title" className="bg-gray-900 border border-gray-700 rounded-xl px-4 py-3 mb-3" />
      <textarea value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Description" className="bg-gray-900 border border-gray-700 rounded-xl px-4 py-3 mb-3" />
      <button onClick={create} disabled={saving || !title.trim()} className="py-3 rounded-2xl bg-sky-600 font-medium disabled:opacity-40">{saving ? "Creating…" : "Create goal"}</button>
    </div>
  );
}

function GoalRoom({ goalId, agents, onBack, onApprovalsChange }: { goalId: string; agents: Agent[]; onBack: () => void; onApprovalsChange: () => void }) {
  const [goal, setGoal] = useState<Goal | null>(null);
  useEffect(() => { api(`/api/v1/goals/${goalId}`).then(setGoal).catch(console.error); }, [goalId]);
  return (
    <div className="flex flex-col h-dvh max-w-lg mx-auto bg-gray-950 text-gray-100 p-4">
      <button onClick={onBack} className="text-sm text-gray-400 mb-4">← Back</button>
      <h1 className="text-lg font-semibold">{goal?.title || "Goal"}</h1>
      <p className="text-sm text-gray-400 mt-2">{goal?.description}</p>
      <p className="text-xs text-gray-500 mt-4">Status: {goal?.status}</p>
    </div>
  );
}

function CreateAgentWizard({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [name, setName] = useState("");
  const [handle, setHandle] = useState("");
  const [purpose, setPurpose] = useState("");
  const [saving, setSaving] = useState(false);
  async function create() {
    if (!name.trim() || !handle.trim() || !purpose.trim()) return;
    setSaving(true);
    try {
      await api("/api/v1/agents", { method: "POST", body: JSON.stringify({ name: name.trim(), handle: handle.trim(), purpose: purpose.trim() }) });
      onCreated();
    } catch (e: any) { alert(e.message); } finally { setSaving(false); }
  }
  return (
    <div className="flex flex-col h-dvh max-w-lg mx-auto bg-gray-950 text-gray-100 p-4 space-y-3">
      <button onClick={onClose} className="text-sm text-gray-400">Cancel</button>
      <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" className="bg-gray-900 border border-gray-700 rounded-xl px-4 py-3" />
      <input value={handle} onChange={(e) => setHandle(e.target.value)} placeholder="handle" className="bg-gray-900 border border-gray-700 rounded-xl px-4 py-3" />
      <textarea value={purpose} onChange={(e) => setPurpose(e.target.value)} placeholder="Purpose" className="bg-gray-900 border border-gray-700 rounded-xl px-4 py-3" />
      <button onClick={create} disabled={saving} className="py-3 rounded-2xl bg-sky-600 font-medium">{saving ? "Creating…" : "Create agent"}</button>
    </div>
  );
}
