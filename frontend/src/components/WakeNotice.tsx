import { useServerWaking } from "../lib/server";

export default function WakeNotice() {
  const waking = useServerWaking();
  return (
    <div className="wake-slot" role="status" aria-live="polite">
      {waking && (
        <p className="wake"><span className="spinner" aria-hidden="true" /> Waking up the free server, this can take up to a minute…</p>
      )}
    </div>
  );
}
