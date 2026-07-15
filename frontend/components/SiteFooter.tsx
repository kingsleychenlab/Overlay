export function SiteFooter() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto max-w-[1400px] px-5 py-12">
        <div className="grid gap-8 md:grid-cols-[1.5fr_1fr_1fr]">
          <div>
            <h3 className="font-display text-lg font-800 tracking-title text-ink">OVERLAY</h3>
            <p className="mt-3 max-w-md font-body text-sm leading-relaxed text-muted">
              A portfolio project on computer-vision change detection between engineering
              drawing revisions. Reliability and an explainable pipeline over flashy
              generation.
            </p>
          </div>
          <div>
            <h4 className="eyebrow mb-3">Stack</h4>
            <ul className="space-y-1.5 font-mono text-xs text-muted">
              <li>Python · FastAPI · OpenCV</li>
              <li>Ultralytics YOLOv8 · SciPy</li>
              <li>Next.js · TypeScript · Tailwind</li>
            </ul>
          </div>
          <div>
            <h4 className="eyebrow mb-3">Honest limits</h4>
            <p className="font-body text-xs leading-relaxed text-muted">
              Openings detection is strong; wall/room segmentation is a classical heuristic
              and the documented next step (a trained segmentation model). The diff accuracy
              is measured on clean graph pairs, independent of detector quality.
            </p>
          </div>
        </div>
      </div>
    </footer>
  );
}
