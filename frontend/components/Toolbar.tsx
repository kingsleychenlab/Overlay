"use client";

import type { ChangeKind } from "@/lib/types";
import { CHANGE_COLORS, KIND_ORDER } from "@/lib/types";

export type ViewMode = "split" | "overlay";

interface Props {
  mode: ViewMode;
  onMode: (m: ViewMode) => void;
  counts: Record<ChangeKind, number> | null;
  title?: string;
}

export function Toolbar({ mode, onMode, counts, title }: Props) {
  return (
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-center gap-4">
        <span className="eyebrow">Rev A → Rev B</span>
        {title && <span className="font-body text-sm text-muted">{title}</span>}
        {counts && (
          <span className="flex items-center gap-4 font-mono text-xs">
            {KIND_ORDER.map((k) => (
              <span key={k} className="flex items-center gap-1.5 text-muted">
                <span
                  className="h-1.5 w-1.5 rounded-full"
                  style={{ backgroundColor: CHANGE_COLORS[k] }}
                />
                {counts[k] ?? 0}
              </span>
            ))}
          </span>
        )}
      </div>

      <div className="inline-flex rounded border border-line/70 p-0.5" role="group" aria-label="View mode">
        {(["split", "overlay"] as ViewMode[]).map((m) => (
          <button
            key={m}
            onClick={() => onMode(m)}
            aria-pressed={mode === m}
            className={`rounded-[3px] px-3 py-1 font-mono text-[11px] uppercase tracking-wider transition ${
              mode === m ? "bg-brand/15 text-brand" : "text-muted hover:text-ink"
            }`}
          >
            {m}
          </button>
        ))}
      </div>
    </div>
  );
}
