// API address, login token and selected room for every request.
export const API = import.meta.env.VITE_API_URL || `http://${window.location.hostname}:8000`;

const read = (key, fallback) => { try { return localStorage.getItem(key) || fallback; } catch { return fallback; } };
const write = (key, value) => { try { localStorage.setItem(key, value); } catch { /* storage blocked */ } };

let token = read("roomsense_token", "");
let room = read("roomsense_room", "");
export const getToken = () => token;
export const getRoom = () => room;
export const setToken = value => { token = value; write("roomsense_token", value); };
export const setRoom = value => { room = value; write("roomsense_room", value); };

export async function apiFetch(url, options = {}) {
  const target = new URL(url);
  if (room) target.searchParams.set("room", room);
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(target, { ...options, headers });
  if (response.status === 401) {
    setToken("");
    window.dispatchEvent(new Event("roomsense-logout"));
  }
  return response;
}
