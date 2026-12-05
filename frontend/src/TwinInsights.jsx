import { API, apiFetch } from "./api";
import { useEffect, useState } from "react";
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip } from "recharts";

const time = v => new Date(v).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });

export default function TwinInsights() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const r = await apiFetch(`${API}/api/twin?horizon_min=60`);
        if (!r.ok) throw new Error();
        const json = await r.json();
        if (active) { setData(json); setError(""); }
      } catch { if (active) setError("Could not load the twin forecast."); }
    }
    load();
    const timer = setInterval(load, 5000);
    return () => { active = false; clearInterval(timer); };
  }, []);

  if (!data) return <div className="info-note">{error || "Loading…"}</div>;
  const { forecast, faults, mpc, assumptions, online } = data;

  const chart = (key, title, color) => (
    <section className="card chart-panel panel">
      <div className="panel-heading"><h2>{title}</h2><span className="tag">NEXT 60 MIN</span></div>
      <div style={{ height: 220 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={forecast}>
            <CartesianGrid strokeDasharray="3 3" stroke="#edf1ee" />
            <XAxis dataKey="minute" unit="m" tick={{ fontSize: 10 }} />
            <YAxis domain={["auto", "auto"]} tick={{ fontSize: 10 }} />
            <Tooltip />
            <Line dataKey={key} name={title} stroke={color} strokeWidth={2.5} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  );

  return (
    <>
      {error && <div className="info-note">{error}</div>}
      {!online && <div className="info-note">Sensor node offline: no reading in the last 2 minutes.</div>}
      {faults.map(f => <div className="error-banner" style={{ margin: "0 0 12px" }} key={f.code}>{f.message}</div>)}
      {forecast.length > 0 && <div className="charts-grid">
        {chart("temperature_c", "Predicted temperature (°C)", "#15966a")}
        {chart("co2_ppm", "Predicted CO₂ (ppm)", "#8b72c7")}
      </div>}
      <section className="card panel">
        <h2>MPC air-conditioning plan (next 3 hours)</h2>
        {mpc ? <>
          <p>Now: <b>AC {mpc.on ? "on" : "off"}</b> is the best action. The plan uses about{" "}
            {mpc.plan.filter(Boolean).length * mpc.block_min} minutes of AC. {mpc.occupied ? "Room occupied." : "No recent motion."}</p>
          {mpc.outage && <p>Next outage: <b>{mpc.outage.title}</b>, {time(mpc.outage.start)} to {time(mpc.outage.end)}, target {mpc.outage.target_c} °C.</p>}
          <div className="plan-strip" aria-label="AC plan, one block per 5 minutes">
            {mpc.plan.map((on, i) => <i key={i} className={on ? "on" : ""} title={`+${i * mpc.block_min} min: ${on ? "on" : "off"}, ${mpc.temperatures[i + 1]} °C`} />)}
          </div>
          <p className="muted">Set the AC to Auto for the plan to be applied.</p>
        </> : <p className="muted">Waiting for sensor readings.</p>}
        <p className="muted">{assumptions.calibrated ? "Using your calibrated room model." : "Using assumed room values: calibrate before relying on this."}
          {" "}Outdoor {assumptions.outdoor_temp_c} °C, comfort limit {assumptions.comfort_max_c} °C.</p>
      </section>
    </>
  );
}
