import { useEffect, useState } from "react";
import { tokenStore } from "./api";

const cache = new Map<string, string>();

/** <img> can't send a bearer token, so thumbnails are fetched as blobs. */
export function usePhoto(photoId: string | null | undefined): string | null {
  const [loaded, setLoaded] = useState<string | null>(null); // the photo id that just finished loading
  useEffect(() => {
    if (!photoId || cache.has(photoId)) return;
    let alive = true;
    fetch(`/api/photos/${photoId}`, { headers: { Authorization: `Bearer ${tokenStore.get() ?? ""}` } })
      .then((r) => (r.ok ? r.blob() : null))
      .then((b) => {
        if (!b) return;
        cache.set(photoId, URL.createObjectURL(b));
        if (alive) setLoaded(photoId);
      })
      .catch(() => undefined);
    return () => { alive = false; };
  }, [photoId]);
  return photoId && (loaded === photoId || cache.has(photoId)) ? cache.get(photoId) ?? null : null;
}
