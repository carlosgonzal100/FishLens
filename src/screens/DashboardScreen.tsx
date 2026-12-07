import { useEffect, useState } from "react";
import { loadAccounts, loadSignedInAccount } from "../auth/accounts";
import Brand from "../components/Brand";

// "Good morning", "Good afternoon", or "Good evening", from the hour of the day.
function greeting(now: Date): string {
  const hour = now.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

// The dashboard/homepage. Only signed-in users can see it.
export default function DashboardScreen({
  onSignOut,
  onViewProfile,
  onOpenChat,
  onOpenLibrary,
  onIdentifyFish,
  onFindAnglers,
  onTimeline,
  onFishingLicense,
}: {
  onSignOut: () => void;
  onViewProfile: () => void;
  onOpenChat: () => void;
  onOpenLibrary: () => void;
  onIdentifyFish: () => void;
  onFindAnglers: () => void;
  onTimeline: () => void;
  onFishingLicense: () => void;
}) {
  const [now, setNow] = useState(() => new Date());
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [firstName, setFirstName] = useState<string | null>(() => loadAccounts()[0]?.firstName ?? null);

  // Checks the time each minute, so the greeting changes from morning to
  // afternoon to evening while the app is open.
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  // Loads the signed-in user's first name for the greeting. With no internet the
  // greeting just leaves the name out.
  useEffect(() => {
    let shown = true;
    void loadSignedInAccount().then(() => {
      if (shown) setFirstName(loadAccounts()[0]?.firstName ?? null);
    });
    return () => {
      shown = false;
    };
  }, []);

  return (
    <main className="dashboard-screen">
      <section className="dashboard-card">
        {/* User Stories 1.4 and 2.1: profile menu with View Profile and Sign Out */}
        <div className="profile-menu">
          <button
            className="profile-button"
            type="button"
            aria-label="Profile"
            aria-expanded={profileMenuOpen}
            aria-haspopup="menu"
            onClick={() => setProfileMenuOpen((open) => !open)}
          >
            <svg aria-hidden="true" viewBox="0 0 24 24">
              <circle cx="12" cy="8" r="4" />
              <path d="M4.8 20c.7-4 3.1-6 7.2-6s6.5 2 7.2 6" />
            </svg>
          </button>
          {profileMenuOpen && (
            <div className="profile-dropdown" role="menu">
              <button type="button" role="menuitem" onClick={onViewProfile}>
                View Profile
              </button>
              <button type="button" role="menuitem" onClick={onSignOut}>
                Sign Out
              </button>
            </div>
          )}
        </div>
        <Brand />

        <div className="dashboard-content">
          <h1>
            {greeting(now)}
            {firstName ? `, ${firstName}` : ""}
          </h1>
          <p className="dashboard-subtitle">What do you want to do today?</p>

          <div className="dashboard-actions">
            {/* User Story 6.1: identify a fish from a photo */}
            <button className="dashboard-action" type="button" onClick={onIdentifyFish}>
              <span className="dashboard-action-icon">
                <svg aria-hidden="true" viewBox="0 0 24 24">
                  <path d="M4 8.5A1.5 1.5 0 0 1 5.5 7h2.2l1.5-2h5.6l1.5 2h2.2A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5Z" />
                  <circle cx="12" cy="13" r="3.5" />
                </svg>
              </span>
              <strong>Identify a fish</strong>
              <span className="dashboard-action-text">Take a photo to find out the species</span>
            </button>

            {/* User Stories 5.1 and 5.2: browse and search the fish library */}
            <button className="dashboard-action" type="button" onClick={onOpenLibrary}>
              <span className="dashboard-action-icon">
                <svg aria-hidden="true" viewBox="0 0 24 24">
                  <path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H11v16H5.5A1.5 1.5 0 0 1 4 18.5Z" />
                  <path d="M13 4h5.5A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5H13Z" />
                  <path d="M6.5 8h2M6.5 11h2M15.5 8h2M15.5 11h2" />
                </svg>
              </span>
              <strong>Fish library</strong>
              <span className="dashboard-action-text">Browse and search Long Island species</span>
            </button>

            {/* User Story 6.2: the AI assistant chat */}
            <button className="dashboard-action" type="button" onClick={onOpenChat}>
              <span className="dashboard-action-icon">
                <svg aria-hidden="true" viewBox="0 0 24 24">
                  <path d="M5 4.5h14a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5h-8.5L6 20v-3.5H5A1.5 1.5 0 0 1 3.5 15V6A1.5 1.5 0 0 1 5 4.5Z" />
                  <path d="M8 9h8M8 12h5" />
                </svg>
              </span>
              <strong>AI assistant</strong>
              <span className="dashboard-action-text">Get bait and location tips</span>
            </button>

           {/* User Story 5.5: fishing license requirements */}
<button
  className="dashboard-action"
  type="button"
  onClick={onFishingLicense}
>
  <span className="dashboard-action-icon">
    <svg aria-hidden="true" viewBox="0 0 24 24">
      <path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Z" />
      <path d="M14 3v6h6" />
      <path d="m8 15 3 3 5-5" />
    </svg>
  </span>
  <strong>Fishing license requirements</strong>
  <span className="dashboard-action-text">
    New York freshwater and saltwater requirements
  </span>
</button>

{/* User Story 3.3: following timeline */}
<button
  className="dashboard-action"
  type="button"
  onClick={onTimeline}
>
  <span className="dashboard-action-icon">
    <svg aria-hidden="true" viewBox="0 0 24 24">
      <path d="M3 12h4l3-8 4 16 3-8h4" />
    </svg>
  </span>
  <strong>Following timeline</strong>
  <span className="dashboard-action-text">
    Recent catches from followed anglers
  </span>
</button>
            {/* User Stories 3.1 and 3.2: find and follow other anglers */}
            <button className="dashboard-action" type="button" onClick={onFindAnglers}>
              <span className="dashboard-action-icon">
                <svg aria-hidden="true" viewBox="0 0 24 24">
                  <circle cx="9" cy="8" r="3.5" />
                  <path d="M3 19.5c.6-3.4 2.6-5.2 6-5.2s5.4 1.8 6 5.2" />
                  <path d="M17 8v6M14 11h6" />
                </svg>
              </span>
              <strong>Find anglers</strong>
              <span className="dashboard-action-text">Follow other anglers</span>
            </button>
          </div>
        </div>

      </section>
    </main>
  );
}
