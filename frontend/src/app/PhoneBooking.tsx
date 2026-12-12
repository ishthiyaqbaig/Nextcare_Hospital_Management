import { useEffect, useState, type FormEvent } from "react";
import { request } from "./App";

export function PhoneBooking() {
  const [message, setMessage] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const phone = String(
      new FormData(event.currentTarget).get("phone"),
    ).replace(/[ ()-]/g, "");
    setBusy(true);
    try {
      await request("/appointments/phone-requests/", {
        method: "POST",
        body: JSON.stringify({
          phone,
          doctor: new URLSearchParams(location.search).get("doctor"),
        }),
      });
      setDone(true);
      setMessage(
        "Request received. Reception will call to confirm your registration and appointment.",
      );
    } catch {
      setMessage("Check your phone number and try again later.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="section">
      <a href="/">← NextCare</a>
      <h1>Register by phone</h1>
      <p>Leave a callback number so reception can arrange your visit.</p>
      {!done && (
        <form onSubmit={submit}>
          <label>
            Mobile number
            <input
              type="tel"
              name="phone"
              autoComplete="tel"
              required
              maxLength={22}
            />
          </label>
          <button disabled={busy} className="primary wide">
            Request a callback
          </button>
        </form>
      )}
      <p role="status">{message}</p>
    </main>
  );
}

type Callback = { id: number; phone: string; doctor_name: string | null };
export function Callbacks() {
  const [items, setItems] = useState<Callback[]>([]),
    [revision, refresh] = useState(0),
    [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    request<Callback[]>("/appointments/reception-callbacks/")
      .then((data) => {
        if (active) setItems(data);
      })
      .catch(() => {
        if (active) setError("Could not load callbacks.");
      });
    return () => {
      active = false;
    };
  }, [revision]);
  async function finish(id: number) {
    try {
      await request("/appointments/reception-callbacks/", {
        method: "POST",
        body: JSON.stringify({ id }),
      });
      refresh((v) => v + 1);
    } catch {
      setError("Could not update the callback.");
    }
  }
  return (
    <section className="secure-card">
      <h2>Pending booking callbacks</h2>
      {error && <p role="alert">{error}</p>}
      {items.map((item) => (
        <article key={item.id}>
          <bdi>{item.phone}</bdi> {item.doctor_name}{" "}
          <button onClick={() => finish(item.id)}>Mark handled</button>
        </article>
      ))}
    </section>
  );
}
