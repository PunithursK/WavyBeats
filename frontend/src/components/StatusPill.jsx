import { Wifi, WifiOff } from "lucide-react";

export default function StatusPill({ connection }) {
  const online = connection === "online";
  return (
    <div className={`connection-pill ${online ? "is-online" : ""}`} role="status">
      <span className="connection-dot" />
      {online ? <Wifi size={14} /> : <WifiOff size={14} />}
      <span>{online ? "Local server connected" : connection === "connecting" ? "Connecting to local server" : "Reconnecting to server"}</span>
    </div>
  );
}
