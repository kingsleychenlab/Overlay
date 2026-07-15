import { revisionCloudPath } from "@/lib/revisionCloud";

export function TopNav() {
  return (
    <nav className="sticky top-0 z-30 border-b border-line bg-bg/85 backdrop-blur">
      <div className="mx-auto flex max-w-[1400px] items-center justify-between px-5 py-3">
        <a href="#top" className="flex items-center gap-2.5">
          <svg viewBox="0 0 40 40" className="h-6 w-6 text-brand" aria-hidden>
            <path d={revisionCloudPath([9, 9, 31, 31], 4, 0)} fill="none" stroke="currentColor" strokeWidth={2.2} />
          </svg>
          <span className="font-display text-base font-800 tracking-title text-ink">OVERLAY</span>
        </a>
        <div className="flex items-center gap-5 font-mono text-[11px] uppercase tracking-wider">
          <a href="#how" className="hidden text-muted transition hover:text-ink sm:block">
            How it works
          </a>
          <a
            href="#tool"
            className="rounded-sm border border-line px-3 py-1.5 text-brand transition hover:bg-brand/10"
          >
            Try the demo
          </a>
        </div>
      </div>
    </nav>
  );
}
