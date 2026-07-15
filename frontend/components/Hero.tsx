const METRICS = [
  { value: "0.995", label: "diff F1", note: "500 real plans" },
  { value: "0.81", label: "openings mAP₅₀", note: "YOLOv8n" },
  { value: "5,000", label: "annotated plans", note: "CubiCasa5k" },
];

export function Hero() {
  return (
    <header id="top" className="border-b border-line">
      <div className="mx-auto max-w-[1400px] px-5 py-16 md:py-24">
        <p className="eyebrow mb-5">Computer vision · Graph diffing</p>
        <h1 className="max-w-4xl font-display text-4xl font-800 leading-[1.05] tracking-tight text-ink md:text-6xl">
          See exactly what changed between two drawing revisions.
        </h1>
        <p className="mt-6 max-w-2xl font-body text-lg leading-relaxed text-muted">
          Overlay detects the walls, doors, windows and rooms in each version, turns
          them into a typed graph, and diffs the graphs to flag every element{" "}
          <span className="text-added">added</span>,{" "}
          <span className="text-removed">removed</span> or{" "}
          <span className="text-modified">modified</span> — marked on the drawing with
          revision clouds.
        </p>

        <div className="mt-8 flex flex-wrap items-stretch gap-px overflow-hidden rounded-sm border border-line bg-line md:inline-flex">
          {METRICS.map((m) => (
            <div key={m.label} className="min-w-[150px] flex-1 bg-panel px-5 py-4">
              <div className="font-mono text-3xl font-500 text-ink">{m.value}</div>
              <div className="mt-1 font-mono text-[11px] uppercase tracking-wider text-brand">
                {m.label}
              </div>
              <div className="font-mono text-[10px] text-faint">{m.note}</div>
            </div>
          ))}
        </div>

        <p className="mt-8 max-w-2xl border-l-2 border-brand/40 pl-4 font-body text-sm leading-relaxed text-muted">
          Same <span className="text-ink">detect → structure → diff</span> pipeline used
          for Management-of-Change (MOC) revision control of engineering drawings — P&amp;IDs,
          schematics — in industrial AI. Floor plans are the testbed because labeled data
          is public; the change-detection problem is structurally identical.
        </p>

        <a
          href="#tool"
          className="mt-9 inline-flex items-center gap-2 font-mono text-xs uppercase tracking-wider text-brand"
        >
          Load a sample below <span aria-hidden>↓</span>
        </a>
      </div>
    </header>
  );
}
