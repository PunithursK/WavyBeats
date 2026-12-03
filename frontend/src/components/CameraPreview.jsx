import { useEffect, useState, useSyncExternalStore } from "react";
import { Camera } from "lucide-react";
import {
  getLatestFrameAt,
  getLatestFrameUrl,
  subscribeToFrames,
} from "../hooks/usePlayer.js";

export default function CameraPreview({ camera, connection }) {
  const frameUrl = useSyncExternalStore(subscribeToFrames, getLatestFrameUrl);
  const frameAt = useSyncExternalStore(subscribeToFrames, getLatestFrameAt);
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 500);
    return () => window.clearInterval(timer);
  }, []);

  const hasRecentFrame = Boolean(frameUrl && now - frameAt < 2000);
  const showPreview = Boolean(
    camera?.connected && camera?.preview_enabled && hasRecentFrame,
  );
  const message = connection !== "online"
    ? "Backend disconnected"
    : camera?.error
      || (camera?.state === "starting" ? "Connecting to camera…"
        : camera?.connected && camera?.preview_enabled ? "Waiting for camera frames…"
          : camera?.connected ? "Camera connected; preview is hidden in Settings."
            : "Camera is stopped");

  return (
    <div className={`camera-view ${frameUrl ? "has-frame" : ""}`}>
      {showPreview ? <img src={frameUrl} alt="Live mirrored webcam preview" /> : (
        <div className="camera-empty"><div className="camera-empty-icon"><Camera size={24} /></div><strong>{message}</strong><span>Start the camera to see live gesture feedback.</span></div>
      )}
      {showPreview && <span className="preview-label"><span /> LIVE PREVIEW</span>}
    </div>
  );
}
