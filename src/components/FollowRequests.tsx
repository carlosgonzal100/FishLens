import { ChangeEvent, useEffect, useState } from "react";
import {
  answerFollowRequest,
  loadFollowRequests,
  setAccountPrivate,
  type AnglerCard,
} from "../social/anglers";
import "../screens/SocialScreens.css";

type Message = { kind: "error" | "success"; text: string } | null;

// User Story 3.2 - Follow Private Accounts, on the signed-in user's own profile:
// a switch to make the account private, and the follow requests waiting for an answer.
export default function FollowRequests({ initiallyPrivate }: { initiallyPrivate: boolean }) {
  const [isPrivate, setIsPrivate] = useState(initiallyPrivate);
  const [requests, setRequests] = useState<AnglerCard[] | null>(null);
  const [message, setMessage] = useState<Message>(null);
  const [busy, setBusy] = useState(false);

  // AC2: load the follow requests sent to this account.
  useEffect(() => {
    let shown = true;
    void loadFollowRequests().then((result) => {
      if (!shown) return;
      if ("data" in result) setRequests(result.data);
      else setMessage({ kind: "error", text: result.error });
    });
    return () => {
      shown = false;
    };
  }, []);

  const changePrivacy = async (event: ChangeEvent<HTMLInputElement>) => {
    const makePrivate = event.currentTarget.checked;
    setBusy(true);
    setMessage(null);
    const result = await setAccountPrivate(makePrivate);
    setBusy(false);
    if ("error" in result) {
      setMessage({ kind: "error", text: result.error });
      return;
    }
    setIsPrivate(makePrivate);
    // Going public accepts every waiting request, so none are left.
    if (!makePrivate) setRequests([]);
    setMessage({
      kind: "success",
      text: makePrivate
        ? "Your account is private. New followers need your approval."
        : "Your account is public. Anyone can follow you.",
    });
  };

  // AC3 (approve) and AC4 (decline)
  const answer = async (username: string, choice: "approve" | "decline") => {
    setBusy(true);
    setMessage(null);
    const result = await answerFollowRequest(username, choice);
    setBusy(false);
    if ("error" in result) {
      setMessage({ kind: "error", text: result.error });
      return;
    }
    setRequests(result.data);
    setMessage({
      kind: "success",
      text: choice === "approve" ? `@${username} now follows you.` : `You declined @${username}'s request.`,
    });
  };

  return (
    <section className="social-section" aria-labelledby="follow-requests-title">
      <label className="social-switch">
        <input type="checkbox" checked={isPrivate} disabled={busy} onChange={changePrivacy} />
        Private account
      </label>
      <p className="social-hint">When your account is private, people have to ask before they can follow you.</p>

      <h2 id="follow-requests-title">Follow requests</h2>

      {message && (
        <p
          className={`form-message ${message.kind === "error" ? "form-error" : "form-success"}`}
          role={message.kind === "error" ? "alert" : "status"}
        >
          {message.text}
        </p>
      )}

      {requests?.length === 0 && <p className="profile-empty">No follow requests right now.</p>}

      {requests && requests.length > 0 && (
        <ul className="social-list" aria-label="Follow requests">
          {requests.map((request) => (
            <li key={request.username} className="social-request">
              <span className="angler-names">
                <strong>
                  {request.firstName} {request.lastName}
                </strong>
                <span>@{request.username}</span>
              </span>
              <span className="social-request-actions">
                <button
                  className="profile-edit-button"
                  type="button"
                  disabled={busy}
                  aria-label={`Approve @${request.username}`}
                  onClick={() => void answer(request.username, "approve")}
                >
                  Approve
                </button>
                <button
                  className="profile-cancel-button"
                  type="button"
                  disabled={busy}
                  aria-label={`Decline @${request.username}`}
                  onClick={() => void answer(request.username, "decline")}
                >
                  Decline
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
