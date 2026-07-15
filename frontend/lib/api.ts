import type { ApiConfig, DiffResult, SampleMeta } from "./types";

/** Backend config (element colors, detector info). Falls back to defaults offline. */
export async function fetchConfig(): Promise<ApiConfig | null> {
  try {
    const r = await fetch("/api/config", { cache: "no-store" });
    if (!r.ok) return null;
    return (await r.json()) as ApiConfig;
  } catch {
    return null;
  }
}

/** Diff two uploaded images via the backend. */
export async function diffImages(before: File, after: File): Promise<DiffResult> {
  const body = new FormData();
  body.append("before", before);
  body.append("after", after);
  const r = await fetch("/api/diff", { method: "POST", body });
  if (!r.ok) {
    const detail = await r.json().catch(() => ({}));
    throw new Error((detail as { detail?: string }).detail ?? `Diff failed (${r.status}).`);
  }
  return (await r.json()) as DiffResult;
}

/** Pre-baked demo pairs (static assets; work without the backend). */
export async function listSamples(): Promise<SampleMeta[]> {
  const r = await fetch("/samples/index.json", { cache: "no-store" });
  if (!r.ok) return [];
  return (await r.json()) as SampleMeta[];
}

export async function loadSample(id: string): Promise<DiffResult> {
  const r = await fetch(`/samples/${id}/diff.json`, { cache: "no-store" });
  if (!r.ok) throw new Error(`Could not load sample "${id}".`);
  const data = (await r.json()) as DiffResult;
  // Rewrite relative image names to absolute public paths.
  data.before.image = `/samples/${id}/${data.before.image}`;
  data.after.image = `/samples/${id}/${data.after.image}`;
  return data;
}
