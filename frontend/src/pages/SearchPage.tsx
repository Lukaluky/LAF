import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, Item } from "../api/client";
import { ErrorBox, ItemGrid, Spinner, useLoad } from "../components/ui";

const PAGE = 24;

export function SearchPage() {
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<Item[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const forMe = useLoad(() => api.itemsForMe());

  useEffect(() => {
    const t = setTimeout(() => setQuery(input.trim()), 300);
    return () => clearTimeout(t);
  }, [input]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api.items(query || undefined, 0, PAGE)
      .then((page) => {
        if (cancelled) return;
        setItems(page);
        setHasMore(page.length === PAGE);
        setError(null);
      })
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [query]);

  async function loadMore() {
    const page = await api.items(query || undefined, items.length, PAGE);
    setItems([...items, ...page]);
    setHasMore(page.length === PAGE);
  }

  return (
    <>
      {!!forMe.data?.length && (
        <section className="banner">
          <div>
            <strong>Someone found {forMe.data.length === 1 ? "an item" : `${forMe.data.length} items`} with your student ID.</strong>
            <span> Open it and submit a claim to pick it up at the desk.</span>
          </div>
          <ItemGrid items={forMe.data} />
        </section>
      )}

      <div className="row-between page-head">
        <div>
          <h1>Found items</h1>
          <p className="muted">Everything handed in to lost-and-found desks on campus.</p>
        </div>
        <div className="actions">
          <Link to="/lost" className="btn">I lost something</Link>
          <Link to="/report" className="btn btn-primary">I found something</Link>
        </div>
      </div>
      <input className="search" type="search" placeholder="Search by title, category or place: backpack, keys, library…"
             value={input} onChange={(e) => setInput(e.target.value)} aria-label="Search found items" />
      <ErrorBox error={error} />
      {loading ? <Spinner /> : (
        <ItemGrid items={items} empty={query ? `Nothing matches “${query}”.` : "No found items yet."} />
      )}
      {hasMore && !loading && (
        <div className="center"><button className="btn" onClick={loadMore}>Show more</button></div>
      )}
    </>
  );
}
