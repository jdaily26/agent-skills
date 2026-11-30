import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { callTool, followUp, openExternal, subscribeToToolOutput } from "./bridge";
import { DEMO_OUTPUT } from "./demo";
import type { Opportunity, ToolOutput } from "./types";
import "./styles.css";

const pretty = (value: string) => value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
const age = (iso: string) => { const minutes = Math.max(1, Math.round((Date.now() - new Date(iso).getTime()) / 60_000)); return minutes < 60 ? `${minutes}m` : minutes < 1440 ? `${Math.round(minutes / 60)}h` : `${Math.round(minutes / 1440)}d`; };

function Score({ value, label = "Demand" }: { value: number; label?: string }) {
  const band = value >= 85 ? "hot" : value >= 65 ? "warm" : "cool";
  return <div className={`score ${band}`} aria-label={`${label} score ${value} out of 100`}><strong>{value}</strong><span>{label}</span></div>;
}

function OpportunityRow({ item, active, onSelect }: { item: Opportunity; active: boolean; onSelect: () => void }) {
  return <button className={`opportunity-row ${active ? "active" : ""}`} onClick={onSelect} aria-pressed={active}>
    <Score value={item.scores.demandScore} />
    <span className="opportunity-copy">
      <span className="eyebrow"><span>{item.source === "demo" ? "Demo" : pretty(item.source)}</span><span>{age(item.publishedAt)} ago</span><span>{pretty(item.demandState)}</span></span>
      <strong>{item.title}</strong>
      <span className="excerpt">{item.body}</span>
    </span>
    <span className="row-chevron" aria-hidden>›</span>
  </button>;
}

function ScoreBreakdown({ opportunity }: { opportunity: Opportunity }) {
  const scores = [["Fit", opportunity.scores.fit], ["Pain", opportunity.scores.pain], ["Intent", opportunity.scores.intent], ["Urgency", opportunity.scores.urgency], ["Specificity", opportunity.scores.specificity], ["Switching momentum", opportunity.scores.switchingMomentum], ["Response permission", opportunity.scores.responsePermission], ["Confidence", opportunity.scores.confidence]] as const;
  return <div className="score-grid">{scores.map(([label, value]) => <div className="metric" key={label}><span><span>{label}</span><b>{value}</b></span><i><em style={{ width: `${value}%` }} /></i></div>)}</div>;
}

