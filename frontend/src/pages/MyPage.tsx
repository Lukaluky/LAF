import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth";
import { ErrorBox, formatDate, ItemGrid, StatusBadge, useLoad } from "../components/ui";

export function MyPage() {
  const { user } = useAuth();
  const forMe = useLoad(() => api.itemsForMe());
  const reported = useLoad(() => api.itemsReported());
  const claims = useLoad(() => api.myClaims());

  return (
    <>
      <h1>My activity</h1>
      <p className="muted">Notifications are sent to <b>{user?.email}</b>.</p>

      <section>
        <h2>Found with my student ID</h2>
        <ErrorBox error={forMe.error} />
        <ItemGrid items={forMe.data ?? []}
                  empty="Nothing yet. If someone registers an item with your student ID, it appears here and you get an email." />
      </section>

      <section>
        <h2>My claims</h2>
        <ErrorBox error={claims.error} />
        {claims.data?.length ? (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Item</th><th>Submitted</th><th>Status</th><th>Note</th></tr></thead>
              <tbody>
                {claims.data.map((c) => (
                  <tr key={c.id}>
                    <td><Link to={`/items/${c.item_id}`}>{c.item_title}</Link></td>
                    <td>{formatDate(c.created_at)}</td>
                    <td><StatusBadge status={c.status} /></td>
                    <td className="muted">{c.reject_reason ?? (c.status === "APPROVED" ? "Handed over" : "Waiting for staff")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p className="empty">You have not claimed anything.</p>}
      </section>

      <section>
        <h2>Items I reported</h2>
        <ErrorBox error={reported.error} />
        <ItemGrid items={reported.data ?? []} empty="You have not reported any found items." />
      </section>
    </>
  );
}
