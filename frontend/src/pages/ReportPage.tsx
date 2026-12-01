import { FormEvent, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { Alert, CATEGORIES, ErrorBox } from "../components/ui";

const MAX_PHOTOS = 3;
const MAX_BYTES = 5 * 1024 * 1024;
const TYPES = ["image/jpeg", "image/png", "image/webp"];

export function ReportPage() {
  const navigate = useNavigate();
  const today = new Date().toISOString().slice(0, 10);
  const [form, setForm] = useState({
    title: "", category: "documents", location_found: "", found_on: today, private_details: "", owner_student_id: "",
  });
  const [photos, setPhotos] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const previews = useMemo(() => photos.map((p) => URL.createObjectURL(p)), [photos]);

  useEffect(() => () => previews.forEach(URL.revokeObjectURL), [previews]);

  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const ownerValid = /^\d{9}$/.test(form.owner_student_id);

  function pickPhotos(files: FileList | null) {
    const picked = Array.from(files ?? []);
    const bad = picked.find((f) => !TYPES.includes(f.type) || f.size > MAX_BYTES);
    if (bad) return setError(`${bad.name}: only JPEG, PNG or WebP up to 5 MB`);
    setError(null);
    setPhotos([...photos, ...picked].slice(0, MAX_PHOTOS));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const item = await api.reportItem({ ...form, owner_student_id: form.owner_student_id.trim() || undefined });
      const failed: string[] = [];
      for (const p of photos) {
        try {
          await api.uploadPhoto(item.id, p);
        } catch (err) {
          failed.push(`${p.name}: ${(err as Error).message}`);
        }
      }
      navigate(`/items/${item.id}`, { state: { created: true, photoErrors: failed } });
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <form className="card form-card" onSubmit={submit}>
      <h1>I found something</h1>
      <p className="muted">Hand the item in at the nearest lost-and-found desk and register it here.</p>
      <ErrorBox error={error} />

      <label>
        What is it?
        <input value={form.title} onChange={set("title")} placeholder="Student card, black backpack…" minLength={2} maxLength={120} required />
      </label>
      <div className="two-col">
        <label>
          Category
          <select value={form.category} onChange={set("category")}>
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <label>
          Found on
          <input type="date" value={form.found_on} max={today} onChange={set("found_on")} required />
        </label>
      </div>
      <label>
        Where did you find it?
        <input value={form.location_found} onChange={set("location_found")} placeholder="Library, 2nd floor" minLength={2} maxLength={120} required />
      </label>
      <label>
        Private details <span className="muted">— only staff see these; used to check the owner</span>
        <textarea value={form.private_details} onChange={set("private_details")} rows={3}
                  placeholder="Serial number, what is inside, stickers…" minLength={3} maxLength={500} required />
      </label>
      <label>
        Owner's student ID <span className="muted">— optional, e.g. from a student card</span>
        <input value={form.owner_student_id} onChange={set("owner_student_id")} placeholder="220107143"
               pattern="\d{9}" title="9 digits" inputMode="numeric" />
      </label>
      {ownerValid && (
        <Alert kind="info">We will email <b>{form.owner_student_id}@stu.sdu.edu.kz</b> that their item was found.</Alert>
      )}

      <label>
        Photos <span className="muted">— up to 3, JPEG/PNG/WebP, 5 MB each</span>
        <input type="file" accept={TYPES.join(",")} multiple disabled={photos.length >= MAX_PHOTOS}
               onChange={(e) => { pickPhotos(e.target.files); e.target.value = ""; }} />
      </label>
      {!!photos.length && (
        <div className="previews">
          {previews.map((src, i) => (
            <div key={src} className="preview">
              <img src={src} alt="" />
              <button type="button" aria-label="Remove photo" onClick={() => setPhotos(photos.filter((_, j) => j !== i))}>×</button>
            </div>
          ))}
        </div>
      )}

      <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Register found item"}</button>
    </form>
  );
}
