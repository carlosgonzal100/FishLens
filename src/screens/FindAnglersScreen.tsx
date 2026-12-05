import { FormEvent, useState } from "react";
import { getInitials } from "../profile/profile";
import { MIN_SEARCH_LETTERS, searchAnglers, type AnglerCard } from "../social/anglers";
import "./SocialScreens.css";

// User Story 3.1: find other anglers by username, then open a profile to follow them.
export default function FindAnglersScreen({
  onBack,
  onOpenAngler,
}: {
  onBack: () => void;
  onOpenAngler: (username: string) => void;
}) {
  const [text, setText] = useState("");
  const [searched, setSearched] = useState(""); // the text the results are for
  const [results, setResults] = useState<AnglerCard[] | null>(null);
  const [error, setError] = useState("");
  const [searching, setSearching] = useState(false);

  const search = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); // stop the page from reloading
    setError("");
    const wanted = text.trim();
    if (wanted.length < MIN_SEARCH_LETTERS) {
      setResults(null);
      setError(`Type at least ${MIN_SEARCH_LETTERS} letters of a username.`);
      return;
    }

    setSearching(true);
    const result = await searchAnglers(wanted);
    setSearching(false);
    setSearched(wanted);
    if ("data" in result) {
      setResults(result.data);
    } else {
      setResults(null);
      setError(result.error);
    }
  };

  return (
    <main className="dashboard-screen">
      <section className="profile-card">
        <button className="profile-back" type="button" onClick={onBack}>
          ← Back
        </button>
        <h1 className="social-title">Find anglers</h1>

        <form className="social-search" onSubmit={search} noValidate>
          <label htmlFor="angler-search">Search by username</label>
          <div className="social-search-row">
            <input
              id="angler-search"
              type="search"
              autoComplete="off"
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
            <button className="button button-primary" type="submit" disabled={searching}>
              Search
            </button>
          </div>
        </form>

        {error && (
          <p className="form-message form-error" role="alert">
            {error}
          </p>
        )}

        {results?.length === 0 && <p className="profile-empty">No anglers match "{searched}".</p>}

        {results && results.length > 0 && (
          <ul className="social-list" aria-label="Anglers">
            {results.map((angler) => (
              <li key={angler.username}>
                <button className="angler-row" type="button" onClick={() => onOpenAngler(angler.username)}>
                  <span className="angler-initials" aria-hidden="true">
                    {getInitials(angler)}
                  </span>
                  <span className="angler-names">
                    <strong>
                      {angler.firstName} {angler.lastName}
                    </strong>
                    <span>@{angler.username}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
