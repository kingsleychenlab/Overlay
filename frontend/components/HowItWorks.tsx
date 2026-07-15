const STEPS = [
  { n: "01", t: "Detect", d: "YOLOv8 finds doors and windows; classical CV (Hough + watershed) segments walls and rooms from the raster." },
  { n: "02", t: "Structure", d: "Detections become a typed graph — nodes carry type, bbox and attributes; edges carry adjacency and connectivity." },
  { n: "03", t: "Match", d: "Per-type Hungarian assignment pairs elements across versions, gated by IoU or centroid distance — no cascading greedy errors." },
  { n: "04", t: "Diff", d: "Unmatched → added / removed; matched-but-moved → modified, recording which attribute changed (position, size, type)." },
  { n: "05", t: "Overlay", d: "Each change is drawn as a color-coded revision cloud on a separate SVG layer, with a filterable changelog." },
];

export function HowItWorks() {
  return (
    <section id="how" className="border-b border-line">
      <div className="mx-auto max-w-[1400px] px-5 py-16 md:py-20">
        <p className="eyebrow mb-3">The pipeline</p>
        <h2 className="mb-10 max-w-2xl font-display text-2xl font-700 tracking-tight text-ink md:text-3xl">
          Detect, structure, diff — a clean, explainable path from pixels to a changelog.
        </h2>

        <ol className="grid gap-px overflow-hidden rounded-sm border border-line bg-line md:grid-cols-5">
          {STEPS.map((s) => (
            <li key={s.n} className="flex flex-col bg-panel p-5">
              <span className="font-mono text-xs text-brand">{s.n}</span>
              <span className="mt-3 font-display text-lg font-700 text-ink">{s.t}</span>
              <span className="mt-2 font-body text-[13px] leading-relaxed text-muted">{s.d}</span>
            </li>
          ))}
        </ol>

        <p className="mt-6 max-w-3xl font-body text-sm leading-relaxed text-muted">
          The matching and diff core is <span className="text-ink">domain-agnostic</span>:
          swap the detector and a small adapter layer to point the same engine at circuit
          or piping diagrams. Floor-plan specifics — element types, colors, adjacency rules
          — live only in that adapter.
        </p>
      </div>
    </section>
  );
}
