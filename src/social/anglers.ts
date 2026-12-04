// Following other anglers (User Story 3.1) through the Django backend, which
// saves who follows whom in MongoDB.
//
// The token decides who is following, so users can only follow as themselves.

import { API_URL } from "../auth/accounts";
import { getSessionToken } from "../auth/session";

const SERVER_ERROR = "We can't reach the server. Please try again.";

// Searches need this many letters (the backend checks too).
export const MIN_SEARCH_LETTERS = 3;

// Another angler in a search result. The backend never sends anyone's email.
export type AnglerCard = {
  username: string;
  firstName: string;
  lastName: string;
};

export type FollowStatus = "none" | "following";

// Another angler's profile, as the signed-in user may see it.
export type AnglerProfile = AnglerCard & {
  profilePicture: string | null;
  followers: number;
  following: number;
  followStatus: FollowStatus;
  isMe: boolean;
};

export type Result<T> = { data: T } | { error: string };

// Sends a request to the backend and returns body[key], or the error to show.
// With a body it's a POST; without one it's a GET.
async function request<T>(path: string, key: string, body?: object): Promise<Result<T>> {
  try {
    const headers: Record<string, string> = { Authorization: `Bearer ${getSessionToken()}` };
    if (body) headers["Content-Type"] = "application/json";
    const response = await fetch(`${API_URL}/api/accounts/${path}`, {
      method: body ? "POST" : "GET",
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
    const reply = await response.json();
    if (response.status === 200) return { data: reply[key] as T };
    return { error: reply.errors?.form ?? SERVER_ERROR };
  } catch {
    return { error: SERVER_ERROR };
  }
}

const anglerPath = (username: string, action = "") =>
  `anglers/${encodeURIComponent(username)}/${action ? `${action}/` : ""}`;

// US 3.1: finds other anglers whose username contains the text. Never lists yourself.
export function searchAnglers(text: string): Promise<Result<AnglerCard[]>> {
  return request(`anglers/?q=${encodeURIComponent(text.trim())}`, "anglers");
}

export function loadAngler(username: string): Promise<Result<AnglerProfile>> {
  return request(anglerPath(username), "angler");
}

// US 3.1 AC1: the user is followed right away, with no approval.
export function followAngler(username: string): Promise<Result<AnglerProfile>> {
  return request(anglerPath(username, "follow"), "angler", {});
}

// US 3.1 AC2: stops following.
export function unfollowAngler(username: string): Promise<Result<AnglerProfile>> {
  return request(anglerPath(username, "unfollow"), "angler", {});
}
