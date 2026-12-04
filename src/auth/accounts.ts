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