function Detail({ opportunity, onBack, onChanged }: { opportunity: Opportunity; onBack: () => void; onChanged: (output?: ToolOutput) => void }) {
  const [busy, setBusy] = useState<string>();
  const action = async (name: string, args: Record<string, unknown> = {}) => { setBusy(name); try { onChanged(await callTool(name, { opportunityId: opportunity.id, ...args })); } finally { setBusy(undefined); } };
  return <section className="detail-pane">
    <button className="back" onClick={onBack}>← Inbox</button>
    <div className="detail-heading"><Score value={opportunity.scores.demandScore} /><div><div className="eyebrow"><span>{pretty(opportunity.demandState)}</span><span>{opportunity.stateConfidence}% state confidence</span>{opportunity.competitorMentioned && <span>{opportunity.competitorMentioned}</span>}</div><h2>{opportunity.title}</h2></div></div>
    {opportunity.isDemo && <div className="notice">Demo fixture — this is not a live customer lead.</div>}
    <blockquote>{opportunity.body}</blockquote>
    <div className="meaning-grid"><div><span>Need</span><strong>{opportunity.interpretation.need}</strong></div><div><span>Current workaround</span><strong>{opportunity.interpretation.currentWorkaround ?? "Not established"}</strong></div><div><span>Desired outcome</span><strong>{opportunity.interpretation.desiredOutcome ?? "Not established"}</strong></div><div><span>Best action</span><strong>{pretty(opportunity.recommendedAction)}</strong></div></div>
    <div className="section"><h3>Why this matters</h3><ul>{opportunity.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul></div>
    <div className="section"><h3>Evidence</h3><div className="evidence-list">{opportunity.evidence.map((item, index) => <div key={`${item.dimension}-${index}`}><span>{pretty(item.dimension)}</span><blockquote>“{item.excerpt}”</blockquote><p>{item.inference}</p></div>)}</div></div>
    <div className="section"><h3>Signal evidence</h3><ScoreBreakdown opportunity={opportunity} /></div>
    <div className="section risk-grid"><div><h3>Uncertainty</h3><ul>{opportunity.uncertainties.map((item) => <li key={item}>{item}</li>)}</ul></div><div><h3>Why this may not be worth acting on</h3>{opportunity.risks.length ? <ul>{opportunity.risks.map((item) => <li key={item}>{item}</li>)}</ul> : <p>No material counter-evidence detected.</p>}</div></div>
    <div className="section strategy"><h3>Recommended action · {pretty(opportunity.recommendedAction)}</h3><p>{opportunity.recommendedAction === "respond_now" ? "Answer the underlying question first. If your product is genuinely relevant, disclose your affiliation and keep the mention secondary." : opportunity.recommendedAction === "product_insight" ? "Treat this as evidence of an unmet workflow, not as permission to pitch." : opportunity.recommendedAction === "do_not_engage" ? "Commercial fit does not outweigh the context or negative evidence. Do not reply." : "Keep this signal in view until more commercial context appears."}</p><span>Response permission: {opportunity.scores.responsePermission}/100 · Half-life: {opportunity.scores.opportunityHalfLifeHours}h</span></div>
    <div className="action-bar"><button className="primary" disabled={Boolean(busy) || opportunity.isDemo} onClick={() => action("draft_response", { lessPromotional: true })}>{busy === "draft_response" ? "Drafting…" : "Draft response"}</button><button disabled={Boolean(busy) || opportunity.isDemo} onClick={() => action("save_opportunity")}>Save</button><button disabled={Boolean(busy) || opportunity.isDemo} onClick={() => action("dismiss_opportunity")}>Dismiss</button><button onClick={() => openExternal(opportunity.canonicalUrl)}>View source ↗</button></div>
  </section>;
}

function Analytics({ data }: { data: NonNullable<ToolOutput["analytics"]> }) {
  const max = Math.max(1, ...data.demandOverTime.map((point) => point.count));
  return <section className="analytics"><header><div><span className="kicker">Decision view</span><h2>Demand intelligence</h2></div></header><div className="stat-row">{[["Opportunities", data.totals.opportunities], ["High intent", data.totals.highIntent], ["Responded", data.totals.responded], ["Converted", data.totals.converted]].map(([label, value]) => <div className="stat" key={label}><strong>{Number(value).toLocaleString()}</strong><span>{label}</span></div>)}</div><div className="analytics-grid"><div className="section"><h3>Demand over time</h3><div className="bars">{data.demandOverTime.map((point) => <div key={point.date} title={`${point.date}: ${point.count}`}><i style={{ height: `${Math.max(8, point.count / max * 100)}%` }} /><span>{point.date.slice(5)}</span></div>)}</div></div><div className="section"><h3>Competitor pressure</h3>{data.competitors.length ? data.competitors.map((item) => <div className="competitor" key={item.competitor}><b>{item.competitor}</b><span>{item.total} signals</span></div>) : <p className="muted">No competitor mentions in this period.</p>}</div></div></section>;
}

function Onboarding({ onChanged }: { onChanged: (output?: ToolOutput) => void }) {
  const [form, setForm] = useState({ name: "", website: "", productDescription: "", idealCustomer: "", category: "", competitors: "", painPoints: "", jobsToBeDone: "", desiredOutcomes: "", substitutes: "" });
  const [busy, setBusy] = useState(false);
  const submit = async (event: React.FormEvent) => { event.preventDefault(); setBusy(true); try { const list = (value: string) => value.split(",").map((x) => x.trim()).filter(Boolean); onChanged(await callTool("update_business_profile", { ...form, website: form.website || undefined, competitors: list(form.competitors), painPoints: list(form.painPoints), jobsToBeDone: list(form.jobsToBeDone), desiredOutcomes: list(form.desiredOutcomes), substitutes: list(form.substitutes), negativeSignals: [], services: [], switchingTriggers: [], buyingObjections: [], targetGeographies: [], idealCustomerAttributes: [], nonCustomerAttributes: [] })); } finally { setBusy(false); } };
  return <section className="onboarding"><span className="kicker">Build your Business Model</span><h2>What do customers hire you to change?</h2><p>Spot Buying Signals will turn this into a vocabulary graph, then show the interpretation back for confirmation.</p><form onSubmit={submit}><label>Business name<input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label><label>Website<input type="url" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} /></label><label className="wide">What do you sell?<textarea required minLength={10} value={form.productDescription} onChange={(e) => setForm({ ...form, productDescription: e.target.value })} /></label><label>Category<input value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} /></label><label>Ideal customer<input required value={form.idealCustomer} onChange={(e) => setForm({ ...form, idealCustomer: e.target.value })} /></label><label>Jobs customers hire it for <small>comma separated</small><input value={form.jobsToBeDone} onChange={(e) => setForm({ ...form, jobsToBeDone: e.target.value })} /></label><label>Desired outcomes <small>comma separated</small><input value={form.desiredOutcomes} onChange={(e) => setForm({ ...form, desiredOutcomes: e.target.value })} /></label><label>Competitors <small>comma separated</small><input value={form.competitors} onChange={(e) => setForm({ ...form, competitors: e.target.value })} /></label><label>Pains solved <small>comma separated</small><input required value={form.painPoints} onChange={(e) => setForm({ ...form, painPoints: e.target.value })} /></label><label className="wide">Substitutes and workarounds <small>Excel, manual labor, agencies, doing nothing…</small><input value={form.substitutes} onChange={(e) => setForm({ ...form, substitutes: e.target.value })} /></label><button className="primary wide" disabled={busy}>{busy ? "Building model…" : "Build model for review"}</button></form></section>;
}

