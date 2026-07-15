"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { Changelog } from "@/components/Changelog";
import { Hero } from "@/components/Hero";
import { HowItWorks } from "@/components/HowItWorks";
import { SiteFooter } from "@/components/SiteFooter";
import { SourcePanel } from "@/components/SourcePanel";
import { TopNav } from "@/components/TopNav";
import { Toolbar, type ViewMode } from "@/components/Toolbar";
import { Viewport } from "@/components/Viewport";
import { diffImages, fetchConfig, listSamples, loadSample } from "@/lib/api";
import { bboxForSide, changeKey } from "@/lib/changes";
import { cloudsForSide, cloudsOverlay } from "@/lib/clouds";
import { KIND_ORDER } from "@/lib/types";
import type { ApiConfig, ChangeKind, DiffResult, SampleMeta } from "@/lib/types";

interface Session {
  result: DiffResult;
  beforeUrl: string;
  afterUrl: string;
  sampleId?: string;
}

export default function Page() {
  const [config, setConfig] = useState<ApiConfig | null>(null);
  const [samples, setSamples] = useState<SampleMeta[]>([]);
  const [session, setSession] = useState<Session | null>(null);
  const [mode, setMode] = useState<ViewMode>("split");
  const [visible, setVisible] = useState<Set<ChangeKind>>(new Set(KIND_ORDER));
  const [hoverKey, setHoverKey] = useState<string | null>(null);
  const [pinnedKey, setPinnedKey] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      const [cfg, list] = await Promise.all([fetchConfig(), listSamples()]);
      setConfig(cfg);
      setSamples(list);
      if (list.length) void openSample(list[0].id);
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const reset = () => {
    setHoverKey(null);
    setPinnedKey(null);
  };

  const openSample = useCallback(async (id: string) => {
    setBusy(true);
    setError(null);
    reset();
    try {
      const result = await loadSample(id);
      setSession({ result, beforeUrl: result.before.image!, afterUrl: result.after.image!, sampleId: id });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load sample.");
    } finally {
      setBusy(false);
    }
  }, []);

  const runUpload = useCallback(async (before: File, after: File) => {
    setBusy(true);
    setError(null);
    reset();
    try {
      const result = await diffImages(before, after);
      setSession({ result, beforeUrl: URL.createObjectURL(before), afterUrl: URL.createObjectURL(after) });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Diff failed.");
    } finally {
      setBusy(false);
    }
  }, []);

  const toggleKind = (k: ChangeKind) =>
    setVisible((prev) => {
      const next = new Set(prev);
      next.has(k) ? next.delete(k) : next.add(k);
      return next;
    });

  const selectKey = (key: string) => setPinnedKey((prev) => (prev === key ? null : key));

  const result = session?.result ?? null;
  const changes = result?.changes ?? [];
  const focusedKey = hoverKey ?? pinnedKey;

  const beforeClouds = useMemo(() => cloudsForSide(changes, "before", visible), [changes, visible]);
  const afterClouds = useMemo(() => cloudsForSide(changes, "after", visible), [changes, visible]);
  const overlayClouds = useMemo(() => cloudsOverlay(changes, visible), [changes, visible]);

  // Resolve the pinned change so viewports can zoom to it.
  const pinnedChange = useMemo(() => {
    if (!pinnedKey) return null;
    for (let i = 0; i < changes.length; i++) {
      if (changeKey(changes[i], i) === pinnedKey) return changes[i];
    }
    return null;
  }, [pinnedKey, changes]);

  const beforeFocus = pinnedChange ? bboxForSide(pinnedChange, "before") : null;
  const afterFocus = pinnedChange ? bboxForSide(pinnedChange, "after") : null;
  const overlayFocus = pinnedChange
    ? bboxForSide(pinnedChange, pinnedChange.kind === "removed" ? "before" : "after")
    : null;

  return (
    <div className="min-h-screen">
      <TopNav />
      <Hero />

      <section id="tool" className="border-b border-line">
        <div className="mx-auto flex max-w-[1400px] flex-col lg:h-[88vh] lg:flex-row">
          <section className="flex min-h-0 flex-1 flex-col p-6 lg:p-8">
            <Toolbar mode={mode} onMode={setMode} counts={result?.counts ?? null} title={result?.title} />

            <div className="min-h-[58vh] flex-1 lg:min-h-0">
              {!result && <Skeleton text={busy ? "Detecting elements…" : "Loading…"} busy={busy} />}
              {error && !busy && <Skeleton text={error} tone="error" />}

              {result && mode === "split" && (
                <div className="grid h-full grid-cols-1 gap-5 lg:grid-cols-2">
                  <Viewport
                    label="REV A"
                    sublabel="before"
                    imageUrl={session!.beforeUrl}
                    imageSize={result.before.image_size}
                    clouds={beforeClouds}
                    focusedKey={focusedKey}
                    onFocus={setHoverKey}
                    onSelect={selectKey}
                    focusBox={beforeFocus}
                  />
                  <Viewport
                    label="REV B"
                    sublabel="after"
                    imageUrl={session!.afterUrl}
                    imageSize={result.after.image_size}
                    clouds={afterClouds}
                    focusedKey={focusedKey}
                    onFocus={setHoverKey}
                    onSelect={selectKey}
                    focusBox={afterFocus}
                  />
                </div>
              )}

              {result && mode === "overlay" && (
                <div className="mx-auto h-full max-w-3xl">
                  <Viewport
                    label="OVERLAY"
                    sublabel="Rev B · removed shown where it was"
                    imageUrl={session!.afterUrl}
                    imageSize={result.after.image_size}
                    clouds={overlayClouds}
                    focusedKey={focusedKey}
                    onFocus={setHoverKey}
                    onSelect={selectKey}
                    focusBox={overlayFocus}
                  />
                </div>
              )}
            </div>
          </section>

          <aside className="flex w-full shrink-0 flex-col border-t border-line/70 lg:w-[372px] lg:border-l lg:border-t-0">
            <SourcePanel
              samples={samples}
              activeId={session?.sampleId}
              onSample={openSample}
              onUpload={runUpload}
              busy={busy}
            />
            <div className="min-h-0 flex-1 px-6 py-5">
              {result ? (
                <Changelog
                  changes={changes}
                  counts={result.counts}
                  visible={visible}
                  onToggleKind={toggleKind}
                  focusedKey={focusedKey}
                  onFocus={setHoverKey}
                  pinnedKey={pinnedKey}
                  onSelect={selectKey}
                />
              ) : (
                <p className="font-mono text-xs text-faint">Load a pair to see the changelog.</p>
              )}
            </div>
          </aside>
        </div>
      </section>

      <HowItWorks />
      <SiteFooter />
    </div>
  );
}

function Skeleton({ text, tone = "muted", busy }: { text: string; tone?: "muted" | "error"; busy?: boolean }) {
  return (
    <div className="viewport-grid flex h-full items-center justify-center rounded-sm border border-line">
      <p className={`font-mono text-sm ${tone === "error" ? "text-removed" : "text-faint"} ${busy ? "animate-pulse" : ""}`}>
        {text}
      </p>
    </div>
  );
}
