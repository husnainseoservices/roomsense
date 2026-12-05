import { useEffect, useState } from "react";
import { Camera, CircleDot, RefreshCw, Wifi, WifiOff, Save, AlertCircle } from "lucide-react";
import "./CameraMonitor.css";
import { getRoom } from "./api";

export default function CameraMonitor({ reading }) {
  const [streamUrl, setStreamUrl] = useState(
    () => localStorage.getItem(`roomsense_camera_${getRoom()}`) || ""
  );
  const [draftUrl, setDraftUrl] = useState(streamUrl);
  const [saved, setSaved] = useState(Boolean(streamUrl));
  const [imageError, setImageError] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    setImageError(false);
  }, [streamUrl, reloadKey]);

  function saveCameraUrl(event) {
    event.preventDefault();
    const cleaned = draftUrl.trim();
    if (cleaned && !/^https?:\/\//i.test(cleaned)) {
      return;
    }
    setStreamUrl(cleaned);
    setSaved(Boolean(cleaned));
    setImageError(false);
    localStorage.setItem(`roomsense_camera_${getRoom()}`, cleaned);
  }

  const motion = reading?.motion_detected;
  const motionKnown = typeof motion === "boolean" || motion === 0 || motion === 1;
  const motionDetected = motion === true || motion === 1;

  return (
    <main className="camera-page">
      <header className="camera-page-header">
        <div>
          <span className="camera-eyebrow">ROOMSENSE / SECURITY</span>
          <h2>Camera monitoring</h2>
          <p>View the room camera stream and check the latest motion status.</p>
        </div>
        <span className={`camera-state ${streamUrl && !imageError ? "camera-state-ready" : ""}`}>
          <i /> {streamUrl ? (imageError ? "Stream unavailable" : "Stream configured") : "Not configured"}
        </span>
      </header>

      <section className="camera-layout">
        <div className="camera-view-card">
          <div className="camera-card-heading">
            <div>
              <b><Camera size={17} /> Live camera view</b>
              <small>ESP32-CAM network stream</small>
            </div>
            <button
              type="button"
              className="camera-refresh"
              disabled={!streamUrl}
              onClick={() => setReloadKey(value => value + 1)}
            >
              <RefreshCw size={15} /> Reload stream
            </button>
          </div>

          <div className="camera-screen">
            {streamUrl && !imageError ? (
              <img
                key={reloadKey}
                src={streamUrl}
                alt="Room camera live stream"
                onError={() => setImageError(true)}
              />
            ) : (
              <div className="camera-placeholder">
                {imageError ? <WifiOff size={42} /> : <Camera size={46} />}
                <h3>{imageError ? "Camera stream could not be loaded" : "Camera stream not configured"}</h3>
                <p>
                  {imageError
                    ? "Check that the camera and computer are on the same network and that the stream URL is correct."
                    : "Enter your ESP32-CAM MJPEG stream URL below when it is available."}
                </p>
              </div>
            )}
            {streamUrl && !imageError && (
              <span className="camera-live-label"><i /> STREAM</span>
            )}
          </div>
          <p className="camera-disclaimer">
            The live preview requires a camera stream URL that is reachable from this browser.
            This page does not create a camera feed or perform AI video analysis.
          </p>
        </div>

        <aside className="camera-sidebar">
          <section className="camera-info-card">
            <div className="camera-info-title">
              <b>Motion status</b>
              <span><CircleDot size={13} /> PIR / SENSOR DATA</span>
            </div>
            {motionKnown ? (
              <div className={`motion-result ${motionDetected ? "motion-active" : ""}`}>
                <span className="motion-indicator" />
                <div>
                  <strong>{motionDetected ? "Motion detected" : "No motion detected"}</strong>
                  <small>Latest status received from backend reading</small>
                </div>
              </div>
            ) : (
              <div className="motion-result motion-unknown">
                <span className="motion-indicator" />
                <div>
                  <strong>Motion status unavailable</strong>
                  <small>Backend has not supplied a motion_detected value yet.</small>
                </div>
              </div>
            )}
          </section>

          <section className="camera-info-card">
            <div className="camera-info-title">
              <b>Camera connection</b>
              <span><Wifi size={13} /> SETUP</span>
            </div>
            <form onSubmit={saveCameraUrl} className="camera-url-form">
              <label htmlFor="roomsense-camera-url">ESP32-CAM stream URL</label>
              <input
                id="roomsense-camera-url"
                type="url"
                placeholder="http://192.168.1.100:81/stream"
                value={draftUrl}
                onChange={event => setDraftUrl(event.target.value)}
              />
              <small>Enter the actual MJPEG stream address provided by your camera firmware.</small>
              <button type="submit"><Save size={15} /> Save camera URL</button>
              {saved && <p className="camera-saved">Camera URL saved in this browser.</p>}
            </form>
          </section>

          <section className="camera-note">
            <AlertCircle size={17} />
            <p>Privacy reminder: use the camera only in an area where occupants know monitoring is active. Avoid recording private spaces.</p>
          </section>
        </aside>
      </section>
    </main>
  );
}
