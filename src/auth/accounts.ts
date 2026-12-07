import { startRegistration, startAuthentication } from "@simplewebauthn/browser";
// Registers accounts (User Story 1.2) and checks usernames and passwords at
// sign-in (User Story 1.3) through the Django backend, which saves accounts in
// MongoDB.

import { getAccountCopy, getSessionToken, getSignedInUsername, saveAccountCopy } from "./session";

// Uses the live backend unless VITE_API_URL says otherwise, for example
// VITE_API_URL=http://localhost:8000 to test against Django on your own computer.
export const API_URL = import.meta.env.VITE_API_URL ?? "https://fish-lens-backend.vercel.app";
const SERVER_ERROR = "We can't reach the server. Please try again.";

export type Account = {
  firstName: string;
  lastName: string;
  email: string; // saved in lowercase
  username: string; // saved in lowercase
  passwordHash?: string; // the backend never sends this to the app
  profilePicture?: string | null; // a small JPEG data URL (User Story 2.2)
  isPrivate?: boolean; // new followers need approval (User Story 3.2)
};

type FormErrors = Record<string, string>;

// The signed-in account, kept in memory after it's loaded from the database.
let accounts: Account[] = [];

export function loadAccounts(): Account[] {
  return accounts;
}

export function addAccount(account: Account): void {
  accounts.push(account);
}

// Sends a request to the backend. Returns the HTTP status and the response body.
async function send(path: string, options: RequestInit) {
  const response = await fetch(`${API_URL}/api/accounts/${path}`, options);
  return { status: response.status, body: await response.json() };
}

function postJson(path: string, values: Record<string, string>) {
  return send(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(values),
  });
}

// Saves a new account in the database. Returns any errors, or nothing if it worked.
export async function registerAccount(values: Record<string, string>): Promise<FormErrors> {
  try {
    const { status, body } = await postJson("register/", values);
    return status === 201 ? {} : body.errors;
  } catch {
    return { form: SERVER_ERROR };
  }
}

// Checks a username and password against the database.
export async function signInToAccount(
  username: string,
  password: string,
): Promise<{ token: string } | { error: string }> {
  try {
    const { status, body } = await postJson("sign-in/", { username, password });
    return status === 200 ? { token: body.token } : { error: body.errors.form };
  } catch {
    return { error: SERVER_ERROR };
  }
}

// Uses this account as the signed-in one and keeps a copy on the device, so
// the profile can still be shown offline.
function remember(account: Account): void {
  accounts = [account];
  saveAccountCopy(JSON.stringify(account));
}

// The account copy saved on this device, if it belongs to whoever is signed in.
function savedAccount(): Account | null {
  try {
    const account = JSON.parse(getAccountCopy() ?? "null") as Account | null;
    return account && account.username === getSignedInUsername() ? account : null;
  } catch {
    return null;
  }
}

// Loads the signed-in account from the database, so the profile can show it.
// Without internet it uses the copy saved on the device instead.
// Returns "rejected" only when the backend says the saved token isn't valid.
export async function loadSignedInAccount(): Promise<"loaded" | "rejected" | "unreachable"> {
  try {
    const { status, body } = await send("me/", {
      headers: { Authorization: `Bearer ${getSessionToken()}` },
    });
    if (status === 200) {
      remember(body.account);
      return "loaded";
    }
    if (status === 401) {
      accounts = [];
      return "rejected";
    }
  } catch {
    // No internet, or the server is down: fall through to the saved copy.
  }
  const saved = savedAccount();
  accounts = saved ? [saved] : [];
  return "unreachable";
}

// Saves a new first and last name for the signed-in user (User Story 2.3).
// The token decides whose name changes. Returns any errors, or nothing if it worked.
export async function updateAccountName(firstName: string, lastName: string): Promise<FormErrors> {
  try {
    const { status, body } = await send("me/name/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getSessionToken()}`,
      },
      body: JSON.stringify({ firstName, lastName }),
    });
    if (status !== 200) return body.errors;
    remember(body.account); // show the new name right away
    return {};
  } catch {
    return { form: SERVER_ERROR };
  }
}


export type AuthenticationSettings = {
  trust_level: "Lenient" | "Moderate" | "Strict";
  enabled_factors: Array<"email" | "authenticator" | "passkeys">;
  required_factors: number;
};

