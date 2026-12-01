import { FormEvent, useState } from "react";
import { api, Match } from "../api/client";
import { CATEGORIES, ErrorBox, ItemCard } from "../components/ui";

export function LostPage() {
  const today = new Date().toISOString().slice(0, 10);
  const [form, setForm] = useState({ category: "", location: "", keywords: "", lost_on: "" });
  const [matches, setMatches] = useState<Match[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setMatches(await api.matches(form));
    } catch (err) {
      setError((err as Error).message);
      setMatches(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <form className="card form-card" onSubmit={submit}>
        <h1>I lost something</h1>
        <p className="muted">Describe what you lost and we suggest up to 5 found items that may be yours.</p>
        <ErrorBox error={error} />
        <div className="two-col">
          <label>
            Category
            <select value={form.category} onChange={set("category")}>
              <option value="">any</option>
              {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <label>
            Lost on
            <input type="date" value={form.lost_on} max={today} onChange={set("lost_on")} />
          </label>
        </div>
        <label>
          Where?
          <input value={form.location} onChange={set("location")} placeholder="Library, Block F…" maxLength={120} />
        </label>
        <label>
          Keywords
          <input value={form.keywords} onChange={set("keywords")} placeholder="black backpack nike" maxLength={120} />
        </label>
        <button className="btn btn-primary" disabled={busy}>{busy ? "Searching…" : "Find matches"}</button>
      </form>

      {matches && (
        <section>
          <h2>{matches.length ? "Possible matches" : "No matches yet"}</h2>
          {!matches.length && <p className="empty">Nothing similar has been handed in. Check again later or ask at the desk.</p>}
          <div className="grid">
            {matches.map((m) => (
              <ItemCard key={m.item.id} item={m.item}
                        extra={<span className="score" title={`Matched on: ${m.matched_on.join(", ")}`}>{Math.round(m.score * 100)}% match</span>} />
            ))}
          </div>
        </section>
      )}
    </>
  );
}
