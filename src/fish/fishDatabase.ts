// Loads fish species from the fish database (User Story 5.1) through the
// Django backend.
//
// Offline mode: every fish loaded is also saved on the device, and the app saves
// the whole library when it opens (saveFishLibraryForOffline). When the server
// can't be reached, the saved copy is shown instead.

import { API_URL } from "../auth/accounts";
import { getSessionToken } from "../auth/session";

const SERVER_ERROR = "We can't reach the fish database right now. Please try again.";

// What the library grid shows for each species.
export type FishCard = {
  slug: string;
  commonName: string;
  water: "saltwater" | "freshwater"; // where Long Island anglers usually catch it
  picture: string | null;
};

// Everything stored for one species. Empty text means it hasn't been added yet.
export type FishDetails = FishCard & {
  scientificName: string;
  features: string;
  habitat: string;
  bestBait: string;
  morePictures: string[];
};

type Result<T> = { data: T } | { error: string };

// Returns null when the server couldn't be reached or didn't answer properly,
// so the saved copy can be used instead.
async function get<T>(path: string): Promise<Result<T> | null> {
  try {
    const response = await fetch(`${API_URL}/api/fish/${path}`, {
      headers: { Authorization: `Bearer ${getSessionToken()}` },
    });
    if (response.status >= 500) return null;
    const body = await response.json();
    if (response.status === 200) return { data: body.fish };
    // e.g. "Please sign in again." or "That fish isn't in the database."
    return { error: body.errors?.form ?? SERVER_ERROR };
  } catch {
    return null;
  }
}

// The copy of the library saved on the device for offline use.
const SAVED_LIBRARY_KEY = "fishlens-saved-fish-library";
type SavedLibrary = { list: FishCard[] | null; details: Record<string, FishDetails> };

function readSavedLibrary(): SavedLibrary {
  try {
    const saved = JSON.parse(window.localStorage.getItem(SAVED_LIBRARY_KEY) ?? "null");
    if (saved && typeof saved.details === "object") return saved;
  } catch {
    // A missing or damaged copy is the same as no copy.
  }
  return { list: null, details: {} };
}

function saveLibrary(change: (library: SavedLibrary) => void) {
  const library = readSavedLibrary();
  change(library);
  try {
    window.localStorage.setItem(SAVED_LIBRARY_KEY, JSON.stringify(library));
  } catch {
    // Storage is full or blocked: the app still works online.
  }
}

// AC1: every species in the database, in alphabetical order.
export async function loadFishList(): Promise<Result<FishCard[]>> {
  const result = await get<FishCard[]>("");
  if (result && "data" in result) saveLibrary((library) => (library.list = result.data));
  if (result) return result;
  const saved = readSavedLibrary().list;
  return saved ? { data: saved } : { error: SERVER_ERROR };
}

// AC2: the information stored for one species.
export async function loadFish(slug: string): Promise<Result<FishDetails>> {
  const result = await get<FishDetails>(`${encodeURIComponent(slug)}/`);
  if (result && "data" in result) saveLibrary((library) => (library.details[slug] = result.data));
  if (result) return result;
  const saved = readSavedLibrary().details[slug];
  return saved ? { data: saved } : { error: SERVER_ERROR };
}

// Saves every fish on the device while there's internet, so the whole library
// can be read offline later.
export async function saveFishLibraryForOffline() {
  const list = await loadFishList();
  if (!("data" in list)) return;
  for (const fish of list.data) await loadFish(fish.slug);
}

// Whether a fish's page can be opened, even with no internet.
export function isFishSaved(slug: string): boolean {
  return slug in readSavedLibrary().details;
}
