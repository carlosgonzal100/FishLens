import { useEffect, useState } from "react";
import { getInitials } from "../profile/profile";
import {
  followAngler,
  loadAngler,
  unfollowAngler,
  type AnglerProfile,
  type Result,
} from "../social/anglers";
import "./SocialScreens.css";

// User Stories 3.1 (Follow Users) and 3.2 (Follow Private Accounts): another
// angler's profile, with a button to follow, unfollow, or cancel a follow request.
export default function AnglerProfileScreen({ username, onBack }: { username: string; onBack: () => void }) {
  const [angler, setAngler] = useState<AnglerProfile | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let shown = true;
    void loadAngler(username).then((result) => {
      if (!shown) return;
      if ("data" in result) setAngler(result.data);
      else setError(result.error);
    });
    return () => {
      shown = false;
    };
  }, [username]);

  // Follows or unfollows, then shows the profile the backend sends back.
  const change = async (action: (username: string) => Promise<Result<AnglerProfile>>) => {
    setBusy(true);
    setError("");
    const result = await action(username);
    setBusy(false);
    if ("data" in result) setAngler(result.data);
    else setError(result.error);
  };

  const errorMessage = error && (
    <p className="form-message form-error" role="alert">
      {error}
    </p>
  );

  if (!angler) {
    return (
      <main className="dashboard-screen">
        <section className="profile-card">
          <button className="profile-back" type="button" onClick={onBack}>
            ← Back
          </button>
          {errorMessage || <p className="profile-empty">Loading profile…</p>}
        </section>
      </main>
    );
  }

  return (
    <main className="dashboard-screen">
      <section className="profile-card">
        <button className="profile-back" type="button" onClick={onBack}>
          ← Back
        </button>

        <header className="profile-header">
          <div className="profile-avatar" role="img" aria-label="Profile picture">
            {angler.profilePicture ? <img src={angler.profilePicture} alt="" /> : getInitials(angler)}
          </div>
          <div>
            <h1>
              {angler.firstName} {angler.lastName}
            </h1>
            <p className="profile-username">@{angler.username}</p>
            {angler.isPrivate && <span className="social-private-tag">Private account</span>}
          </div>
        </header>

        <div className="profile-stats">
          <div className="profile-stat">
            <strong>{angler.followers}</strong>
            <span>Followers</span>
          </div>
          <div className="profile-stat">
            <strong>{angler.following}</strong>
            <span>Following</span>
          </div>
        </div>

        {!angler.isMe && angler.followStatus === "none" && (
          // US 3.1 AC1 (public) and US 3.2 AC1 (private)
          <button
            className="button button-primary"
            type="button"
            disabled={busy}
            onClick={() => void change(followAngler)}
          >
            {angler.isPrivate ? "Request to follow" : "Follow"}
          </button>
        )}

        {angler.followStatus === "requested" && (
          <>
            <p className="form-message form-success" role="status">
              Follow request sent. @{angler.username} needs to approve it.
            </p>
            <button
              className="button button-secondary"
              type="button"
              disabled={busy}
              onClick={() => void change(unfollowAngler)}
            >
              Cancel request
            </button>
          </>
        )}

        {angler.followStatus === "following" && (
          // US 3.1 AC2
          <button
            className="button button-secondary"
            type="button"
            disabled={busy}
            onClick={() => void change(unfollowAngler)}
          >
            Unfollow
          </button>
        )}

        {errorMessage}

        {angler.canViewActivity ? (
          // US 3.2 AC3: followers of a private account can see its fishing activity.
          // Catches aren't saved on the server yet, so there's nothing to list here
          // until the following timeline (User Story 3.3).
          <section className="social-activity" aria-labelledby="angler-activity-title">
            <h2 id="angler-activity-title">Fishing activity</h2>
            <p className="profile-empty">@{angler.username} hasn't shared any catches yet.</p>
          </section>
        ) : (
          <p className="profile-empty">
            This account is private. Only approved followers can see @{angler.username}'s catches.
          </p>
        )}
      </section>
    </main>
  );
}
