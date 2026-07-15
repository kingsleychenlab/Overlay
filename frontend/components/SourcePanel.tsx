"use client";

import { useRef, useState } from "react";
import type { SampleMeta } from "@/lib/types";

interface Props {
  samples: SampleMeta[];
  activeId?: string;
  onSample: (id: string) => void;
  onUpload: (before: File, after: File) => void;
  busy: boolean;
}

export function SourcePanel({ samples, activeId, onSample, onUpload, busy }: Props) {
  const [before, setBefore] = useState<File | null>(null);
  const [after, setAfter] = useState<File | null>(null);
  const beforeRef = useRef<HTMLInputElement>(null);
  const afterRef = useRef<HTMLInputElement>(null);

  const canCompare = !!before && !!after && !busy;

  return (
    <div className="border-b border-line/70 px-6 py-5">
      <h2 className="eyebrow mb-3">Load a pair</h2>

      <div className="mb-4 flex flex-wrap gap-2">
        {samples.map((s) => (
          <button
            key={s.id}
            onClick={() => onSample(s.id)}
            disabled={busy}
            aria-pressed={activeId === s.id}
            className={`rounded-sm border px-2.5 py-1.5 text-left font-body text-xs transition disabled:opacity-50 ${
              activeId === s.id
                ? "border-brand/50 bg-brand/10 text-ink"
                : "border-line bg-panel2 text-muted hover:text-ink"
            }`}
          >
            {s.title}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-2">
        <FileSlot label="Rev A" file={before} inputRef={beforeRef} onPick={setBefore} />
        <FileSlot label="Rev B" file={after} inputRef={afterRef} onPick={setAfter} />
      </div>

      <button
        onClick={() => canCompare && onUpload(before!, after!)}
        disabled={!canCompare}
        className="mt-2.5 w-full rounded-sm bg-brand/15 py-2 font-mono text-[11px] uppercase tracking-wider text-brand transition enabled:hover:bg-brand/25 disabled:opacity-40"
      >
        {busy ? "Detecting…" : "Compare drawings"}
      </button>
    </div>
  );
}

function FileSlot({
  label,
  file,
  inputRef,
  onPick,
}: {
  label: string;
  file: File | null;
  inputRef: React.RefObject<HTMLInputElement>;
  onPick: (f: File | null) => void;
}) {
  return (
    <label className="cursor-pointer rounded-sm border border-dashed border-line bg-panel2/50 px-2.5 py-2 transition hover:border-muted">
      <span className="block font-mono text-[10px] uppercase tracking-wider text-faint">{label}</span>
      <span className="mt-0.5 block truncate font-body text-xs text-ink">
        {file ? file.name : "choose image…"}
      </span>
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => onPick(e.target.files?.[0] ?? null)}
      />
    </label>
  );
}
