import { useCallback, useEffect, useState } from "react";
import App from "./App";
import { API, apiFetch, getRoom, setRoom, setToken } from "./api";

export default function Root() {
  const [state, setState] = useState("checking"); // checking | login | ready
  const [rooms, setRooms] = useState([]);
  const [room, choose] = useState(getRoom());
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await apiFetch(`${API}/api/rooms`);
      if (r.status === 401) return setState("login");
      if (!r.ok) throw new Error();
      const list = await r.json();
      setRooms(list);
      const current = list.includes(getRoom()) ? getRoom() : list[0];
      setRoom(current);
      choose(current);
      setError("");
      setState("ready");
    } catch {
      setError("Cannot reach the backend.");
      setState("login");
    }
  }, []);

  useEffect(() => {
    load();
    const out = () => setState("login");
    window.addEventListener("roomsense-logout", out);
    return () => window.removeEventListener("roomsense-logout", out);
  }, [load]);

  async function login(event) {
    event.preventDefault();
    setError("");
    try {
      const r = await fetch(`${API}/api/login`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password })
      });
      const body = await r.json();
      if (!r.ok) return setError(typeof body.detail === "string" ? body.detail : "Login failed.");
      setToken(body.token);
      setPassword("");
      load();
    } catch { setError("Cannot reach the backend."); }
  }

  function change(value) { setRoom(value); choose(value); }

  async function addRoom() {
    const name = window.prompt("New room ID (letters, numbers, - or _)")?.trim();
    if (!name) return;
    if (!/^[A-Za-z0-9_-]{1,40}$/.test(name)) return window.alert("Invalid room ID");
    const r = await apiFetch(`${API}/api/rooms/${name}`, { method: "POST" });
    if (r.ok) { change(name); load(); }
  }

  if (state === "checking") return <p className="login-box">Loading…</p>;
  if (state === "login") return (
    <form className="login-box card" onSubmit={login}>
      <h2>RoomSense</h2>
      <input type="password" placeholder="Password" value={password} autoFocus onChange={e => setPassword(e.target.value)} />
      <button className="refresh" type="submit">Log in</button>
      {error && <div className="error-banner">{error}</div>}
    </form>
  );
  return (
    <>
      <div className="room-bar">
        <label>Room{" "}
          <select value={room} onChange={e => change(e.target.value)}>
            {rooms.map(r => <option key={r}>{r}</option>)}
          </select>
        </label>
        <button className="mode-btn" onClick={addRoom}>Add room</button>
        <button className="mode-btn" onClick={() => { setToken(""); setState("login"); }}>Log out</button>
      </div>
      <App key={room} />
    </>
  );
}
