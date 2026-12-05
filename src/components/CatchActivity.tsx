import { useEffect, useState, useRef, type FormEvent } from "react";
import { catchRequest, type CatchGroup, type TimelineCatch } from "../catches/api";
import { summarizeCatches, type Catch } from "../catches/catches";
import "./CatchActivity.css";
export function useCatchData<T>(path: string) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: T; error?: string }>({key: ""});
  const key = `${path}:${revision}`;
  useEffect(() => {
    const controller = new AbortController();
    if (path) void catchRequest<T>(path, controller.signal).then(data => {
      if (!controller.signal.aborted) setResult({key, data});
    }).catch(error => { if (!controller.signal.aborted) setResult({key, error: error instanceof Error ? error.message : "Request failed."}); });
    return () => controller.abort();
  }, [path, key]);
  return { ...(result.key === key ? result : {}), refresh: () => setRevision(n => n + 1) };
}
export function CatchList({ catches }: { catches: Catch[] }) {
  return catches.length ? <ul className="catch-list">{catches.map(c => <li className="catch-item" key={c.id}><div><strong>{c.species}</strong><span>{c.caughtAt} · {c.location}</span></div><span>{c.weightLb} lb</span></li>)}</ul> : <p className="profile-empty">No catches yet.</p>;
}
export function RecordCatch({ onSaved }: { onSaved: () => void }) {
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const [message, setMessage] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (lock.current) return;
    const form = event.currentTarget; const data = new FormData(form);
    lock.current = true; setBusy(true); setMessage("");
    try {
      await catchRequest<{catch: Catch}>("me/catches/", undefined, {species: String(data.get("species")), location: String(data.get("location")), weightLb: Number(data.get("weight")), caughtAt: String(data.get("date"))});
      form.reset(); setMessage("Catch recorded."); onSaved();
    } catch (error) { setMessage(error instanceof Error ? error.message : "Could not record catch."); }
    finally { lock.current = false; setBusy(false); }
  }
  return <form className="profile-edit" onSubmit={submit}><h2>Record a catch</h2><label>Fish species<input name="species" required maxLength={120}/></label><label>Weight (lb)<input name="weight" type="number" min="0.000001" max="1000000" step="any" required/></label><label>Location<input name="location" required maxLength={200}/></label><label>Catch date<input name="date" type="date" required/></label><button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Record catch"}</button>{message && <p role="status">{message}</p>}</form>;
}
export function AnglerActivity({ username }: { username: string }) {
  const [compare, setCompare] = useState(false);
  const base = `anglers/${encodeURIComponent(username)}/`;
  const activity = useCatchData<CatchGroup>(base + "catches/");
  const comparison = useCatchData<{mine: CatchGroup; other: CatchGroup}>(compare ? base + "compare/" : "");
  return <section className="social-activity" aria-labelledby="angler-activity-title"><h2 id="angler-activity-title">Fishing activity</h2>
    {activity.error ? <p role="alert">{activity.error}</p> : activity.data ? <CatchList catches={activity.data.catches}/> : <p>Loading catches…</p>}
    <button className="button button-secondary" onClick={() => {setCompare(false); activity.refresh();}}>Refresh activity</button>
    {activity.data && <button className="button button-primary" onClick={() => {setCompare(v => !v); comparison.refresh();}}>{compare ? "Close comparison" : "Compare catches"}</button>}
    {compare && (comparison.error ? <p role="alert">{comparison.error}</p> : comparison.data ? <div className="catch-comparison">{[comparison.data.mine, comparison.data.other].map((group,i) => <section key={i}><h3>{i === 0 ? "My catches" : `@${group.angler.username}`}</h3><p>Total: {group.catches.length} · Biggest: {summarizeCatches(group.catches).biggest?.weightLb ?? "—"} lb</p><CatchList catches={group.catches}/></section>)}</div> : <p>Loading comparison…</p>)}
  </section>;
}
export function FollowingTimeline({ onBack }: { onBack: () => void }) {
  const result = useCatchData<{catches: TimelineCatch[]}>("me/following/catches/");
  return <main className="dashboard-screen"><section className="profile-card"><button className="profile-back" onClick={onBack}>← Back</button><h1>Following timeline</h1><button className="button button-secondary" onClick={result.refresh}>Refresh timeline</button>{result.error ? <p role="alert">{result.error}</p> : result.data ? result.data.catches.length ? <ul className="catch-list">{result.data.catches.map(c => <li className="catch-item" key={c.id}><div><strong>@{c.angler.username} · {c.species}</strong><span>{c.caughtAt} · {c.location}</span></div><span>{c.weightLb} lb</span></li>)}</ul> : <p>No catches from followed anglers yet.</p> : <p>Loading timeline…</p>}</section></main>;
}
