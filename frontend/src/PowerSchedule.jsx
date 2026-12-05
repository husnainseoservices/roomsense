import { API, apiFetch } from "./api";
import { useCallback, useEffect, useMemo, useState } from "react";
import { CalendarClock, Plus, RefreshCw, Pencil, Trash2, Power, Clock3, Thermometer, AlertCircle, X } from "lucide-react";
import "./PowerSchedule.css";

const blank = () => ({ title: "Electricity outage", outage_start: "", outage_end: "", target_temperature_c: 25, precool_minutes: 30, recurrence: "once", weekdays: [], enabled: true });
const dayNames = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const localInput = value => {
  if (!value) return "";
  const d = new Date(value);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};
const toIso = value => new Date(value).toISOString();
const fmt = value => value ? new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "—";

function nextOccurrence(schedule, now = new Date()) {
  const base = new Date(schedule.outage_start);
  if (schedule.recurrence === "once") return base >= now ? base : null;
  const start = new Date(base);
  const from = new Date(Math.max(base.getTime(), now.getTime()));
  for (let offset = 0; offset < 9; offset++) {
    const candidate = new Date(from);
    candidate.setDate(from.getDate() + offset);
    if (schedule.recurrence === "daily" || (schedule.weekdays || []).includes((candidate.getDay() + 6) % 7)) {
      candidate.setHours(start.getHours(), start.getMinutes(), 0, 0);
      if (candidate >= now) return candidate;
    }
  }
  return null;
}

