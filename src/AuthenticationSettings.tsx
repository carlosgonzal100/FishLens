import { useEffect, useRef, useState } from "react";
import { getAuthenticationSettings, requestEmailVerification, verifyEmailVerification, startAuthenticatorEnrollment, verifyAuthenticatorEnrollment, listPasskeys, registerPasskey, testPasskey, type PasskeySummary } from "./auth/accounts";
import { getSessionToken } from "./auth/session";
import "./authentication-settings.css";
import IdentityVerificationModal from "./IdentityVerificationModal";
import {changeTrust, removeFactor, type EnrollmentProof} from "./auth/accounts";

type Factor = "email" | "authenticator" | "passkeys";
type Trust = "Lenient" | "Moderate" | "Strict";
const requirements: Record<Trust, number> = { Lenient: 1, Moderate: 2, Strict: 3 };
const names: Record<Factor, string> = { email: "Email verification", authenticator: "Google Authenticator", passkeys: "Passkeys" };
const factors: Factor[] = ["email", "authenticator", "passkeys"];

export default function AuthenticationSettings({ onBack }: { onBack: () => void }) {
  const [enabled, setEnabled] = useState<Factor[]>([]);
  const [trust, setTrust] = useState<Trust>("Lenient");
  const [loaded, setLoaded] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const [proof,setProof] = useState<EnrollmentProof>({});
  const [pending,setPending] = useState<{action:string; payload:Record<string,unknown>; finish:(p:EnrollmentProof)=>void}|null>(null);
  function authorize(action:string,payload:Record<string,unknown>,finish:(p:EnrollmentProof)=>void) {setError("");setNotice("");setPending({action,payload,finish});}
  function refreshChange(action:string,payload:Record<string,unknown>) {
    authorize(action,payload,p=>void run(async token=>{
      if(!p.authorization) throw new Error("Authorization required");
      if(action==="change_trust_level") await changeTrust(token,String(payload.trust_level),p.authorization);
      else await removeFactor(token,payload,p.authorization);
      setLoaded(false);setPasskeys(null);
      const settings=await getAuthenticationSettings(token);setEnabled(settings.enabled_factors);setTrust(settings.trust_level);setLoaded(true);setPasskeys(await listPasskeys(token));setNotice("Authentication settings updated.");
    }));
  }
  const [passkeys, setPasskeys] = useState<PasskeySummary[] | null>(null);
  const [label, setLabel] = useState("");
  const [open, setOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [setupKey, setSetupKey] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    let cancelled = false;
    const token = getSessionToken();
    async function load() {
      try {
        if (!token) throw new Error("Please sign in again.");
        const settings = await getAuthenticationSettings(token);
        if (!cancelled) { setEnabled(settings.enabled_factors); setTrust(settings.trust_level); setLoaded(true); }
        try { const keys = await listPasskeys(token); if (!cancelled) setPasskeys(keys); }
        catch { if (!cancelled) setError("Unable to load passkey list. Reopen this page to retry."); }
      } catch { if (!cancelled) setError("Unable to load authentication settings. Please try again."); }
      finally { if (!cancelled) setLoading(false); }
    }
    void load();
    return () => { cancelled = true; };
  }, []);
  async function run(action: (token: string) => Promise<void>) {
    if (lock.current) return;
    lock.current = true; setBusy(true); setError(""); setNotice("");
    try {
      const token = getSessionToken();
      if (!token) throw new Error("Please sign in again.");
      await action(token);
    } catch (e) { setError(e instanceof Error ? (e.name === "NotAllowedError" ? "Passkey request cancelled, timed out, or unavailable. Try again." : e.message) : "Request failed. Please try again."); }
    finally { lock.current = false; setBusy(false); }
  }
  function requestCode() {
    void run(async token => {
      const result = await requestEmailVerification(token, proof);
      setCode(""); setNotice(result.message + " The code expires in 10 minutes.");
    });
  }
  function verifyCode() {
    if (!/^[0-9]{6}$/.test(code)) { setError("Enter exactly six digits."); return; }
    void run(async token => {
      const result = await verifyEmailVerification(token, code, proof);
      if (!result.email_verified) throw new Error("Email verification was not confirmed.");
      setProof({}); setCode(""); setOpen(false); setLoaded(false);
      setNotice("Email verified. Refreshing settings...");
      try {
        const settings = await getAuthenticationSettings(token);
        setEnabled(settings.enabled_factors); setTrust(settings.trust_level); setLoaded(true);
        setNotice(result.message);
      } catch { setError("Email verification succeeded, but settings could not be refreshed. Reopen this page."); }
    });
  }
  function startAuthenticator() {
    void run(async token => {
      const result = await startAuthenticatorEnrollment(token, proof);
      const uri = new URL(result.setup_uri);
      const secret = uri.searchParams.get("secret");
      if (uri.protocol !== "otpauth:" || uri.hostname !== "totp" || !secret || !/^[A-Z2-7]+$/i.test(secret)) {
        throw new Error("Invalid authenticator setup response.");
      }
      setSetupKey(secret); setCode(""); setNotice("Setup started. Complete verification within 10 minutes.");
    });
  }
  function verifyAuthenticator() {
    if (!/^[0-9]{6}$/.test(code)) { setError("Enter exactly six digits."); return; }
    void run(async token => {
      const result = await verifyAuthenticatorEnrollment(token, code, proof);
      if (!result.authenticator_verified) throw new Error("Authenticator activation was not confirmed.");
      setProof({}); setSetupKey(""); setCode(""); setAuthOpen(false); setLoaded(false);
      try {
        const settings = await getAuthenticationSettings(token);
        setEnabled(settings.enabled_factors); setTrust(settings.trust_level); setLoaded(true);
        setNotice(result.message);
      } catch { setError("Authenticator activated, but settings could not be refreshed. Reopen this page."); }
    });
  }
  function addPasskey(p: EnrollmentProof) {
    void run(async token => {
      if (!window.isSecureContext || !window.PublicKeyCredential) throw new Error("WebAuthn is unavailable in this browser context.");
      const result = await registerPasskey(token, label.trim() || "Passkey", p);
      setLabel(""); setLoaded(false); setPasskeys(null);
      try {
        const settings = await getAuthenticationSettings(token);
        setEnabled(settings.enabled_factors); setTrust(settings.trust_level); setLoaded(true);
        setPasskeys(await listPasskeys(token)); setNotice(result.message);
      } catch { setError("Passkey registered, but refresh failed. Reopen this page."); }
    });
  }
  function authenticatePasskey() {
    void run(async token => {
      const result = await testPasskey(token);
      if (!result.verified) throw new Error("Passkey authentication was not confirmed.");
      setNotice("Passkey authentication successful. No sensitive account action was authorized.");
    });
  }
  return <main className="auth-settings"><section className="auth-settings-card">
    <button className="auth-back" onClick={onBack} disabled={busy} type="button">← Back to profile</button>
    <h1>Authentication settings</h1>
    {loading && <p role="status">Loading authentication settings...</p>}
    <p>Configure authentication methods and verification requirements for sensitive account actions.</p>
    <p className="auth-warning" role="status">Changes require your current trust level. First enrollment requires your password. Complete enrollment promptly after verification.</p>
    <h2>Authentication methods</h2>
    {factors.map(factor => <div className="auth-factor" key={factor}>
      <div><strong>{names[factor]}</strong><small>{!loaded ? "Status unavailable" : enabled.includes(factor) ? "Active" : "Not configured"}</small></div>
      {factor !== "passkeys" && (enabled.includes(factor) ? <button type="button" disabled={!loaded || busy || enabled.length <= requirements[trust]} onClick={()=>refreshChange("remove_factor",{factor})}>Remove</button> : <button type="button" disabled={!loaded || busy} onClick={()=>authorize("add_factor",{factor},p=>{setProof(p);setCode("");if(factor==="email")setOpen(true);else setAuthOpen(true)})}>Configure</button>)}
    </div>)}
    <div className="auth-factor"><div>
      <strong>Registered passkeys</strong>
      <small>{passkeys === null ? "List unavailable" : `${passkeys.length} registered · collectively one factor`}</small>
      {passkeys !== null && <ul>{passkeys.map(key => <li key={key.id}>{key.label} <button type="button" disabled={busy || !loaded || (passkeys.length===1 && enabled.length<=requirements[trust])} onClick={()=>refreshChange("remove_factor",{factor:"passkey",credential_id:key.id})}>Remove</button></li>)}</ul>}
      <label htmlFor="passkey-label">Passkey name</label>
      <input id="passkey-label" maxLength={80} value={label} disabled={busy} onChange={e => setLabel(e.target.value)} placeholder="Windows Hello" />
      <button type="button" disabled={!loaded || busy || open || authOpen || passkeys === null} onClick={()=>authorize("add_factor",{factor:"passkey"},addPasskey)}>Add passkey</button>
      <button type="button" disabled={!loaded || busy || open || authOpen || !passkeys?.length} onClick={authenticatePasskey}>Test passkey</button>
    </div></div>
    <h2>Trust level</h2>
    <div className="auth-levels">{(["Lenient", "Moderate", "Strict"] as Trust[]).map(level => <button key={level} type="button" disabled={!loaded || busy || level===trust || enabled.length<requirements[level]} onClick={()=>refreshChange("change_trust_level",{trust_level:level})} aria-pressed={loaded && trust === level}><strong>{level}</strong><small>{requirements[level]} {requirements[level] === 1 ? "factor" : "factors"} required</small></button>)}</div>
    {loaded && <p>Current trust level: <strong>{trust}</strong>. Configured factors: {enabled.length} of 3.</p>}
    {!open && !authOpen && error && <p className="auth-error" role="alert">{error}</p>}
    {!open && !authOpen && notice && <p role="status">{notice}</p>}
    {open && <div className="auth-modal-backdrop"><section className="auth-modal" role="dialog" aria-modal="true" aria-label="Email verification enrollment">
      <h2>Verify your email</h2><p>Request a code for your registered email address.</p>
      <button type="button" disabled={busy} onClick={requestCode}>Send verification code</button>
      <label htmlFor="auth-code">Verification code</label><input id="auth-code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} disabled={busy} value={code} onChange={e => setCode(e.target.value)} placeholder="Enter six-digit code" />
      <button type="button" disabled={busy || !/^[0-9]{6}$/.test(code)} onClick={verifyCode}>Verify code</button>
      {notice && <p role="status">{notice}</p>}{error && <p className="auth-error" role="alert">{error}</p>}
      <button type="button" disabled={busy} onClick={() => { setProof({}); setOpen(false); setCode(""); setError(""); setNotice(""); }}>Cancel</button>
    </section></div>}
    {authOpen && <div className="auth-modal-backdrop"><section className="auth-modal" role="dialog" aria-modal="true" aria-label="Google Authenticator enrollment">
      <h2>Google Authenticator setup</h2>
      {!setupKey && <button type="button" disabled={busy} onClick={startAuthenticator}>Generate setup key</button>}
      {setupKey && <><p>In Google Authenticator, choose Enter a setup key. Enter FishLens as the account name and choose Time based.</p><code style={{overflowWrap: "anywhere", userSelect: "all"}}>{setupKey}</code><p>Keep this key private.</p></>}
      <p>If setup is already pending, use the key you previously entered in your app. If you lost it, wait for enrollment to expire before starting again.</p>
      <label htmlFor="totp-code">Authenticator code</label><input id="totp-code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} disabled={busy} value={code} onChange={e => setCode(e.target.value)} placeholder="Enter six-digit code" />
      <button type="button" disabled={busy || !/^[0-9]{6}$/.test(code)} onClick={verifyAuthenticator}>Verify code</button>
      {notice && <p role="status">{notice}</p>}{error && <p className="auth-error" role="alert">{error}</p>}
      <button type="button" disabled={busy} onClick={() => { setProof({}); setAuthOpen(false); setSetupKey(""); setCode(""); setError(""); setNotice(""); }}>Close</button>
    </section></div>}
    {pending && <IdentityVerificationModal token={getSessionToken() || ""} action={pending.action} payload={pending.payload} bootstrap={pending.action==="add_factor" && enabled.length===0} onCancel={()=>setPending(null)} onComplete={p=>{const finish=pending.finish;setPending(null);finish(p)}}/>}
  </section></main>;
}
