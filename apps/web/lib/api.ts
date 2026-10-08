export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, { credentials: "include", ...init });
  const payload = (await response.json()) as T & { detail?: string };
  if (!response.ok) {
    throw new Error(typeof payload.detail === "string" ? payload.detail : "Request failed.");
  }
  return payload;
}
