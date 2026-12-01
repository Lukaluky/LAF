import { FormEvent, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth";
import { Alert, ErrorBox, formatDate, Spinner, StatusBadge, useLoad } from "../components/ui";

interface NavState {
  created?: boolean;
  photoErrors?: string[];
}

export function ItemPage() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const nav = (useLocation().state as NavState | null) ?? {};
  const { data: item, error, reload } = useLoad(() => api.item(id), [id]);
  const [photo, setPhoto] = useState(0);
  const [proof, setProof] = useState("");
  const [claimError, setClaimError] = useState<string | null>(null);
  const [claimed, setClaimed] = useState(false);
  const [busy, setBusy] = useState(false);

  if (error) return <ErrorBox error={error} />;
  if (!item) return <Spinner />;

  const claimable = (item.status === "AVAILABLE" || item.status === "FLAGGED") && !item.is_mine;

  async function submitClaim(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setClaimError(null);
    try {
      await api.claim(id, proof);
      setClaimed(true);
      reload();
    } catch (err) {
      setClaimError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Link to="/" className="back">← All found items</Link>
      {nav.created && (
        <Alert kind="success">
          Item registered.{item.owner_student_id && <> The owner ({item.owner_student_id}) will get an email shortly.</>}
        </Alert>
      )}
      {!!nav.photoErrors?.length && <Alert kind="error">Some photos were not uploaded: {nav.photoErrors.join("; ")}</Alert>}
      {item.for_you && claimable && (
        <Alert kind="info">This item was registered with your student ID. If it is yours, submit a claim below.</Alert>
      )}

      <div className="detail">
        <div className="gallery">
          {item.photo_urls.length ? (
            <>
              <img className="gallery-main" src={item.photo_urls[photo]} alt={item.title} />
              {item.photo_urls.length > 1 && (
                <div className="gallery-thumbs">
                  {item.photo_urls.map((u, i) => (
                    <button key={i} className={i === photo ? "active" : ""} onClick={() => setPhoto(i)} aria-label={`Photo ${i + 1}`}>
                      <img src={u} alt="" />
                    </button>
                  ))}
                </div>
              )}
            </>
          ) : <div className="gallery-empty">No photos</div>}
        </div>

        <div>
          <div className="row-between">
            <h1>{item.title}</h1>
            <StatusBadge status={item.status} />
          </div>
          <dl className="facts">
            <dt>Category</dt><dd>{item.category}</dd>
            <dt>Found at</dt><dd>{item.location_found}</dd>
            <dt>Found on</dt><dd>{formatDate(item.found_on)}</dd>
            {item.private_details !== undefined && <>
              <dt>Private details</dt><dd>{item.private_details}</dd>
              <dt>Finder</dt><dd>{item.finder_id}</dd>
              <dt>Owner ID</dt><dd>{item.owner_student_id ?? "unknown"}</dd>
              {item.returned_to && <><dt>Returned to</dt><dd>{item.returned_to} · {formatDate(item.returned_at!)}</dd></>}
            </>}
          </dl>
          {item.private_details !== undefined && !item.returned_to && (
            <p className="hint">You see private details because you are {item.is_mine ? "the finder" : "staff"}.</p>
          )}

          {claimed && <Alert kind="success">Claim submitted. Staff will check it and email you at {user?.email}.</Alert>}
          {claimable && !claimed && (
            <form className="card claim-box" onSubmit={submitClaim}>
              <h3>Is this yours?</h3>
              <p className="muted">Describe something only the owner would know: contents, marks, serial number.</p>
              <ErrorBox error={claimError} />
              <textarea value={proof} onChange={(e) => setProof(e.target.value)} rows={3} minLength={10} maxLength={1000} required
                        aria-label="Proof of ownership" />
              <button className="btn btn-primary" disabled={busy}>{busy ? "Sending…" : "Submit claim"}</button>
            </form>
          )}
          {item.status === "CLAIM_PENDING" && !claimed && (
            <p className="muted">This item has a claim waiting for staff verification.</p>
          )}
        </div>
      </div>
    </>
  );
}
