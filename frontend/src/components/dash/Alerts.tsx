"use client";
import { useRef, useState } from "react";
import { alerts } from "./demo";
import { Badge } from "./ui";
export function AlertList() {
  const [status, setStatus] = useState<Record<string, string>>({});
  const [view, setView] = useState("Active"); const [severity, setSeverity] = useState(""); const [target, setTarget] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const shown = alerts.filter(a => (status[a.id] === "Resolved") === (view === "Resolved") && (!severity || a.severity === severity));
  const b = "rounded-lg border border-line bg-white px-3 py-1.5 text-sm font-semibold";
  return <><p role="status" className="mb-3 rounded-lg bg-tint p-3 text-sm">Demo mode: actions change this view only. Nothing is saved.</p>
    <div className="mb-3 flex flex-wrap gap-2">{["Active","Resolved"].map(v => <button key={v} aria-pressed={view === v} className={`${b} aria-pressed:!bg-navy aria-pressed:text-white`} onClick={() => setView(v)}>{v}</button>)}
      <select aria-label="Filter by severity" className={b} value={severity} onChange={e => setSeverity(e.target.value)}><option value="">All severities</option><option>High</option><option>Medium</option></select></div>
    <ul className="space-y-3">{shown.map(a => <li key={a.id} className="card !p-4"><div className="flex justify-between gap-2"><b>{a.type}: {a.entity}</b><Badge level={a.severity}/></div><p className="my-1 text-muted">{a.text}</p><p className="text-xs">{a.date}. Status: {status[a.id] ?? "Open"}</p>
      {view === "Active" && <div className="mt-2 flex gap-2"><button className={b} disabled={!!status[a.id]} onClick={() => setStatus({ ...status, [a.id]: "Acknowledged" })}>Acknowledge</button><button className={b} onClick={() => { setTarget(a.id); dialog.current?.showModal(); }}>Resolve</button></div>}</li>)}</ul>
    {!shown.length && <p className="py-8 text-center text-muted">No {view.toLowerCase()} alerts match.</p>}
    <dialog ref={dialog} aria-labelledby="dt" className="m-auto rounded-xl p-6 backdrop:bg-ink/40"><h2 id="dt" className="font-bold">Resolve this alert?</h2><p className="my-2 text-muted">Demo only. No record will change.</p>
      <form method="dialog" className="flex justify-end gap-2"><button className={b}>Cancel</button><button className="btn !py-1.5" onClick={() => setStatus({ ...status, [target]: "Resolved" })}>Resolve</button></form></dialog></>;
}
