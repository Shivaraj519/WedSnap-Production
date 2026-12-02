// Empty during development (the Vite proxy forwards /api). Set VITE_API_URL for production.
export const API_BASE: string = ((import.meta.env.VITE_API_URL as string | undefined) ?? "").replace(/\/+$/, "");

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

/** Address of a WebSocket on the backend, for example wsUrl("/api/ws/weddings/my-slug"). */
export function wsUrl(path: string): string {
  if (API_BASE) {
    return API_BASE.replace(/^http/, "ws") + path; // http becomes ws, https becomes wss
  }
  const { protocol, host } = window.location;
  return `${protocol === "https:" ? "wss:" : "ws:"}//${host}${path}`;
}