export function App() {
  const [output, setOutput] = useState<ToolOutput>(() => window.openai?.toolOutput ?? DEMO_OUTPUT);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "high" | "saved">("all");
  useEffect(() => subscribeToToolOutput((next) => { setOutput(next); if (next.opportunity) setSelectedId(next.opportunity.id); }), []);
  useEffect(() => { const theme = window.openai?.theme; if (theme) document.documentElement.dataset.theme = theme; }, []);
  const opportunities = useMemo(() => (output.opportunities ?? []).filter((item) => filter === "high" ? item.scores.demandScore >= 80 : filter === "saved" ? item.status === "saved" : item.status !== "dismissed"), [output.opportunities, filter]);
  const selected = output.opportunity ?? opportunities.find((item) => item.id === selectedId);
  const mergeOutput = (next?: ToolOutput) => next && setOutput((current) => ({ ...current, ...next }));
  if (output.view === "onboarding" || output.state === "onboarding_required") return <main className="shell"><Onboarding onChanged={mergeOutput} /></main>;
  if (output.view === "analytics" && output.analytics) return <main className="shell"><Analytics data={output.analytics} /></main>;
  return <main className="shell">
    <header className="topbar"><div className="brand"><span className="mark">D</span><div><b>Spot Buying Signals</b><span>{output.business?.name ?? "Demand workspace"}</span></div></div><div className="top-actions">{output.state === "demo" && <span className="demo-pill">Demo data</span>}<button onClick={() => window.openai?.requestDisplayMode?.({ mode: "fullscreen" })}>Expand</button></div></header>
    {selected ? <Detail opportunity={selected} onBack={() => { setSelectedId(null); setOutput((current) => ({ ...current, opportunity: undefined, view: "inbox" })); }} onChanged={mergeOutput} /> : <section className="inbox"><div className="inbox-head"><div><span className="kicker">Demand inbox</span><h1>{opportunities.length} opportunities</h1><p>Ranked by evidence of actual demand, not mention volume.</p></div><button className="primary compact" onClick={() => followUp("Refresh my Demand Inbox and show only the best opportunities today.")}>Refresh</button></div><div className="filters">{(["all", "high", "saved"] as const).map((value) => <button className={filter === value ? "active" : ""} onClick={() => setFilter(value)} key={value}>{value === "all" ? "Active" : pretty(value)}</button>)}</div>{opportunities.length ? <div className="opportunity-list">{opportunities.map((item) => <OpportunityRow item={item} active={false} onSelect={() => setSelectedId(item.id)} key={item.id} />)}</div> : output.state === "browser_search_required" ? <div className="empty"><div className="empty-radar"/><h2>Ready to search with your browser</h2><p>No Reddit API credentials are needed. Spot Buying Signals can inspect public conversations read-only in your existing browser session, then score and save the evidence here.</p><button className="primary" onClick={() => followUp("Continue this Spot Buying Signals search with the computer browser now. Keep Reddit read-only and ingest the verified public candidates into my Demand Inbox.")}>Search with browser</button></div> : <div className="empty"><div className="empty-radar"/><h2>No high-intent opportunities yet</h2><p>Spot Buying Signals is monitoring the signals below. It will never fill this space with fake live leads.</p><ul>{output.monitors?.map((monitor) => <li key={monitor.id}>{monitor.name}</li>)}</ul><button onClick={() => followUp("Help me improve my Spot Buying Signals monitoring criteria.")}>Edit monitoring</button></div>}
  </section>}</main>;
}

const root = document.getElementById("root");
if (root) createRoot(root).render(<React.StrictMode><App /></React.StrictMode>);
