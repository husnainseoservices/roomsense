import { Canvas, useFrame } from "@react-three/fiber";
import { OrbitControls, ContactShadows, Html } from "@react-three/drei";
import { Suspense, useMemo, useRef, useState } from "react";
import "./DigitalTwin.css";

function Lamp({ on }) {
  return (
    <group position={[0, 3.35, 0]}>
      <mesh>
        <cylinderGeometry args={[0.12, 0.12, 0.12, 24]} />
        <meshStandardMaterial color="#d7ded9" />
      </mesh>
      <mesh position={[0, -0.18, 0]}>
        <sphereGeometry args={[0.27, 24, 16]} />
        <meshStandardMaterial color={on ? "#fff4c2" : "#aab5af"} emissive={on ? "#ffd66b" : "#000000"} emissiveIntensity={on ? 1.5 : 0} />
      </mesh>
      {on && <pointLight position={[0, -0.25, 0]} intensity={1.1} distance={6} color="#ffe6a1" />}
    </group>
  );
}

function Spinner({ on, children }) {
  const ref = useRef();
  useFrame((_, delta) => { if (on && ref.current) ref.current.rotation.y += delta * 8; });
  return <group ref={ref}>{children}</group>;
}

function RoomModel({ lightOn, fanOn, acOn, motion }) {
  return (
    <group>
      {/* Floor and room shell */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.06, 0]} receiveShadow>
        <planeGeometry args={[8, 7]} />
        <meshStandardMaterial color="#d9e5df" roughness={0.9} />
      </mesh>
      <mesh position={[0, 1.55, -3.5]} receiveShadow>
        <boxGeometry args={[8, 3.1, 0.12]} />
        <meshStandardMaterial color="#f8fbf9" />
      </mesh>
      <mesh position={[-4, 1.55, 0]} rotation={[0, Math.PI / 2, 0]}>
        <boxGeometry args={[7, 3.1, 0.12]} />
        <meshStandardMaterial color="#eef4f0" />
      </mesh>
      <mesh position={[4, 1.55, 0]} rotation={[0, Math.PI / 2, 0]}>
        <boxGeometry args={[7, 3.1, 0.12]} />
        <meshStandardMaterial color="#eef4f0" />
      </mesh>
      <mesh position={[0, 3.12, 0]}>
        <boxGeometry args={[8, 0.12, 7]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      {/* Window */}
      <mesh position={[-1.8, 1.85, -3.42]}>
        <boxGeometry args={[2.0, 1.45, 0.035]} />
        <meshStandardMaterial color="#a9d8e8" roughness={0.25} metalness={0.1} />
      </mesh>
      <mesh position={[-1.8, 1.85, -3.38]}>
        <boxGeometry args={[0.055, 1.5, 0.05]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      <mesh position={[-1.8, 1.85, -3.38]}>
        <boxGeometry args={[2.05, 0.055, 0.05]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      {/* Door */}
      <mesh position={[3.0, 1.05, -3.41]}>
        <boxGeometry args={[1.15, 2.1, 0.08]} />
        <meshStandardMaterial color="#b98962" />
      </mesh>
      {/* Bed */}
      <mesh position={[-2.25, 0.35, 0.75]} castShadow>
        <boxGeometry args={[2.7, 0.48, 2.3]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      <mesh position={[-2.25, 0.62, 0.75]} castShadow>
        <boxGeometry args={[2.72, 0.16, 2.32]} />
        <meshStandardMaterial color="#9dbdb0" />
      </mesh>
      <mesh position={[-2.25, 0.78, -0.05]}>
        <boxGeometry args={[2.35, 0.22, 0.62]} />
        <meshStandardMaterial color="#f5f7f5" />
      </mesh>
      {/* Desk */}
      <mesh position={[2.2, 0.82, 1.55]} castShadow>
        <boxGeometry args={[2.0, 0.12, 1.05]} />
        <meshStandardMaterial color="#b98e68" />
      </mesh>
      {[1.35, 3.05].map(x => [-0.0, 2.0].map(z => (
        <mesh key={`${x}-${z}`} position={[x, 0.4, z]}>
          <boxGeometry args={[0.09, 0.8, 0.09]} />
          <meshStandardMaterial color="#98714f" />
        </mesh>
      )))}
      {/* Fan */}
      <group position={[1.9, 2.65, -0.6]}>
        <mesh>
          <cylinderGeometry args={[0.16, 0.16, 0.12, 20]} />
          <meshStandardMaterial color="#718078" />
        </mesh>
        <Spinner on={fanOn}>
        {[0, 1, 2].map(i => (
          <mesh key={i} rotation={[0, (i * Math.PI * 2) / 3, 0]} position={[0, 0, 0]}>
            <boxGeometry args={[0.12, 0.035, 0.95]} />
            <meshStandardMaterial color={fanOn ? "#16845c" : "#9aa9a1"} />
          </mesh>
        ))}
        </Spinner>
      </group>
      {/* AC unit */}
      <mesh position={[0.6, 2.55, -3.32]}>
        <boxGeometry args={[1.4, 0.42, 0.25]} />
        <meshStandardMaterial color="#ffffff" emissive={acOn ? "#3f9fe0" : "#000000"} emissiveIntensity={acOn ? 0.45 : 0} />
      </mesh>
      <Lamp on={lightOn} />
      {/* PIR marker */}
      <mesh position={[0, 2.45, 3.25]}>
        <sphereGeometry args={[0.12, 18, 18]} />
        <meshStandardMaterial color={motion ? "#20a16c" : "#91a19a"} emissive={motion ? "#20a16c" : "#000"} emissiveIntensity={motion ? 0.8 : 0} />
      </mesh>
      <ContactShadows position={[0, -0.045, 0]} opacity={0.28} scale={10} blur={2} far={4} />
    </group>
  );
}

function SensorPin({ position, title, value, unit, tone = "green" }) {
  const colors = { green: "#16845c", amber: "#c1842c", blue: "#478bd4", red: "#bd5656" };
  return (
    <group position={position}>
      <mesh>
        <sphereGeometry args={[0.075, 16, 16]} />
        <meshBasicMaterial color={colors[tone]} />
      </mesh>
      <Html distanceFactor={9} position={[0, 0.28, 0]} center>
        <div className="twin-pin" style={{ "--pin-color": colors[tone] }}>
          <b>{title}</b><span>{value ?? "—"}{value == null ? "" : unit}</span>
        </div>
      </Html>
    </group>
  );
}

export default function DigitalTwin({ reading, devices = [], onToggleDevice, apiState = "Connecting" }) {
  const [motionDemo, setMotionDemo] = useState(false);
  const light = devices.find(d => d.device_type === "light");
  const fan = devices.find(d => d.device_type === "fan");
  const ac = devices.find(d => d.device_type === "ac");
  const lightOn = Boolean(light?.is_on);
  const fanOn = Boolean(fan?.is_on);

  const sensorValues = useMemo(() => ({
    temperature: reading?.temperature_c,
    humidity: reading?.humidity_pct,
    co: reading?.co_ppm,
    air: reading?.co2_ppm
  }), [reading]);

  return (
    <section className="twin-page">
      <div className="twin-intro">
        <div>
          <span className="twin-eyebrow">ROOMSENSE / DIGITAL TWIN</span>
          <h2>Virtual room</h2>
          <p>Interactive 3D representation of your smart room.</p>
        </div>
        <span className={`twin-connection ${apiState === "Connected" ? "is-online" : ""}`}>
          <i /> {apiState}
        </span>
      </div>

      <div className="twin-layout">
        <div className="twin-canvas-card">
          <div className="twin-canvas-heading">
            <div><b>Room model</b><small>Drag to rotate · Scroll to zoom</small></div>
            <span>3D LIVE VIEW</span>
          </div>
          <div className="twin-canvas">
            <Canvas shadows camera={{ position: [8, 7, 9], fov: 38 }}>
              <color attach="background" args={["#f5f8f6"]} />
              <ambientLight intensity={0.85} />
              <directionalLight position={[5, 9, 6]} intensity={1.6} castShadow />
              <Suspense fallback={null}>
                <RoomModel lightOn={lightOn} fanOn={fanOn} acOn={Boolean(ac?.is_on)} motion={reading?.motion_detected ?? motionDemo} />
                <SensorPin position={[-3.1, 1.7, -2.8]} title="SCD41 temp" value={sensorValues.temperature} unit="°C" tone="blue" />
                <SensorPin position={[3.3, 1.8, -2.8]} title="MQ-7" value={sensorValues.co} unit=" ppm" tone="amber" />
                <SensorPin position={[3.35, 1.5, 2.7]} title="SCD41 CO₂" value={sensorValues.air} unit=" ppm" tone="green" />
              </Suspense>
              <OrbitControls makeDefault minDistance={7} maxDistance={17} maxPolarAngle={Math.PI / 2.05} />
            </Canvas>
          </div>
          <div className="twin-legend">
            <span><i className="legend-green" /> Connected sensor</span>
            <span><i className="legend-blue" /> Environment</span>
            <span><i className="legend-amber" /> Gas sensor</span>
          </div>
        </div>

        <aside className="twin-side">
          <div className="twin-side-card">
            <div className="twin-side-title"><b>Room conditions</b><span>LIVE DATA</span></div>
            <div className="twin-reading"><span>Temperature</span><b>{sensorValues.temperature ?? "—"}<small> °C</small></b></div>
            <div className="twin-reading"><span>Humidity</span><b>{sensorValues.humidity ?? "—"}<small> %</small></b></div>
            <div className="twin-reading"><span>CO sensor</span><b>{sensorValues.co ?? "—"}<small> ppm*</small></b></div>
            <div className="twin-reading"><span>CO₂</span><b>{sensorValues.air ?? "—"}<small> ppm*</small></b></div>
            <p className="twin-footnote">*Values depend on calibration and backend sensor mapping. The MQ-7 needs calibration before its ppm values mean anything.</p>
          </div>

          <div className="twin-side-card">
            <div className="twin-side-title"><b>Appliances</b><span>DEVICE API</span></div>
            {[light, fan, ac].filter(Boolean).map(device => (
              <div className="twin-device" key={device.id}>
                <div><b>{device.name}</b><small>{device.is_on ? "Currently ON" : "Currently OFF"}</small></div>
                <button disabled={!onToggleDevice} onClick={() => onToggleDevice(device)} className={`twin-switch ${device.is_on ? "active" : ""}`} aria-label={`Toggle ${device.name}`}><i /></button>
              </div>
            ))}
            {!light && !fan && !ac && <p className="twin-footnote">No fan or light devices are registered yet.</p>}
          </div>

          <div className="twin-side-card">
            <div className="twin-side-title"><b>Occupancy</b><span>PIR SENSOR</span></div>
            <div className="twin-occupancy">
              <span className={`occupancy-dot ${(reading?.motion_detected ?? motionDemo) ? "detected" : ""}`} />
              <div><b>{(reading?.motion_detected ?? motionDemo) ? "Motion detected" : "No motion detected"}</b><small>{reading?.motion_detected == null ? "Demo control — awaiting PIR integration" : "ESP32 sensor data"}</small></div>
            </div>
            {reading?.motion_detected == null && <button className="twin-demo-button" onClick={() => setMotionDemo(v => !v)}>Toggle demo motion</button>}
          </div>
        </aside>
      </div>
      <p className="twin-disclaimer">Digital Twin preview: room geometry and sensor locations are illustrative. Appliance buttons use your existing backend device API; physical relay operation requires ESP32 firmware integration.</p>
    </section>
  );
}
