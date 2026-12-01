import { useState } from "react";
import { api } from "../api/client";
import { ErrorBox, Spinner, useLoad } from "../components/ui";

export function ReportsPage() {
  const now = new Date();
  const [period, setPeriod] = useState(`${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`);
  const [year, month] = period.split("-").map(Number);
  const { data: report, error, loading } = useLoad(() => api.monthlyReport(year, month), [period]);
  const [exportError, setExportError] = useState<string | null>(null);

  async function download(format: "csv" | "json") {
    setExportError(null);
    try {
      const blob = await api.exportReport(year, month, format);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `foundit-report-${period}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError((err as Error).message);
    }
  }

  return (
    <>
      <div className="row-between page-head">
        <h1>Monthly report</h1>
        <div className="actions">
          <input type="month" value={period} onChange={(e) => e.target.value && setPeriod(e.target.value)} aria-label="Month" />
          <button className="btn" onClick={() => download("csv")}>Export CSV</button>
          <button className="btn" onClick={() => download("json")}>Export JSON</button>
        </div>
      </div>
      <ErrorBox error={error ?? exportError} />
      {loading || !report ? <Spinner /> : (
        <>
          <div className="stats">
            <Stat label="Items reported" value={report.items_reported} />
            <Stat label="Returned to owners" value={report.items_returned} />
            <Stat label="Still stored" value={report.items_still_stored} />
            <Stat label="Avg. days to return" value={report.average_days_to_return ?? "—"} />
          </div>
          {report.by_category.length ? (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Category</th><th>Reported</th><th>Returned</th><th>Still stored</th><th>Return rate</th></tr></thead>
                <tbody>
                  {report.by_category.map((c) => (
                    <tr key={c.category}>
                      <td>{c.category}</td><td>{c.reported}</td><td>{c.returned}</td><td>{c.still_stored}</td>
                      <td>
                        <div className="bar" aria-label={`${c.reported ? Math.round((c.returned / c.reported) * 100) : 0}%`}>
                          <span style={{ width: `${c.reported ? (c.returned / c.reported) * 100 : 0}%` }} />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <p className="empty">No items were reported in this month.</p>}
        </>
      )}
    </>
  );
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="card stat">
      <span className="stat-value">{value}</span>
      <span className="muted">{label}</span>
    </div>
  );
}
