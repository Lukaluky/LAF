import { useState } from "react";
import { api } from "../api/client";
import { ErrorBox, Spinner, useLoad } from "../components/ui";

export function AuditPage() {
  const { data, error, loading, reload } = useLoad(() => api.audit());
  const [onlyDenied, setOnlyDenied] = useState(false);
  const rows = (data ?? []).filter((e) => !onlyDenied || e.outcome === "denied").slice().reverse();

  return (
    <>
      <div className="row-between page-head">
        <div>
          <h1>Audit log</h1>
          <p className="muted">Every staff decision and every denied attempt is recorded here.</p>
        </div>
        <div className="actions">
          <label className="check"><input type="checkbox" checked={onlyDenied} onChange={(e) => setOnlyDenied(e.target.checked)} /> Only denied</label>
          <button className="btn" onClick={reload}>Refresh</button>
        </div>
      </div>
      <ErrorBox error={error} />
      {loading ? <Spinner /> : !rows.length ? <p className="empty">No entries.</p> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Target</th><th>Outcome</th></tr></thead>
            <tbody>
              {rows.map((e) => (
                <tr key={e.id}>
                  <td>{new Date(e.at).toLocaleString("en-GB")}</td>
                  <td>{e.actor_id}</td>
                  <td>{e.action}</td>
                  <td className="mono">{e.target}</td>
                  <td><span className={`badge ${e.outcome === "denied" ? "badge-rejected" : "badge-approved"}`}>{e.outcome}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
