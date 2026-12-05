import { useState, useRef, type FormEvent } from "react";
import { getSessionToken, startSession } from "../auth/session";
import { loadAccounts, sensitiveChange, type EnrollmentProof } from "../auth/accounts";
import IdentityVerificationModal from "../IdentityVerificationModal";
import "../authentication-settings.css";
import "./SensitiveAccountScreen.css";

type Kind = "username" | "email" | "password";
export default function SensitiveAccountScreen({onBack,onPasswordChanged}: {onBack:()=>void;onPasswordChanged:()=>void}) {
  const [kind,setKind]=useState<Kind>("username"), [value,setValue]=useState(""), [code,setCode]=useState("");
  const [step,setStep]=useState<"choose"|"edit"|"verify"|"pending">("choose");
  const [error,setError]=useState(""), [notice,setNotice]=useState(""), [busy,setBusy]=useState(false);
  const lock=useRef(false);
  const token=getSessionToken();
  const account=loadAccounts()[0];
  function reset(){setStep("choose");setValue("");setCode("");setError("");}
  function begin(k:Kind){reset();setNotice("");setKind(k);setStep("edit");}
  function submit(e:FormEvent<HTMLFormElement>){e.preventDefault();setError("");
    const v=kind==="password"?value:value.trim().toLowerCase();
    if(kind==="username"&&(v.length<8||v.length>16)){setError("Username must contain 8–16 characters.");return;}
    if(kind==="email"&&(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)||v.length>254)){setError("Enter a valid email address.");return;}
    if(kind==="password"&&(v.length<8||v.length>256||!/\p{L}/u.test(v)||!/[0-9]/.test(v)||!(/[^\p{L}\p{N}\s]/u.test(v)))){setError("Password needs 8–256 characters, a letter, a number and a special character.");return;}
    setValue(v);setStep("verify");
  }
  async function complete(proof:EnrollmentProof){if(!token||lock.current)return;lock.current=true;setBusy(true);setError("");
    try{const result=await sensitiveChange(token,kind==="email"?"email/request":kind,{value,authorization:proof.authorization});
      if(getSessionToken()!==token)return;
      if(kind==="password"){reset();onPasswordChanged();return;}
      if(kind==="email"){setStep("pending");setNotice("Code sent to the new email. Your old email remains active.");}
      else{if(result.account)startSession(result.account.username);reset();setNotice("Username changed.");}
    }catch(e){setError(e instanceof Error?e.message:"Request failed");setStep("edit");if(kind==="password")setValue("");}
    finally{lock.current=false;setBusy(false);}
  }
  async function confirm(e:FormEvent<HTMLFormElement>){e.preventDefault();if(!token||lock.current)return;lock.current=true;setBusy(true);setError("");
    try{await sensitiveChange(token,"email/verify",{code});if(getSessionToken()!==token)return;reset();setNotice("New email verified and activated.");}
    catch(e){setError(e instanceof Error?e.message:"Verification failed");}finally{lock.current=false;setBusy(false);}}
  return <main className="sensitive-screen"><section className="sensitive-card">
    <button disabled={busy} className="sensitive-link" onClick={onBack}>← Back to profile</button><h1>Manage sensitive account information</h1>
    {!account||!token?<p role="alert">Your signed-in account could not be loaded.</p>:<>
      <p><strong>Current username:</strong> {account.username}</p><p><strong>Active email:</strong> {account.email}</p>
      <div className="sensitive-actions">{(["username","email","password"] as Kind[]).map(k=><button key={k} disabled={busy||step==="verify"} onClick={()=>begin(k)}>Change {k}</button>)}</div>
      {step==="edit"&&<form className="sensitive-panel" onSubmit={submit} noValidate><h2>Change {kind}</h2><label htmlFor="sensitive-value">New {kind}</label><input id="sensitive-value" type={kind==="password"?"password":kind==="email"?"email":"text"} autoComplete={kind==="password"?"new-password":kind} value={value} onChange={e=>setValue(e.target.value)}/><button disabled={busy}>Verify identity</button><button type="button" onClick={reset}>Cancel</button></form>}
      {step==="verify"&&!busy&&<IdentityVerificationModal token={token} action={`change_${kind}`} payload={{value}} bootstrap={false} onComplete={p=>void complete(p)} onCancel={reset}/>}
      {step==="pending"&&<form className="sensitive-panel" onSubmit={confirm}><h2>Verify new email</h2><p>Code sent to {value}. Your current email remains active.</p><label htmlFor="new-email-code">Verification code</label><input id="new-email-code" inputMode="numeric" maxLength={6} value={code} onChange={e=>setCode(e.target.value)}/><button disabled={busy||!/^\d{6}$/.test(code)}>Confirm email</button><button type="button" disabled={busy} onClick={reset}>Close</button></form>}
      {busy&&<p role="status">Processing…</p>}{error&&<p role="alert" className="sensitive-error">{error}</p>}{notice&&<p role="status">{notice}</p>}
    </>}</section></main>;
}
