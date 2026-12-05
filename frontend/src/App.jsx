import { API, apiFetch } from "./api";

import { useEffect, useMemo, useState } from "react";
import DigitalTwin from "./DigitalTwin";
import CameraMonitor from "./CameraMonitor";
import PowerSchedule from "./PowerSchedule";
import TwinInsights from "./TwinInsights";
import VoiceAssistant from "./VoiceAssistant";
import AssistantWidget from "./AssistantWidget";
import {
  Activity,
  Bell,
  Fan,
  Lightbulb,
  Thermometer,
  Wind,
  RefreshCw,
  Leaf,
  LayoutDashboard,
  Wifi,
  WifiOff,
  ShieldAlert,
  Camera,
  CalendarClock,
  Bot
} from "lucide-react";

import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip
} from "recharts";


// Automatic action history
function AutomationPanel() {
  const [events, setEvents] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    async function load() {
      try { const r = await apiFetch(`${API}/api/automation/events?limit=100`); if (!r.ok) throw new Error("Could not load automation events"); const data = await r.json(); if (active) { setEvents(data); setError(""); } }
      catch (e) { if (active) setError(e.message); }
    }
    load(); const timer = setInterval(load, 5000); return () => { active = false; clearInterval(timer); };
  }, []);
  return <section className="card panel"><div className="panel-heading"><div><h2>Automatic actions</h2><p className="muted">Actions recorded by the backend automation rules</p></div><span className="tag">{events.length} EVENTS</span></div>{error && <div className="info-note">{error}</div>}{events.length === 0 ? <div className="empty-chart"><Bot size={25}/><p>No automatic actions yet. Set a device to Auto and send sensor readings (or run simulator.py).</p></div> : events.map(event => <div className="alert-row" key={event.id}><span className="alert-badge">AUTO</span><div><b>{event.device_name} {event.action === "turned_on" ? "turned ON" : "turned OFF"}</b><p className="muted">{event.reason}</p><small className="muted">{new Date(event.created_at).toLocaleString()}</small></div></div>)}</section>;
}

// Metric card
function Metric({ icon: Icon, label, value, unit, note }) {
  return (
    <section className="metric card">
      <div className="metric-top">
        <span>{label}</span>
        <span className="icon"><Icon size={18} /></span>
      </div>
      <div className="metric-value">
        {value ?? "—"}
        <small>{value == null ? "" : unit}</small>
      </div>
      <div className="muted">{note}</div>
    </section>
  );
}

