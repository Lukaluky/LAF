import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ClaimStatus, Item, ItemStatus } from "../api/client";

const STATUS_LABEL: Record<ItemStatus | ClaimStatus, string> = {
  AVAILABLE: "Available",
  CLAIM_PENDING: "Claim pending",
  RETURNED: "Returned",
  FLAGGED: "Unclaimed 90+ days",
  PENDING: "Pending",
  APPROVED: "Approved",
  REJECTED: "Rejected",
};

export const CATEGORIES = ["documents", "electronics", "bags", "keys", "clothing", "wallets", "books", "other"];

export function StatusBadge({ status }: { status: ItemStatus | ClaimStatus }) {
  return <span className={`badge badge-${status.toLowerCase()}`}>{STATUS_LABEL[status]}</span>;
}

export function formatDate(value: string) {
  return new Date(value).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export function ItemCard({ item, extra }: { item: Item; extra?: React.ReactNode }) {
  return (
    <Link to={`/items/${item.id}`} className="card item-card">
      <div className="thumb">
        {item.photo_urls[0] ? <img src={item.photo_urls[0]} alt="" loading="lazy" /> : <span>{item.category}</span>}
        {item.for_you && <span className="ribbon">For you</span>}
      </div>
      <div className="item-card-body">
        <div className="row-between">
          <h3>{item.title}</h3>
          <StatusBadge status={item.status} />
        </div>
        <p className="muted">
          {item.location_found} · {formatDate(item.found_on)}
        </p>
        <div className="row-between">
          <span className="chip">{item.category}</span>
          {extra}
        </div>
      </div>
    </Link>
  );
}

export function ItemGrid({ items, empty }: { items: Item[]; empty?: string }) {
  if (!items.length) return empty ? <p className="empty">{empty}</p> : null;
  return (
    <div className="grid">
      {items.map((i) => (
        <ItemCard key={i.id} item={i} />
      ))}
    </div>
  );
}

export function Alert({ kind, children }: { kind: "error" | "success" | "info"; children: React.ReactNode }) {
  return <div className={`alert alert-${kind}`} role={kind === "error" ? "alert" : "status"}>{children}</div>;
}

export function ErrorBox({ error }: { error: string | null }) {
  return error ? <Alert kind="error">{error}</Alert> : null;
}

export function Spinner() {
  return <p className="muted">Loading…</p>;
}

export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(() => {
    setLoading(true);
    load()
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(reload, [reload]);
  return { data, error, loading, reload, setData };
}
