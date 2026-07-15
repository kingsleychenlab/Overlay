"use client";

import { changeKey, describeChange } from "@/lib/changes";
import { CHANGE_COLORS, KIND_ORDER } from "@/lib/types";
import type { Change, ChangeKind } from "@/lib/types";

const GLYPH: Record<ChangeKind, string> = { added: "+", removed: "–", modified: "~" };

interface Props {
  changes: Change[];
  counts: Record<ChangeKind, number>;
  visible: Set<ChangeKind>;
  onToggleKind: (k: ChangeKind) => void;
  focusedKey: string | null;
  onFocus: (key: string | null) => void;
  pinnedKey: string | null;
  onSelect: (key: string) => void;
}

export function Changelog({
  changes,
  counts,
  visible,
  onToggleKind,
  focusedKey,
  onFocus,
  pinnedKey,
  onSelect,
}: Props) {
  const rows = changes
    .map((c, index) => ({ c, index, key: changeKey(c, index) }))
    .filter(({ c }) => visible.has(c.kind));

  return (
    <div className="flex min-h-0 flex-col">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="eyebrow">Changelog</h2>
        <span className="font-mono text-[11px] text-faint">{rows.length} shown</span>
      </div>

      {/* Filter chips double as the legend. */}
      <div className="mb-4 grid grid-cols-3 gap-2">
        {KIND_ORDER.map((k) => {
          const on = visible.has(k);
          return (
            <button
              key={k}
              onClick={() => onToggleKind(k)}
              aria-pressed={on}
              className={`flex flex-col gap-1 rounded border px-2.5 py-2 text-left transition ${
                on
                  ? "border-line/70 bg-panel2"
                  : "border-line/30 opacity-40 hover:opacity-70"
              }`}
            >
              <span className="flex items-center justify-between">
                <span
                  className="font-mono text-sm font-500 leading-none"
                  style={{ color: CHANGE_COLORS[k] }}
                >
                  {GLYPH[k]}
                </span>
                <span className="font-mono text-sm text-ink">{counts[k] ?? 0}</span>
              </span>
              <span className="font-mono text-[9px] uppercase tracking-wider text-faint">
                {k}
              </span>
            </button>
          );
        })}
      </div>

      <ol className="scroll-thin -mr-2 flex-1 space-y-0.5 overflow-y-auto pr-2">
        {rows.length === 0 && (
          <li className="px-1 py-6 text-center font-mono text-xs text-faint">
            No changes match the filter.
          </li>
        )}
        {rows.map(({ c, key }) => {
          const focused = focusedKey === key;
          const pinned = pinnedKey === key;
          return (
            <li key={key}>
              <button
                onMouseEnter={() => onFocus(key)}
                onMouseLeave={() => onFocus(null)}
                onFocus={() => onFocus(key)}
                onBlur={() => onFocus(null)}
                onClick={() => onSelect(key)}
                aria-pressed={pinned}
                className={`flex w-full items-center gap-3 rounded-r border-l-2 px-3 py-2.5 text-left transition ${
                  focused || pinned ? "bg-panel2" : "bg-transparent hover:bg-panel2/50"
                }`}
                style={{ borderColor: CHANGE_COLORS[c.kind] }}
              >
                <span
                  className="w-3 shrink-0 text-center font-mono text-sm font-500"
                  style={{ color: CHANGE_COLORS[c.kind] }}
                >
                  {GLYPH[c.kind]}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block font-body text-sm capitalize text-ink">
                    {c.element_type}
                  </span>
                  <span className="block truncate font-mono text-[11px] text-muted">
                    {describeChange(c)}
                  </span>
                </span>
                {pinned && (
                  <span className="shrink-0 font-mono text-[10px] uppercase tracking-wider text-brand">
                    zoom
                  </span>
                )}
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