// Historical graph
function ChartPanel({ title, data, dataKey, color, unit }) {
  return (
    <section className="card panel chart-panel">
      <div className="panel-heading">
        <div>
          <h2>{title}</h2>
          <p className="muted">Historical sensor readings</p>
        </div>
        <span className="tag">{unit}</span>
      </div>

      {data.length === 0 ? (
        <div className="empty-chart">
          <Activity size={24} />
          <p>No readings available for this date range.</p>
        </div>
      ) : (
        <div className="chart-wrap">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart
              data={data}
              margin={{ top: 10, right: 12, left: -15, bottom: 0 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#edf1ee" />

              <XAxis
                dataKey="time"
                tick={{ fontSize: 10, fill: "#84918a" }}
                tickLine={false}
                axisLine={false}
              />

              <YAxis
                tick={{ fontSize: 10, fill: "#84918a" }}
                tickLine={false}
                axisLine={false}
              />

              <Tooltip />

              <Line
                type="monotone"
                dataKey={dataKey}
                name={title}
                stroke={color}
                strokeWidth={2.5}
                dot={true}
                connectNulls
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}

export default function App() {
  const [page, setPage] = useState("Overview");
  const [reading, setReading] = useState(null);
  const [history, setHistory] = useState([]);
  const [devices, setDevices] = useState([]);
  const [apiState, setApiState] = useState("Connecting");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null);

  // Date filter states
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const [alerts, setAlerts] = useState([]);

  function historyQuery() {
    const q = new URLSearchParams({ limit: dateFrom || dateTo ? "500" : "100" });
    if (dateFrom) q.set("from_date", new Date(`${dateFrom}T00:00:00`).toISOString());
    if (dateTo) q.set("to_date", new Date(`${dateTo}T23:59:59.999`).toISOString());
    return q.toString();
  }

  // Load backend data
  async function loadData() {
    try {
      const [h, r, rs, d] = await Promise.all([
        apiFetch(`${API}/api/health`),
        apiFetch(`${API}/api/readings/latest`),
        apiFetch(`${API}/api/readings?${historyQuery()}`),
        apiFetch(`${API}/api/devices`)
      ]);
      const al = await apiFetch(`${API}/api/alerts?limit=50`);
      if (al.ok) setAlerts(await al.json());

      if (![h, r, rs, d].every(x => x.ok)) {
        throw new Error("API request failed");
      }

      const [latest, rows, devs] = await Promise.all([
        r.json(),
        rs.json(),
        d.json()
      ]);

      if (!Array.isArray(rows)) {
        throw new Error("Historical readings response is not an array");
      }

      setReading(latest);
      setHistory(rows.slice().reverse());
      setDevices(devs);
      setApiState("Connected");
      setError("");
    } catch (err) {
      console.error("RoomSense API error:", err);
      setApiState("Offline");
      setError("Cannot reach the backend or load data. Check the API connection.");
    }
  }

  // Automatic refresh
  useEffect(() => {
    loadData();

    const timer = setInterval(loadData, 5000);

    return () => clearInterval(timer);
  }, [dateFrom, dateTo]);

  // Filter historical readings by selected dates
  const filteredHistory = useMemo(() => {
    return history.filter((r) => {
      if (!r.recorded_at) return false;

      const date = new Date(r.recorded_at);

      if (Number.isNaN(date.getTime())) return false;

      const localDate = [
        date.getFullYear(),
        String(date.getMonth() + 1).padStart(2, "0"),
        String(date.getDate()).padStart(2, "0")
      ].join("-");

      if (dateFrom && localDate < dateFrom) return false;
      if (dateTo && localDate > dateTo) return false;

      return true;
    });
  }, [history, dateFrom, dateTo]);

  // Prepare graph data
  const chartData = useMemo(() => {
    return filteredHistory.map(x => ({
      ...x,
      time: new Date(x.recorded_at).toLocaleString([], {
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit"
      })
    }));
  }, [filteredHistory]);

  // Export filtered readings to CSV
  const exportCSV = () => {
    if (filteredHistory.length === 0) {
      alert("No historical data available for the selected dates.");
      return;
    }

    const headers = [
      "Recorded At",
      "Temperature (C)",
      "Humidity (%)",
      "CO2 (ppm)",
      "CO (ppm)"
    ];

    const escapeCSV = (value) => {
      const text = value == null ? "" : String(value);
      return `"${text.replace(/"/g, '""')}"`;
    };

    const rows = filteredHistory.map(r => [
      r.recorded_at,
      r.temperature_c,
      r.humidity_pct,
      r.co2_ppm,
      r.co_ppm
    ]);

    const csv = [headers, ...rows]
      .map(row => row.map(escapeCSV).join(","))
      .join("\r\n");

    const blob = new Blob(["\uFEFF" + csv], {
      type: "text/csv;charset=utf-8;"
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "roomsense-historical-data.csv";

    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  async function exportCalibration() {
    const r = await apiFetch(`${API}/api/readings/export?days=7`);
    if (!r.ok) return setError("Export failed.");
    const url = URL.createObjectURL(await r.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = "calibration-data.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // Prototype alert rules
  const flags = useMemo(() => {
    if (!reading) return [];

    const a = [];

    if (reading.temperature_c != null && reading.temperature_c >= 30) {
      a.push(["Notice", "High temperature", `${reading.temperature_c} °C`]);
    }

    if (
      reading.humidity_pct != null &&
      (reading.humidity_pct > 70 || reading.humidity_pct < 30)
    ) {
      a.push([
        "Notice",
        "Humidity outside prototype range",
        `${reading.humidity_pct}%`
      ]);
    }

    if (reading.co2_ppm != null && reading.co2_ppm >= 1000) {
      a.push(["Warning", "Elevated CO₂ reading", `${reading.co2_ppm} ppm`]);
    }

    if (reading.co_ppm != null && reading.co_ppm > 0) {
      a.push([
        "Review",
        "CO sensor non-zero reading",
        `${reading.co_ppm} ppm — verify with a certified CO alarm`
      ]);
    }

    return a;
  }, [reading]);

  // Device control
  async function patch(url, body, busyId) {
    setBusy(busyId);
    try {
      const response = await apiFetch(`${API}${url}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: body ? JSON.stringify(body) : undefined
      });
      if (!response.ok) throw new Error("Update failed");
      await loadData();
    } catch {
      setError("Could not save the change. Check the backend connection.");
    } finally {
      setBusy(null);
    }
  }
  const toggleDevice = device => patch(`/api/devices/${device.id}`, { is_on: !device.is_on }, device.id);
  const toggleMode = device => patch(`/api/devices/${device.id}`, { mode: device.mode === "auto" ? "manual" : "auto" }, device.id);

  // Navigation
  const nav = [
    ["Overview", LayoutDashboard],
    ["Camera Monitoring", Camera],
    ["Digital Twin", Activity],
    ["Forecast & Faults", Activity],
    ["Voice Assistant", Bot],
    ["Automation", Bot],
    ["Power Schedule", CalendarClock],
    ["Live monitoring", Activity],
    ["Devices", Lightbulb],
    ["Air quality", Wind],
    ["Alerts", Bell]
  ];

  // Devices component
  const renderDevices = () => (
    <div className="device-list">
      {devices.map(d => (
        <div className="device-row" key={d.id}>
          <div className="device-icon">
            {d.device_type === "light" ? <Lightbulb /> : <Fan />}
          </div>

          <div className="device-info">
            <b>{d.name}</b>
            <small>{d.mode} mode · {d.device_type}</small>
          </div>

          <button disabled={busy === d.id} className={`mode-btn ${d.mode}`} onClick={() => toggleMode(d)}>
            {d.mode === "auto" ? "AUTO" : "MANUAL"}
          </button>

          <span className={`device-state ${d.is_on ? "on" : ""}`}>
            {d.is_on ? "ON" : "OFF"}
          </span>

          <button
            disabled={busy === d.id}
            className={`switch ${d.is_on ? "enabled" : ""}`}
            onClick={() => toggleDevice(d)}
            aria-label={`Toggle ${d.name}`}
          >
            <span />
          </button>
        </div>
      ))}

      {devices.length === 0 && (
        <p className="muted">No registered devices.</p>
      )}
    </div>
  );

  // Graph components
  const renderCharts = ({ air = false } = {}) => (
    <div className="charts-grid">
      {air ? (
        <>
          <ChartPanel
            title="Carbon dioxide"
            data={chartData}
            dataKey="co2_ppm"
            color="#8b72c7"
            unit="ppm"
          />

          <ChartPanel
            title="Carbon monoxide"
            data={chartData}
            dataKey="co_ppm"
            color="#d28b45"
            unit="ppm"
          />
        </>
      ) : (
        <>
          <ChartPanel
            title="Temperature"
            data={chartData}
            dataKey="temperature_c"
            color="#15966a"
            unit="°C"
          />

          <ChartPanel
            title="Humidity"
            data={chartData}
            dataKey="humidity_pct"
            color="#478bd4"
            unit="%"
          />

          <ChartPanel
            title="Carbon dioxide"
            data={chartData}
            dataKey="co2_ppm"
            color="#8b72c7"
            unit="ppm"
          />

          <ChartPanel
            title="Carbon monoxide"
            data={chartData}
            dataKey="co_ppm"
            color="#d28b45"
            unit="ppm"
          />
        </>
      )}
    </div>
  );

  let content;

  // NEW MANAGEMENT PAGES
  if (page === "Camera Monitoring") {
    content = <CameraMonitor reading={reading} />;
  }
  else if (page === "Voice Assistant") {
    content = <VoiceAssistant onRefresh={loadData} />;
  }
  else if (page === "Digital Twin") {
    content = <DigitalTwin reading={reading} devices={devices} onToggleDevice={toggleDevice} apiState={apiState} />;
  }
  else if (page === "Forecast & Faults") {
    content = <TwinInsights />;
  }
  else if (page === "Automation") {
    content = <AutomationPanel />;
  }
  else if (page === "Power Schedule") {
    content = <PowerSchedule />;
  }
  // OVERVIEW
  else if (page === "Overview") {
    content = (
      <>
        <div className="section-heading">
          <div>
            <h2>Room conditions</h2>
            <p className="muted">Latest sensor readings from your database</p>
          </div>

          <span className={`status ${apiState === "Connected" ? "good" : "bad"}`}>
            {apiState}
          </span>
        </div>

        <div className="metrics-grid">
          <Metric icon={Thermometer} label="Temperature" value={reading?.temperature_c} unit="°C" note="Room temperature" />
          <Metric icon={Wind} label="Humidity" value={reading?.humidity_pct} unit="%" note="Relative humidity" />
          <Metric icon={Activity} label="Carbon dioxide" value={reading?.co2_ppm} unit="ppm" note="CO₂ concentration" />
          <Metric icon={Leaf} label="Carbon monoxide" value={reading?.co_ppm} unit="ppm" note="CO concentration" />
        </div>

        <div className="content-grid">
          <section className="card panel">
            <div className="panel-heading">
              <div>
                <h2>Appliance control</h2>
                <p className="muted">Database-connected demo controls</p>
              </div>
              <span className="tag">DEVICES</span>
            </div>
            {renderDevices()}
          </section>

          <section className="card panel">
            <div className="panel-heading">
              <div>
                <h2>System status</h2>
                <p className="muted">Backend and database</p>
              </div>
              <span className="status good">LOCAL</span>
            </div>

            <div className="status-line">
              <span>API connection</span><b>{apiState}</b>
            </div>

            <div className="status-line">
              <span>Database readings</span>
              <b>{reading ? "Available" : "Waiting for data"}</b>
            </div>

            <div className="status-line">
              <span>History records loaded</span>
              <b>{history.length}</b>
            </div>

            <div className="status-line">
              <span>Last update</span>
              <b>
                {reading?.recorded_at
                  ? new Date(reading.recorded_at).toLocaleString()
                  : "No readings"}
              </b>
            </div>

            <div className="info-note">
              Values refresh every five seconds. Data comes from the ESP32 node or simulator.py.
            </div>
          </section>
        </div>
      </>
    );
  }

  // LIVE MONITORING
  else if (page === "Live monitoring") {
    content = (
      <>
        <div className="section-heading">
          <div>
            <h2>Live monitoring</h2>
            <p className="muted">
              Latest 100 records, or up to 500 within the chosen dates
            </p>
          </div>

          <span className="status good">
            {filteredHistory.length} RECORDS
          </span>
        </div>

        <div className="metrics-grid compact">
          <Metric icon={Thermometer} label="Temperature" value={reading?.temperature_c} unit="°C" note="Latest" />
          <Metric icon={Wind} label="Humidity" value={reading?.humidity_pct} unit="%" note="Latest" />
          <Metric icon={Activity} label="CO₂" value={reading?.co2_ppm} unit="ppm" note="Latest" />
          <Metric icon={Leaf} label="CO" value={reading?.co_ppm} unit="ppm" note="Latest" />
        </div>

        {/* Date filters */}
        <section className="card panel date-filters">
          <div className="date-filter-field">
            <label htmlFor="dateFrom">From date</label>
            <input
              id="dateFrom"
              type="date"
              value={dateFrom}
              max={dateTo || undefined}
              onChange={e => setDateFrom(e.target.value)}
            />
          </div>

          <div className="date-filter-field">
            <label htmlFor="dateTo">To date</label>
            <input
              id="dateTo"
              type="date"
              value={dateTo}
              min={dateFrom || undefined}
              onChange={e => setDateTo(e.target.value)}
            />
          </div>

          <button
            className="refresh"
            onClick={() => {
              setDateFrom("");
              setDateTo("");
            }}
          >
            Clear filters
          </button>

          <span className="tag">
            {filteredHistory.length} MATCHING RECORDS
          </span>
        </section>

        {/* Historical graphs */}
        {renderCharts()}

        {/* Historical readings table */}
        <section className="card panel table-panel">
          <div className="panel-heading">
            <div>
              <h2>Recent readings</h2>
              <p className="muted">
                Readings matching the selected date range
              </p>
            </div>

            <div style={{
              display: "flex",
              gap: "10px",
              alignItems: "center",
              flexWrap: "wrap"
            }}>
              <span className="tag">{dateFrom || dateTo ? "UP TO 500" : "LATEST 100"}</span>

              <button className="refresh" onClick={exportCSV}>
                Export CSV
              </button>

              <button className="refresh" onClick={exportCalibration}>
                Export calibration data
              </button>
            </div>
          </div>

          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Recorded at</th>
                  <th>Temperature</th>
                  <th>Humidity</th>
                  <th>CO₂</th>
                  <th>CO</th>
                </tr>
              </thead>

              <tbody>
                {filteredHistory.slice().reverse().slice(0, 10).map(x => (
                  <tr key={x.id}>
                    <td>{new Date(x.recorded_at).toLocaleString()}</td>
                    <td>{x.temperature_c ?? "—"} °C</td>
                    <td>{x.humidity_pct ?? "—"}%</td>
                    <td>{x.co2_ppm ?? "—"} ppm</td>
                    <td>{x.co_ppm ?? "—"} ppm</td>
                  </tr>
                ))}

                {filteredHistory.length === 0 && (
                  <tr>
                    <td colSpan="5">
                      No readings found for the selected dates.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </>
    );
  }

  // DEVICES
  else if (page === "Devices") {
    content = (
      <>
        <div className="section-heading">
          <div>
            <h2>Device management</h2>
            <p className="muted">Control registered appliances</p>
          </div>
          <span className="status good">{devices.length} DEVICES</span>
        </div>

        <section className="card panel">
          <div className="panel-heading">
            <div>
              <h2>Connected devices</h2>
              <p className="muted">
                The ESP32 reads these states and drives its relays. A manual switch sets the device to Manual.
              </p>
            </div>
          </div>
          {renderDevices()}
        </section>
      </>
    );
  }

  // AIR QUALITY
  else if (page === "Air quality") {
    content = (
      <>
        <div className="section-heading">
          <div>
            <h2>Air quality</h2>
            <p className="muted">Gas and indoor environment readings</p>
          </div>
          <span className="tag">SENSOR DATA</span>
        </div>

        <div className="metrics-grid">
          <Metric icon={Activity} label="CO₂ concentration" value={reading?.co2_ppm} unit="ppm" note="Carbon dioxide" />
          <Metric icon={Leaf} label="CO concentration" value={reading?.co_ppm} unit="ppm" note="Carbon monoxide" />
          <Metric icon={Wind} label="Humidity" value={reading?.humidity_pct} unit="%" note="Relative humidity" />
          <Metric icon={Thermometer} label="Temperature" value={reading?.temperature_c} unit="°C" note="Room temperature" />
        </div>

        <div className="info-note safety-note">
          <ShieldAlert size={18} />
          Prototype readings are not life-safety alarms. Keep certified CO and smoke alarms installed.
        </div>

        {renderCharts({ air: true })}
      </>
    );
  }

  // ALERTS
  else {
    content = (
      <>
        <div className="section-heading">
          <div>
            <h2>Environmental review</h2>
            <p className="muted">
              Prototype flags based on latest stored reading
            </p>
          </div>
          <span className="tag">RULE-BASED</span>
        </div>

        <div className="info-note">
          These are example software rules, not certified health or safety thresholds. Configure limits using sensor specifications and authoritative guidance.
        </div>

        <section className="card panel alerts-panel" style={{ marginBottom: 15 }}>
          <div className="panel-heading">
            <div><h2>Alert history</h2><p className="muted">Saved by the backend when readings arrive</p></div>
            <span className="tag">{alerts.filter(x => !x.acknowledged).length} OPEN</span>
          </div>
          {alerts.length === 0 && <p className="muted">No alerts recorded.</p>}
          {alerts.map(x => (
            <div className="alert-row" key={x.id}>
              <span className={`alert-badge ${x.severity}`}>{x.severity}</span>
              <div>
                <b>{x.message}</b>
                <p className="muted">{new Date(x.created_at).toLocaleString()}</p>
              </div>
              {x.acknowledged ? <span className="tag">SEEN</span> :
                <button className="refresh" onClick={() => patch(`/api/alerts/${x.id}/acknowledge`)}>Acknowledge</button>}
            </div>
          ))}
        </section>

        <section className="card panel alerts-panel">
          <div className="panel-heading">
            <div>
              <h2>Current flags</h2>
              <p className="muted">Calculated from the latest reading</p>
            </div>
            <span className="tag">{flags.length} FLAGS</span>
          </div>

          {flags.length === 0 ? (
            <div className="empty-chart">
              <Bell size={24} />
              <p>
                {reading
                  ? "No prototype flags triggered."
                  : "Waiting for readings."}
              </p>
            </div>
          ) : (
            flags.map((a, i) => (
              <div className="alert-row" key={i}>
                <span className={`alert-badge ${a[0].toLowerCase()}`}>
                  {a[0]}
                </span>
                <div>
                  <b>{a[1]}</b>
                  <p className="muted">{a[2]}</p>
                </div>
              </div>
            ))
          )}
        </section>
      </>
    );
  }

  // Main dashboard
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">
            <Activity size={21} />
          </div>
          <div>
            <b>RoomSense</b>
            <small>SMART ENVIRONMENT</small>
          </div>
        </div>

        <div className="nav-label">WORKSPACE</div>

        <nav>
        {nav.map(([name, Icon]) => (
          <button
            key={name}
            className={`nav-item ${page === name ? "active" : ""}`}
            onClick={() => setPage(name)}
          >
            <Icon size={18} />
            {name}
          </button>
        ))}
        </nav>

        <div className="sidebar-bottom">
          {apiState === "Connected"
            ? <Wifi size={14} />
            : <WifiOff size={14} />}

          <span>Local system</span>
          <b>{apiState}</b>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <div className="eyebrow">
              SMART ROOM / {page.toUpperCase()}
            </div>

            <h1>
              {page === "Overview"
                ? "Environment dashboard"
                : page}
            </h1>

            <p className="muted">
              Monitor and manage your indoor environment.
            </p>
          </div>

          <button className="refresh" onClick={loadData}>
            <RefreshCw size={16} />
            Refresh
          </button>
        </header>

        {error && (
          <div className="error-banner">{error}</div>
        )}

        {content}

        <footer>
          RoomSense · Smart Room Management System
          <span>Prototype v0.5</span>
        </footer>
      </main>
      <AssistantWidget onRefresh={loadData} />
    </div>
  );
}