export default function PowerSchedule() {
  const [items, setItems] = useState([]);
  const [form, setForm] = useState(blank());
  const [editingId, setEditingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [clock, setClock] = useState(Date.now());

  const load = useCallback(async () => {
    try {
      const response = await apiFetch(`${API}/api/power-schedules`);
      if (!response.ok) throw new Error("Could not load power schedules.");
      const data = await response.json();
      setItems(Array.isArray(data) ? data : []);
      setError("");
    } catch (e) { setError(e.message || "Backend connection failed."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); const id = setInterval(load, 30000); const tick = setInterval(() => setClock(Date.now()), 1000); return () => { clearInterval(id); clearInterval(tick); }; }, [load]);
  const upcoming = useMemo(() => items.filter(x => x.enabled).map(x => ({ ...x, next: nextOccurrence(x, new Date(clock)) })).filter(x => x.next).sort((a,b) => a.next-b.next)[0], [items, clock]);

  function resetForm() { setForm(blank()); setEditingId(null); }
  function startEdit(item) {
    setEditingId(item.id);
    setForm({ title: item.title, outage_start: localInput(item.outage_start), outage_end: localInput(item.outage_end), target_temperature_c: item.target_temperature_c, precool_minutes: item.precool_minutes, recurrence: item.recurrence, weekdays: item.weekdays || [], enabled: item.enabled });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  async function submit(event) {
    event.preventDefault(); setSaving(true); setError("");
    if (new Date(form.outage_end) <= new Date(form.outage_start)) { setError("Outage end must be later than outage start."); setSaving(false); return; }
    if (form.recurrence === "weekly" && !form.weekdays.length) { setError("Choose at least one weekday for a weekly schedule."); setSaving(false); return; }
    const payload = { ...form, outage_start: toIso(form.outage_start), outage_end: toIso(form.outage_end), target_temperature_c: Number(form.target_temperature_c), precool_minutes: Number(form.precool_minutes) };
    try {
      const response = await apiFetch(`${API}/api/power-schedules${editingId ? `/${editingId}` : ""}`, { method: editingId ? "PUT" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!response.ok) { const body = await response.json().catch(() => ({})); throw new Error(body.detail?.[0]?.msg || body.detail || "Could not save schedule."); }
      resetForm(); await load();
    } catch (e) { setError(String(e.message || e)); }
    finally { setSaving(false); }
  }
  async function remove(id) {
    if (!window.confirm("Delete this power schedule?")) return;
    try { const response = await apiFetch(`${API}/api/power-schedules/${id}`, { method: "DELETE" }); if (!response.ok) throw new Error("Could not delete schedule."); await load(); }
    catch (e) { setError(e.message); }
  }
  function change(key, value) { setForm(old => ({ ...old, [key]: value })); }
  function toggleDay(day) { change("weekdays", form.weekdays.includes(day) ? form.weekdays.filter(x => x !== day) : [...form.weekdays, day].sort()); }

  return <section className="power-page">
    <div className="power-intro"><div><span className="power-eyebrow">ROOMSENSE / ENERGY PLANNING</span><h2>Power outage schedule</h2><p>Plan outages, set your preferred room temperature, and see when pre-cooling should begin.</p></div><button className="power-refresh" onClick={load}><RefreshCw size={15}/> Refresh</button></div>
    <div className="power-summary-grid">
      <article className="power-summary"><span><CalendarClock size={17}/> Next planned outage</span><strong>{upcoming ? fmt(upcoming.next) : "No upcoming outage"}</strong><small>{upcoming ? upcoming.title : "Add a schedule to start planning"}</small></article>
      <article className="power-summary"><span><Thermometer size={17}/> Target temperature</span><strong>{upcoming ? `${upcoming.target_temperature_c} °C` : "—"}</strong><small>Preferred room temperature before outage</small></article>
      <article className="power-summary"><span><Clock3 size={17}/> Pre-cooling reminder</span><strong>{upcoming ? `${upcoming.precool_minutes} minutes` : "—"}</strong><small>{upcoming ? `Suggested start: ${fmt(new Date(upcoming.next.getTime() - upcoming.precool_minutes * 60000))}` : "Set a pre-cooling duration"}</small></article>
    </div>
    <div className="power-content-grid">
      <form className="power-form" onSubmit={submit}>
        <div className="power-form-heading"><div><h3>{editingId ? "Edit schedule" : "Create a schedule"}</h3><p>Enter the electricity outage details.</p></div>{editingId && <button type="button" className="power-icon-btn" onClick={resetForm} aria-label="Cancel editing"><X size={17}/></button>}</div>
        {error && <div className="power-error"><AlertCircle size={16}/>{String(error)}</div>}
        <label>Schedule name<input required maxLength="120" value={form.title} onChange={e=>change("title",e.target.value)} placeholder="e.g. Evening load shedding"/></label>
        <div className="power-two-col"><label>Outage starts<input required type="datetime-local" value={form.outage_start} onChange={e=>change("outage_start",e.target.value)}/></label><label>Outage ends<input required type="datetime-local" value={form.outage_end} onChange={e=>change("outage_end",e.target.value)}/></label></div>
        <div className="power-two-col"><label>Target temperature (°C)<input type="number" min="16" max="35" step="0.5" value={form.target_temperature_c} onChange={e=>change("target_temperature_c",e.target.value)}/></label><label>Pre-cooling lead time<select value={form.precool_minutes} onChange={e=>change("precool_minutes",e.target.value)}>{[0,15,30,45,60,90,120,180,240].map(n=><option key={n} value={n}>{n} minutes</option>)}</select></label></div>
        <label>Repeat schedule<select value={form.recurrence} onChange={e=>change("recurrence",e.target.value)}><option value="once">One time</option><option value="daily">Every day</option><option value="weekly">Selected weekdays</option></select></label>
        {form.recurrence === "weekly" && <div className="power-days">{dayNames.map((day,i)=><button type="button" key={day} className={form.weekdays.includes(i)?"selected":""} onClick={()=>toggleDay(i)}>{day}</button>)}</div>}
        <label className="power-enabled"><input type="checkbox" checked={form.enabled} onChange={e=>change("enabled",e.target.checked)}/> Schedule enabled</label>
        <button className="power-submit" disabled={saving} type="submit">{saving ? "Saving…" : <>{editingId ? <Pencil size={16}/> : <Plus size={16}/>} {editingId ? "Update schedule" : "Save schedule"}</>}</button>
      </form>
      <div className="power-list-card"><div className="power-list-heading"><div><h3>Saved schedules</h3><p>{items.length} schedule{items.length===1?"":"s"} saved in your database</p></div><span>{loading ? "Loading…" : "LIVE"}</span></div>
        {items.length===0 && !loading ? <div className="power-empty"><CalendarClock size={30}/><b>No schedules yet</b><p>Create your first electricity schedule using the form.</p></div> : <div className="power-schedule-list">{items.map(item=>{const next=item.enabled?nextOccurrence(item,new Date(clock)):null;return <article className="power-schedule-item" key={item.id}><div className="power-schedule-top"><div><b>{item.title}</b><span className={item.enabled?"power-on":"power-off"}>{item.enabled?"Enabled":"Disabled"}</span></div><div className="power-actions"><button onClick={()=>startEdit(item)} title="Edit"><Pencil size={15}/></button><button onClick={()=>remove(item.id)} title="Delete"><Trash2 size={15}/></button></div></div><div className="power-schedule-meta"><span><Power size={14}/> {item.recurrence}</span><span><Thermometer size={14}/> {item.target_temperature_c} °C target</span><span><Clock3 size={14}/> {item.precool_minutes} min pre-cool</span></div><p>Next outage: <strong>{next?fmt(next):item.enabled?"No upcoming occurrence":"Schedule is disabled"}</strong></p><small>Configured outage: {fmt(item.outage_start)} – {fmt(item.outage_end)}</small></article>})}</div>}
      </div>
    </div>
    <div className="power-notice"><AlertCircle size={17}/><p><b>Important:</b> With the AC set to Auto, the MPC controller plans pre-cooling up to 3 hours ahead, using the target temperature. The lead time above is only a reminder. The AC does not run during an outage. Cooling before an outage and maintaining temperature during it require the AC to be controllable and an appropriate backup power source.</p></div>
  </section>;
}
