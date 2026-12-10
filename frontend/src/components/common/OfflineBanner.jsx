import { WifiOff } from "lucide-react";
import useOnlineStatus from "../../hooks/useOnlineStatus";

/* Shown at the top of every screen while the device is offline. */
export default function OfflineBanner() {
  const isOnline = useOnlineStatus();

  if (isOnline) {
    return null;
  }

  return (
    <div className="offline-banner" role="status">
      <WifiOff size={20} aria-hidden="true" />
      You're offline. Your answers can't be saved until you're back online.
    </div>
  );
}
