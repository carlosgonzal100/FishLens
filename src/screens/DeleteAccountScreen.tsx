import { useRef, useState } from "react";
import IdentityVerificationModal from "../IdentityVerificationModal";
import { sensitiveChange } from "../auth/accounts";
import { getSessionToken, getSignedInUsername } from "../auth/session";
import { removeLocalCatches } from "../catches/catches";
import "../authentication-settings.css";
import "./DeleteAccountScreen.css";

type Props = { onBack: () => void; onDeleted: () => void };
export default function DeleteAccountScreen({ onBack, onDeleted }: Props) {
  const [verifying, setVerifying] = useState(false);
  const [authorization, setAuthorization] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);
  const token = getSessionToken();
  async function confirm() {
    if (lock.current || !token || !authorization) return;
    lock.current = true; setBusy(true); setError("");
    const username = getSignedInUsername();
    try {
      await sensitiveChange(token, "delete", { confirmed: true, authorization });
      if (username) removeLocalCatches(username);
      if (getSessionToken() === token) onDeleted();
    } catch (e) {
      setError((e instanceof Error ? e.message : "Deletion could not be confirmed.") + " Verify again if your account is still active.");
      setAuthorization(null);
    } finally { lock.current = false; setBusy(false); }
  }
  return <main className="delete-account-screen"><section className="delete-account-card">
    <button type="button" className="delete-account-back" disabled={busy || verifying} onClick={onBack}>← Back to Profile</button>
    <h1>Delete Account</h1>
    <p className="delete-account-warning">Permanent deletion cannot be undone. Your account, profile picture and authentication credentials will be removed.</p>
    <p>Verify your identity according to your current trust level before confirming deletion.</p>
    {error && <p role="alert">{error}</p>}
    {!token && <p role="alert">Please sign in again.</p>}
    {!authorization ? <button type="button" className="delete-account-button" disabled={!token || busy || verifying} onClick={() => {setError("");setVerifying(true);}}>Delete My Account</button> :
      <div className="delete-account-panel"><h2>Confirm permanent deletion</h2><p>Your identity has been verified. Are you sure you want to permanently delete your account?</p>
        <button type="button" className="delete-account-button" disabled={busy} onClick={() => void confirm()}>{busy ? "Deleting…" : "Permanently delete my account"}</button>
        <button type="button" disabled={busy} onClick={() => setAuthorization(null)}>Cancel</button>
      </div>}
    {verifying && token && <IdentityVerificationModal token={token} action="delete_account" payload={{confirmed:true}} bootstrap={false} onCancel={() => setVerifying(false)} onComplete={proof => {setVerifying(false);setAuthorization(proof.authorization ?? null);}} />}
  </section></main>;
}
