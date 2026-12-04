// Following other anglers (User Stories 3.1 and 3.2) through the Django backend,
// which saves who follows whom in MongoDB.
//
// The token decides who is following, approving, or declining, so users can only
// act for themselves.

import { API_URL, type Account } from "../auth/accounts";
import { getSessionToken } from "../auth/session";

const SERVER_ERROR = "We can't reach the server. Please try again.";

// Searches need this many letters (the backend checks too).
export const MIN_SEARCH_LETTERS = 3;

// Another angler in a list: a search result or a follow request. The backend
// never sends anyone's email.
export type AnglerCard = {
  username: string;
  firstName: string;
  lastName: string;
};

export type FollowStatus = "none" | "requested" | "following";

// Another angler's profile, as the signed-in user may see it.
export type AnglerProfile = AnglerCard & {
  profilePicture: string | null;
  isPrivate: boolean;
  followers: number;
  following: number;
  followStatus: FollowStatus;
  canViewActivity: boolean; // false for a private account you don't follow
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

// US 3.1 AC1: a public account is followed right away.
// US 3.2 AC1: a private account gets a follow request instead.
export function followAngler(username: string): Promise<Result<AnglerProfile>> {
  return request(anglerPath(username, "follow"), "angler", {});
}

// US 3.1 AC2: stops following. Also cancels a request that hasn't been answered.
export function unfollowAngler(username: string): Promise<Result<AnglerProfile>> {
  return request(anglerPath(username, "unfollow"), "angler", {});
}

// US 3.2 AC2: the follow requests waiting for the signed-in user's answer.
export function loadFollowRequests(): Promise<Result<AnglerCard[]>> {
  return request("me/follow-requests/", "requests");
}

// US 3.2 AC3 and AC4: approve or decline a request. Returns the requests still waiting.
export function answerFollowRequest(
  username: string,
  answer: "approve" | "decline",
): Promise<Result<AnglerCard[]>> {
  return request(`me/follow-requests/${encodeURIComponent(username)}/${answer}/`, "requests", {});
}

// US 3.2: a private account approves each new follower. Going public accepts
// the requests that are waiting.
export function setAccountPrivate(isPrivate: boolean): Promise<Result<Account>> {
  return request("me/privacy/", "account", { isPrivate });
}
