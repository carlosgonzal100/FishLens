import { API_URL } from "../auth/accounts";
import { getSessionToken } from "../auth/session";
import type { Catch } from "./catches";
import type { AnglerCard } from "../social/anglers";
export type CatchGroup = { angler: AnglerCard; catches: Catch[] };
export type TimelineCatch = Catch & { angler: AnglerCard };
export async function catchRequest<T>(path: string, signal?: AbortSignal, body?: Omit<Catch, "id">): Promise<T> {
  const token = getSessionToken();
  if (!token) throw new Error("Sign in again.");
  const response = await fetch(`${API_URL}/api/accounts/${path}`, {
    method: body ? "POST" : "GET", cache: "no-store", signal,
    headers: { Authorization: `Bearer ${token}`, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json();
  if (token !== getSessionToken()) throw new Error("Session changed. Sign in again.");
  if (!response.ok) throw new Error(data.error || "Could not load fishing activity.");
  return data as T;
}
