import { useEffect, useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { apiRequest } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useAuth, extractApiErrorMessage } from "./authContextHelpers";

export function AccountSecurityPage() {
  const { user, loading } = useAuth();
  const [status, setStatus] = useState<{ enabled: boolean; configured: boolean } | null>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [device, setDevice] = useState<{ device_id: string; secret: string } | null>(null);
  const [codes, setCodes] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [contacts, setContacts] = useState<Record<string, boolean>>({});
  const [channel, setChannel] = useState<"email" | "mobile">("email");
  const [contactPassword, setContactPassword] = useState("");
  const [contactChallenge, setContactChallenge] = useState("");
  const [contactCode, setContactCode] = useState("");
  async function startContact(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      const r = await apiRequest<{challenge_id: string}>("/auth/recovery/contact/", {
        method: "POST", body: JSON.stringify({ channel, password: contactPassword }),
      });
      setContactChallenge(r.data.challenge_id); setContactPassword("");
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  async function verifyContact(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      await apiRequest("/auth/recovery/contact/verify/", { method: "POST",
        body: JSON.stringify({ challenge_id: contactChallenge, code: contactCode }) });
      setContactChallenge(""); setContactCode("");
      setContacts((await apiRequest<Record<string, boolean>>("/auth/recovery/contact/")).data);
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  useEffect(() => {
    if (user) void apiRequest<Record<string, boolean>>("/auth/recovery/contact/")
      .then(r => setContacts(r.data)).catch(e => setError(extractApiErrorMessage(e)));
    if (user) void apiRequest<{enabled: boolean; configured: boolean}>("/auth/mfa/device/")
      .then(r => setStatus(r.data)).catch(e => setError(extractApiErrorMessage(e)));
  }, [user]);
  async function enroll(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      const r = await apiRequest<{device_id: string; secret: string}>("/auth/mfa/device/", {
        method: "POST", body: JSON.stringify({ password }),
      });
      setDevice(r.data); setPassword("");
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  async function verify(e: FormEvent) {
    e.preventDefault(); if (!device) return; setBusy(true); setError("");
    try {
      const r = await apiRequest<{recovery_codes: string[]}>("/auth/mfa/enrollment/verify/", {
        method: "POST", body: JSON.stringify({ device_id: device.device_id, code }),
      });
      setCodes(r.data.recovery_codes); setDevice(null); setCode("");
      setStatus({ enabled: true, configured: true });
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  async function changePassword(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      await apiRequest("/auth/password/change/", {method: "POST", body: JSON.stringify({current_password: currentPassword, new_password: newPassword})});
      setCurrentPassword(""); setNewPassword(""); window.location.assign("/login");
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  if (loading) return <p>Loading account security...</p>;
  if (!user) return <Navigate to="/login" replace />;
  return <main className="mx-auto w-full max-w-2xl space-y-4 p-6">
    <h1 className="text-2xl font-bold">Account security</h1>
    {error && <p role="alert" className="text-danger">{error}</p>}
    <Card className="space-y-4 p-5">
      <h2 className="font-semibold">Change password</h2>
      <form className="space-y-3" onSubmit={changePassword}>
        <label>Current password<input className="block border border-line bg-canvas p-2" type="password" autoComplete="current-password" required value={currentPassword} onChange={e => setCurrentPassword(e.target.value)} /></label>
        <label>New password<input className="block border border-line bg-canvas p-2" type="password" autoComplete="new-password" required value={newPassword} onChange={e => setNewPassword(e.target.value)} /></label>
        <p className="text-sm text-muted">Changing your password signs out all sessions.</p>
        <Button disabled={busy}>Change password</Button>
      </form>
    </Card>
    <Card className="space-y-4 p-5">
      <h2 className="font-semibold">Authenticator</h2>
      {status && !status.configured && <p>Authenticator encryption has not been configured.</p>}
      {status?.enabled ? <p>Multifactor authentication is enabled.</p> : device ?
        <form className="space-y-3" onSubmit={verify}>
          <p>Add this secret to your authenticator. Keep it private.</p>
          <code className="block break-all">{device.secret}</code>
          <label>Authenticator code<input className="block border p-2" value={code} onChange={e => setCode(e.target.value)} autoComplete="one-time-code" required /></label>
          <Button disabled={busy}>Verify enrollment</Button>
        </form> :
        <form className="space-y-3" onSubmit={enroll}>
          <label>Current password<input className="block border p-2" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" required /></label>
          <Button disabled={busy || !status?.configured}>Set up authenticator</Button>
        </form>}
      {codes.length > 0 && <div role="status"><p>Save these single-use recovery codes securely. They are shown once.</p>
        <pre className="mt-2">{codes.join("\n")}</pre><Button onClick={() => setCodes([])}>Hide codes</Button></div>}
    </Card>
    <Card className="space-y-4 p-5">
      <h2 className="font-semibold">Recovery channels</h2>
      <p>Email {contacts.email ? "verified" : "unverified"} · Mobile {contacts.mobile ? "verified" : "unverified"}</p>
      {contactChallenge ? <form className="space-y-3" onSubmit={verifyContact}>
        <label>Verification code<input className="block border p-2" value={contactCode} onChange={e => setContactCode(e.target.value)} autoComplete="one-time-code" required /></label>
        <Button disabled={busy}>Verify channel</Button>
      </form> : <form className="space-y-3" onSubmit={startContact}>
        <label>Channel<select className="block border p-2" value={channel} onChange={e => setChannel(e.target.value as "email" | "mobile")}>
          <option value="email">Email</option><option value="mobile">Mobile</option></select></label>
        <label>Current password<input className="block border p-2" type="password" value={contactPassword} onChange={e => setContactPassword(e.target.value)} autoComplete="current-password" required /></label>
        <Button disabled={busy}>Send verification code</Button>
      </form>}
    </Card>
    <a href={"/portal/" + (user.identity_type === "patient" ? "patient" : "")} className="underline">Return to workspace</a>
  </main>;
}
