import { Camera, Check, Hand, MonitorPlay, RefreshCw, Volume2, Wifi, WifiOff } from "lucide-react";

function SettingRow({ icon: Icon, title, description, children }) {
  return <div className="setting-row"><div className="setting-icon"><Icon size={18} /></div><div className="setting-copy"><strong>{title}</strong><span>{description}</span></div><div className="setting-control">{children}</div></div>;
}

export default function Settings({
  status,
  connection,
  cameras,
  camerasLoading,
  onAction,
  onRefreshCameras,
}) {
  const camera = status?.camera;
  const playback = status?.playback;
  const selectedCameraAvailable = cameras.some((device) => device.id === camera?.camera_id);
  return (
    <div className="page-content">
      <div className="page-heading compact-heading">
        <div><span className="eyebrow">MAKE IT YOURS</span><h1>Settings</h1><p>A few thoughtful controls for your listening space.</p></div>
      </div>

      <section className="panel settings-panel">
        <div className="settings-section-head"><span className="eyebrow">CAMERA & GESTURES</span><p>Choose how Gesture connects with your camera.</p></div>
        <SettingRow icon={Camera} title="Camera device" description={camera?.camera_id != null && !selectedCameraAvailable ? "The selected camera is not currently detected." : "Only cameras detected by the backend are listed."}>
          <div className="camera-device-control">
            <select aria-label="Camera device" value={selectedCameraAvailable ? camera.camera_id : ""} disabled={camerasLoading || cameras.length === 0} onChange={(event) => onAction("/api/camera/select", { camera_id: Number(event.target.value) })}>
              <option value="" disabled>{camerasLoading ? "Detecting cameras…" : cameras.length ? "Select a camera" : "No cameras detected"}</option>
              {cameras.map((device) => <option value={device.id} key={device.id}>{device.name}</option>)}
            </select>
            <button className="button button-quiet" onClick={onRefreshCameras} disabled={camerasLoading}><RefreshCw size={14} />{camerasLoading ? "Scanning…" : "Detect"}</button>
          </div>
          {!camerasLoading && !cameras.length && <span className="camera-detection-message">No camera detected. Connect one and check OS camera permissions.</span>}
        </SettingRow>
        <SettingRow icon={MonitorPlay} title="Camera preview" description="Show or hide the live camera feed in the app.">
          <button className={`toggle ${camera?.preview_enabled ? "on" : ""}`} role="switch" aria-checked={Boolean(camera?.preview_enabled)} aria-label="Camera preview" onClick={() => onAction("/api/settings", { preview_enabled: !camera?.preview_enabled })}><span /></button>
        </SettingRow>
        <SettingRow icon={Hand} title="Gesture detection" description="Keep the camera on while pausing gesture commands.">
          <button className={`toggle ${camera?.gestures_enabled ? "on" : ""}`} role="switch" aria-checked={Boolean(camera?.gestures_enabled)} aria-label="Gesture detection" onClick={() => onAction("/api/settings", { gestures_enabled: !camera?.gestures_enabled })}><span /></button>
        </SettingRow>
        <div className="settings-section-head settings-second"><span className="eyebrow">PLAYBACK</span><p>Adjust your local listening experience.</p></div>
        <SettingRow icon={Volume2} title="Default volume" description={`Current output level: ${Math.round((playback?.volume ?? 0.7) * 100)}%.`}>
          <input className="settings-volume" aria-label="Default volume" type="range" min="0" max="1" step="0.01" value={playback?.volume ?? 0.7} onChange={(event) => onAction("/api/volume", { volume: Number(event.target.value) })} />
        </SettingRow>
        <div className="settings-section-head settings-second"><span className="eyebrow">LOCAL SERVER</span><p>Everything runs on this computer.</p></div>
        <SettingRow icon={connection === "online" ? Wifi : WifiOff} title="Backend connection" description={connection === "online" ? "Connected to the local Python service." : "Trying to reconnect to the local Python service."}>
          <span className={`settings-connection ${connection === "online" ? "connected" : ""}`}><Check size={14} />{connection === "online" ? "Connected" : "Reconnecting"}</span>
        </SettingRow>
      </section>
      <div className="settings-footnote"><Check size={15} /> Your camera and music are processed locally. Nothing is sent to the cloud.</div>
    </div>
  );
}
