import { useState } from "react";
import { Link } from "react-router-dom";
import { api, Claim, ClaimStatus } from "../api/client";
import { Alert, ErrorBox, formatDate, Spinner, StatusBadge, useLoad } from "../components/ui";

const TABS: { label: string; status?: ClaimStatus }[] = [
  { label: "Pending", status: "PENDING" },
  { label: "Approved", status: "APPROVED" },
  { label: "Rejected", status: "REJECTED" },
  { label: "All" },
];

export function StaffClaimsPage() {
  const [tab, setTab] = useState(0);
  const { data, error, loading, reload } = useLoad(() => api.claims(TABS[tab].status), [tab]);
  const [notice, setNotice] = useState<string | null>(null);

  return (
    <>
      <h1>Claims queue</h1>
      <p className="muted">Compare the claimant's proof with the finder's private details before the handover.</p>
      <div className="tabs" role="tablist">
        {TABS.map((t, i) => (
          <button key={t.label} role="tab" aria-selected={i === tab} className={i === tab ? "active" : ""}
                  onClick={() => { setTab(i); setNotice(null); }}>{t.label}</button>
        ))}
      </div>
      {notice && <Alert kind="success">{notice}</Alert>}
      <ErrorBox error={error} />
      {loading ? <Spinner /> : !data?.length ? <p className="empty">No claims here.</p> : (
        <div className="stack">
          {data.map((c) => <ClaimCard key={c.id} claim={c} onDone={(msg) => { setNotice(msg); reload(); }} />)}
        </div>
      )}
    </>
  );
}

function ClaimCard({ claim, onDone }: { claim: Claim; onDone: (msg: string) => void }) {
  const [reason, setReason] = useState("");
  const [rejecting, setRejecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function act(fn: () => Promise<unknown>, msg: string) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      onDone(msg);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="card claim-card">
      <div className="row-between">
        <h3><Link to={`/items/${claim.item_id}`}>{claim.item_title}</Link></h3>
        <StatusBadge status={claim.status} />
      </div>
      <p className="muted">Student {claim.claimant_id} · {formatDate(claim.created_at)} · found at {claim.item_location_found}</p>
      <div className="compare">
        <div><h4>Claimant's proof</h4><p>{claim.proof}</p></div>
        <div><h4>Finder's private details</h4><p>{claim.item_private_details}</p></div>
      </div>
      {claim.reject_reason && <p className="muted">Reason: {claim.reject_reason}</p>}
      {claim.decided_by && <p className="muted">Decided by {claim.decided_by} on {formatDate(claim.decided_at!)}</p>}
      <ErrorBox error={error} />
      {claim.status === "PENDING" && (
        rejecting ? (
          <form className="row" onSubmit={(e) => { e.preventDefault(); act(() => api.reject(claim.id, reason), `Claim for "${claim.item_title}" rejected.`); }}>
            <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason, e.g. description does not match"
                   minLength={3} maxLength={500} required aria-label="Reject reason" />
            <button className="btn btn-danger" disabled={busy}>Reject</button>
            <button type="button" className="btn btn-ghost" onClick={() => setRejecting(false)}>Cancel</button>
          </form>
        ) : (
          <div className="row">
            <button className="btn btn-primary" disabled={busy}
                    onClick={() => act(() => api.approve(claim.id), `"${claim.item_title}" handed over to ${claim.claimant_id}.`)}>
              Approve and hand over
            </button>
            <button className="btn" disabled={busy} onClick={() => setRejecting(true)}>Reject…</button>
          </div>
        )
      )}
    </div>
  );
}
