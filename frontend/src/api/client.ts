export type Role = "student" | "staff" | "admin";
export type ItemStatus = "AVAILABLE" | "CLAIM_PENDING" | "RETURNED" | "FLAGGED";
export type ClaimStatus = "PENDING" | "APPROVED" | "REJECTED";

export interface User {
  student_id: string;
  full_name: string;
  role: Role;
  email: string;
}

export interface Item {
  id: string;
  title: string;
  category: string;
  location_found: string;
  found_on: string;
  status: ItemStatus;
  created_at: string;
  photo_urls: string[];
  for_you: boolean;
  is_mine: boolean;
  private_details?: string;
  finder_id?: string;
  owner_student_id?: string | null;
  returned_to?: string | null;
  returned_at?: string | null;
}

export interface Claim {
  id: string;
  item_id: string;
  item_title: string;
  claimant_id: string;
  status: ClaimStatus;
  created_at: string;
  decided_by: string | null;
  decided_at: string | null;
  reject_reason: string | null;
  proof?: string;
  item_private_details?: string;
  item_location_found?: string;
}

export interface Match {
  score: number;
  matched_on: string[];
  item: Item;
}

export interface MonthlyReport {
  year: number;
  month: number;
  items_reported: number;
  items_returned: number;
  items_still_stored: number;
  average_days_to_return: number | null;
  by_category: { category: string; reported: number; returned: number; still_stored: number }[];
}

export interface AuditEntry {
  id: number;
  actor_id: string;
  action: string;
  target: string;
  outcome: "allowed" | "denied";
  at: string;
}

export interface NewItem {
  title: string;
  category: string;
  location_found: string;
  found_on: string;
  private_details: string;
  owner_student_id?: string;
}

export interface LostQuery {
  category?: string;
  location?: string;
  keywords?: string;
  lost_on?: string;
}

const TOKEN_KEY = "foundit.token";

export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (t: string) => sessionStorage.setItem(TOKEN_KEY, t),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail.map((d: { loc?: string[]; msg?: string }) => `${d.loc?.at(-1) ?? ""}: ${d.msg}`).join("; ");
  }
  if (status >= 500) return "The server had a problem. Please try again.";
  return `Request failed (${status})`;
}

function query(params: Record<string, string | number | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : "";
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = {};
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection.");
  }
  if (res.status === 401 && token) {
    tokenStore.clear();
    window.dispatchEvent(new Event("foundit:logout"));
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, errorMessage(data, res.status));
  }
  return res;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  return (await send(method, path, body)).json() as Promise<T>;
}

interface TokenResponse {
  access_token: string;
  user: User;
}

export const api = {
  login: (student_id: string, password: string) =>
    request<TokenResponse>("POST", "/auth/login", { student_id, password }),
  register: (student_id: string, full_name: string, password: string) =>
    request<TokenResponse>("POST", "/auth/register", { student_id, full_name, password }),
  me: () => request<User>("GET", "/auth/me"),

  items: (q?: string, offset = 0, limit = 24) => request<Item[]>("GET", `/items${query({ q, offset, limit })}`),
  itemsForMe: () => request<Item[]>("GET", "/items/for-me"),
  itemsReported: () => request<Item[]>("GET", "/items/reported"),
  item: (id: string) => request<Item>("GET", `/items/${id}`),
  reportItem: (body: NewItem) => request<Item>("POST", "/items", body),
  uploadPhoto: (id: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ id: string; url: string }>("POST", `/items/${id}/photos`, form);
  },
  matches: (q: LostQuery) => request<Match[]>("GET", `/matches${query({ ...q })}`),

  claim: (itemId: string, proof: string) => request<Claim>("POST", `/items/${itemId}/claims`, { proof }),
  myClaims: () => request<Claim[]>("GET", "/claims/mine"),
  claims: (status?: ClaimStatus) => request<Claim[]>("GET", `/claims${query({ status })}`),
  approve: (id: string) => request<Claim>("POST", `/claims/${id}/approve`),
  reject: (id: string, reason: string) => request<Claim>("POST", `/claims/${id}/reject`, { reason }),

  monthlyReport: (year: number, month: number) =>
    request<MonthlyReport>("GET", `/reports/monthly${query({ year, month })}`),
  exportReport: async (year: number, month: number, format: "csv" | "json") => {
    const res = await send("GET", `/reports/monthly/export${query({ year, month, format })}`);
    return res.blob();
  },
  audit: () => request<AuditEntry[]>("GET", "/audit"),
};