export async function getAuthenticationSettings(
  token: string
): Promise<AuthenticationSettings> {
  const response = await fetch(
    `${API_URL}/api/accounts/me/auth-settings/`,
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  if (!response.ok) {
    throw new Error(
      `Unable to load authentication settings (${response.status})`
    );
  }

  const settings = await response.json() as Omit<AuthenticationSettings, "enabled_factors"> & { enabled_factors: Array<"email" | "authenticator" | "passkey" | "passkeys"> };
  return { ...settings, enabled_factors: settings.enabled_factors.map(f => f === "passkey" ? "passkeys" : f) };
}

async function postAuthentication<T>(token: string, path: string, values: Record<string, unknown>): Promise<T> {
  const { status, body } = await send(`me/auth-settings/${path}`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify(values),
  });
  if (status < 200 || status >= 300) throw new Error(typeof body.error === "string" ? body.error : typeof body.errors?.form === "string" ? body.errors.form : `Request failed (${status})`);
  return body as T;
}
export function requestEmailVerification(token: string, proof: EnrollmentProof = {}) {
  return postAuthentication<{ message: string; expires_in_seconds: number }>(token, "email/request/", proof);
}
export function verifyEmailVerification(token: string, code: string, proof: EnrollmentProof = {}) {
  return postAuthentication<{ message: string; email_verified: boolean }>(token, "email/verify/", { code, ...proof });
}

export function startAuthenticatorEnrollment(token: string, proof: EnrollmentProof = {}) {
  return postAuthentication<{ message: string; setup_uri: string; verified: boolean }>(token, "authenticator/start/", proof);
}
export function verifyAuthenticatorEnrollment(token: string, code: string, proof: EnrollmentProof = {}) {
  return postAuthentication<{ message: string; authenticator_verified: boolean }>(token, "authenticator/verify/", { code, ...proof });
}

export type PasskeySummary = { id: string; label: string; created_at: string };
export async function listPasskeys(token: string): Promise<PasskeySummary[]> {
  const { status, body } = await send("me/auth-settings/passkeys/", {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (status !== 200) throw new Error(`Unable to load passkeys (${status})`);
  return body.passkeys;
}
export async function registerPasskey(token: string, label: string, proof: EnrollmentProof = {}) {
  const optionsJSON = await postAuthentication<Parameters<typeof startRegistration>[0]["optionsJSON"]>(token, "passkeys/register/options/", proof);
  const credential = await startRegistration({ optionsJSON });
  return postAuthentication<{ message: string; credential_id: string }>(token, "passkeys/register/verify/", { credential, label, ...proof });
}
export async function testPasskey(token: string) {
  const optionsJSON = await postAuthentication<Parameters<typeof startAuthentication>[0]["optionsJSON"]>(token, "passkeys/authenticate/options/", {});
  const credential = await startAuthentication({ optionsJSON });
  return postAuthentication<{ verified: boolean }>(token, "passkeys/authenticate/verify/", { credential });
}

// Revoke only the supplied session; never log or persist its token here.
export async function revokeSession(token: string): Promise<boolean> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(`${API_URL}/api/accounts/sign-out/`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      signal: controller.signal,
    });
    return response.status === 200;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

export function clearLoadedAccount(): void {
  accounts = [];
}

export type EnrollmentProof = { authorization?: string; current_password?: string };
export type VerificationState = { verification_id: string; required_factors: number; enabled_factors: string[]; verified_factors: string[]; ready: boolean };
export async function stepUp<T>(token: string, path: string, values: Record<string, unknown>): Promise<T> {
  const {status, body} = await send(`me/step-up/${path}/`, {method: "POST", headers: {Authorization: `Bearer ${token}`, "Content-Type": "application/json"}, body: JSON.stringify(values)});
  if (status < 200 || status >= 300) throw new Error(body.error || "Verification failed");
  return body as T;
}
export async function verifyStepUpPasskey(token: string, verification_id: string) {
  const optionsJSON = await stepUp<Parameters<typeof startAuthentication>[0]["optionsJSON"]>(token, "passkey/options", {verification_id});
  const credential = await startAuthentication({optionsJSON});
  return stepUp<VerificationState>(token, "passkey/verify", {verification_id, credential});
}
export function changeTrust(token: string, trust_level: string, authorization: string) {
  return postAuthentication<AuthenticationSettings>(token, "trust-level/", {trust_level, authorization});
}
export function removeFactor(token: string, payload: Record<string, unknown>, authorization: string) {
  return postAuthentication<{message: string}>(token, "remove/", {...payload, authorization});
}


export async function sensitiveChange(token: string, path: string, values: Record<string, unknown>) {
  const { status, body } = await send(`me/sensitive/${path}/`, {
    method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify(values),
  });
  if (status !== 200) throw new Error(body.error || `Request failed (${status})`);
  if (body.account && getSessionToken() === token) accounts = [body.account];
  return body as { account?: Account; message?: string };
}

// Saves a new profile picture for the signed-in user (User Story 2.2).
// The token decides whose picture changes. Returns any errors, or nothing if it worked.
export async function updateProfilePicture(picture: string): Promise<FormErrors> {
  try {
    const { status, body } = await send("me/picture/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getSessionToken()}`,
      },
      body: JSON.stringify({ picture }),
    });
    if (status !== 200) return body.errors;
    remember(body.account); // show the new picture right away
    return {};
  } catch {
    return { form: SERVER_ERROR };
  }
}
