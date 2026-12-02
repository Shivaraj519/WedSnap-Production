import { apiUrl } from "./config";

const TOKEN_KEY = "wedsnap_admin_token";
export const getAdminToken = () => localStorage.getItem(TOKEN_KEY);
export const setAdminToken = (token: string) => localStorage.setItem(TOKEN_KEY, token);
export const clearAdminToken = () => localStorage.removeItem(TOKEN_KEY);

export interface AdminUser { id: string; email: string; display_name: string; last_login_at: string | null }
export interface Wedding { id: string; slug: string; title: string; partner_one: string; partner_two: string; wedding_date: string | null; venue: string | null; is_active: boolean; allow_downloads: boolean; retention_days: number; has_cover: boolean; gallery_url: string | null; created_at: string; updated_at: string }
export interface Photo { id: string; seq: number; original_filename: string; content_type: string; size_bytes: number; width: number | null; height: number | null; taken_at: string | null; status: string; created_at: string; thumb_url: string | null }
export interface Device { id: string; name: string; device_type: string; status: string; last_seen_at: string | null; uploaded_count: number; failed_jobs: number; last_error: string | null }
export interface UploadJob { id: string; device_name: string | null; original_filename: string; status: string; attempts: number; error_message: string | null; created_at: string; retry_requested: boolean }

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  const token = getAdminToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  let response: Response;
  try { response = await fetch(apiUrl(path), { ...options, headers }); }
  catch { throw new Error("Cannot reach WedSnap server. Check that the backend is running."); }
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try { const body = await response.json(); if (typeof body.detail === "string") message = body.detail; } catch { /* ignore */ }
    if (response.status === 401) { clearAdminToken(); }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
const json = (method: string, body?: unknown): RequestInit => ({ method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });

export const adminApi = {
  login: (email: string, password: string) =>
    request<{
      access_token: string;
      token_type: string;
      expires_in: number;
      admin: AdminUser;
    }>("/api/auth/login", {
      ...json("POST", { email, password }),
    }),

  me: () => request<AdminUser>("/api/auth/me"),
  weddings: () => request<{ items: Wedding[]; total: number }>("/api/admin/weddings?limit=100"),
  createWedding: (data: Partial<Wedding> & { title: string; partner_one: string; partner_two: string }) => request<Wedding>("/api/admin/weddings", json("POST", data)),
  updateWedding: (id: string, data: Partial<Wedding>) => request<Wedding>(`/api/admin/weddings/${id}`, json("PATCH", data)),
  deleteWedding: (id: string) => request<void>(`/api/admin/weddings/${id}`, json("DELETE")),
  photos: (id: string) => request<{ items: Photo[]; total: number }>(`/api/admin/weddings/${id}/photos?limit=100`),
  uploadPhoto: (id: string, file: File) => { const form = new FormData(); form.append("file", file); return request(`/api/admin/weddings/${id}/photos`, { method: "POST", body: form }); },
  photoStatus: (weddingId: string, photoId: string, status: "ready" | "hidden") => request<Photo>(`/api/admin/weddings/${weddingId}/photos/${photoId}`, json("PATCH", { status })),
  deletePhoto: (weddingId: string, photoId: string) => request<void>(`/api/admin/weddings/${weddingId}/photos/${photoId}`, json("DELETE")),
  devices: (id: string) => request<{ items: Device[] }>(`/api/admin/weddings/${id}/devices`),
  createDevice: (id: string, name: string, device_type: "android" | "dslr") => request<Device & { token: string }>(`/api/admin/weddings/${id}/devices`, json("POST", { name, device_type })),
  revokeDevice: (weddingId: string, deviceId: string) => request(`/api/admin/weddings/${weddingId}/devices/${deviceId}/revoke`, json("POST")),
  uploads: (id: string) => request<{ items: UploadJob[]; total: number }>(`/api/admin/weddings/${id}/uploads?limit=100`),
  retryUpload: (weddingId: string, jobId: string) => request(`/api/admin/weddings/${weddingId}/uploads/${jobId}/retry`, json("POST")),
};
