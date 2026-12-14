import { useEffect, useState, type FormEvent } from "react";
import { apiRequest } from "@/lib/api/client";

/** Legacy callback view. New patient registration is available from the login modal. */
export function PhoneBooking() {
  const [message, setMessage] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const phone = String(new FormData(event.currentTarget).get("phone") ?? "").replace(/\D/g, "");
    if (!/^\d{10}$/.test(phone)) {
      setMessage("Enter a valid 10-digit mobile number.");
      return;
    }
    setBusy(true);
    try {
      await apiRequest("/appointments/phone-requests/", {
        method: "POST",
        body: JSON.stringify({ phone, doctor: new URLSearchParams(location.search).get("doctor") }),
      });
      setDone(true);
      setMessage("Request received. Reception will call to confirm your registration and appointment.");
    } catch {
      setMessage("Check your mobile number and try again later.");
    } finally {
      setBusy(false);
    }
  }

  return <main className="section"><a href="/login">← Back to login</a><h1>Register by phone</h1><p>Leave a callback number so reception can arrange your visit.</p>{!done && <form onSubmit={submit}><label>Mobile number<input type="tel" name="phone" inputMode="numeric" pattern="[0-9]{10}" autoComplete="tel" required maxLength={10} /></label><button disabled={busy} className="primary wide">Request a callback</button></form>}<p role="status">{message}</p></main>;
}

type Callback = { id: number; phone: string; doctor_name: string | null };
export function Callbacks() {
  const [items, setItems] = useState<Callback[]>([]);
  const [revision, refresh] = useState(0);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    apiRequest<Callback[]>("/appointments/reception-callbacks/")
      .then((result) => { if (active) setItems(result.data); })
      .catch(() => { if (active) setError("Could not load callbacks."); });
    return () => { active = false; };
  }, [revision]);
  async function finish(id: number) {
    try {
      await apiRequest("/appointments/reception-callbacks/", { method: "POST", body: JSON.stringify({ id }) });
      refresh((value) => value + 1);
    } catch {
      setError("Could not update the callback.");
    }
  }
  return <section className="secure-card"><h2>Pending booking callbacks</h2>{error && <p role="alert">{error}</p>}{items.map((item) => <article key={item.id}><bdi>{item.phone}</bdi> {item.doctor_name} <button onClick={() => void finish(item.id)}>Mark handled</button></article>)}</section>;
}
