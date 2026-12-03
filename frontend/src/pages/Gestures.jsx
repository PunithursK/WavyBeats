import { ArrowDownRight, ArrowUpRight, Hand, Pause, Play, SkipBack, SkipForward, Sparkles } from "lucide-react";

const mappings = [
  { gesture: "👍", name: "Thumbs up", detail: "Raise your thumb while keeping the other fingers down.", action: "Play / pause", icon: Play, key: "thumbs_up" },
  { gesture: "☝️", name: "Index finger only", detail: "Raise your index finger and keep your middle finger down.", action: "Next track", icon: SkipForward, key: "next" },
  { gesture: "✌️", name: "Index + middle fingers", detail: "Raise your index and middle fingers together.", action: "Previous track", icon: SkipBack, key: "previous" },
];

export default function Gestures({ camera }) {
  return (
    <div className="page-content">
      <div className="page-heading compact-heading">
        <div><span className="eyebrow">HANDS-FREE, YOUR WAY</span><h1>Gesture controls</h1><p>Simple moves. Instant response. No learning curve.</p></div>
        <div className="heading-art"><Hand size={34} strokeWidth={1.4} /></div>
      </div>

      <div className="gesture-status-banner panel">
        <div className="gesture-status-symbol"><Sparkles size={20} /></div>
        <div><span className="eyebrow">LIVE DETECTION</span><strong>{camera?.gesture ? camera.gesture.replace("_", " ") : camera?.connected ? "Ready for your next move" : "Camera is not connected"}</strong><span>{camera?.hand_detected ? "Hand in frame" : "Show your hand to the camera to get started"}</span></div>
        <span className={`camera-state ${camera?.connected ? "connected" : ""}`}><span />{camera?.connected ? "Active" : "Inactive"}</span>
      </div>

      <div className="mapping-heading"><span className="eyebrow">THE THREE MOVES</span><h2>Music, at your fingertips.</h2></div>
      <div className="mapping-list">
        {mappings.map(({ gesture, name, detail, action, icon: Icon, key }, index) => {
          const active = camera?.stable_gesture === key;
          return (
            <article className={`panel mapping-card ${active ? "mapping-active" : ""}`} key={key}>
              <div className="mapping-number">0{index + 1}</div>
              <div className="mapping-gesture">{gesture}</div>
              <div className="mapping-description"><h3>{name}</h3><p>{detail}</p><span className="mapping-detection">{active ? "DETECTED NOW" : "HOLD STEADY TO ACTIVATE"}</span></div>
              <div className="mapping-arrow"><ArrowUpRight size={16} /></div>
              <div className="mapping-action"><Icon size={18} /><div><span>THE ACTION</span><strong>{action}</strong></div></div>
            </article>
          );
        })}
      </div>
      <div className="gesture-note"><ArrowDownRight size={17} /><span>Hold each gesture steady for a moment. A short cooldown helps prevent accidental repeats.</span></div>
    </div>
  );
}
