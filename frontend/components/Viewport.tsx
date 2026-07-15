"use client";

import type { BBox } from "@/lib/types";
import type { Cloud } from "@/lib/clouds";
import { CHANGE_COLORS } from "@/lib/types";
import { revisionCloudPath } from "@/lib/revisionCloud";

interface Props {
  label: string;
  sublabel?: string;
  imageUrl: string;
  imageSize: [number, number];
  clouds: Cloud[];
  focusedKey: string | null;
  onFocus: (key: string | null) => void;
  onSelect?: (key: string) => void;
  focusBox?: BBox | null; // when set, zoom the drawing toward this change
}

const ZOOM = 2.4;

export function Viewport({
  label,
  sublabel,
  imageUrl,
  imageSize,
  clouds,
  focusedKey,
  onFocus,
  onSelect,
  focusBox,
}: Props) {
  const [w, h] = imageSize;

  let transform = "none";
  let origin = "center";
  if (focusBox) {
    const cx = ((focusBox[0] + focusBox[2]) / 2 / w) * 100;
    const cy = ((focusBox[1] + focusBox[3]) / 2 / h) * 100;
    transform = `scale(${ZOOM})`;
    origin = `${cx.toFixed(1)}% ${cy.toFixed(1)}%`;
  }

  return (
    <figure className="flex min-h-0 flex-col">
      <figcaption className="mb-2 flex items-baseline justify-between">
        <span className="font-display text-sm font-700 tracking-title text-ink">{label}</span>
        <span className="font-mono text-[11px] text-faint">{sublabel ?? `${w}×${h}`}</span>
      </figcaption>
      <div className="viewport-grid relative flex-1 overflow-hidden rounded border border-line/70 p-5">
        <div
          className="relative mx-auto h-full transition-transform duration-500 ease-out will-change-transform"
          style={{ aspectRatio: `${w} / ${h}`, transform, transformOrigin: origin }}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={imageUrl}
            alt={label}
            className="absolute inset-0 h-full w-full object-contain"
            draggable={false}
          />
          <svg
            viewBox={`0 0 ${w} ${h}`}
            preserveAspectRatio="xMidYMid meet"
            className="absolute inset-0 h-full w-full"
          >
            {clouds.map((cl) => {
              const color = CHANGE_COLORS[cl.kind];
              const focused = focusedKey === cl.key;
              return (
                <path
                  key={cl.key}
                  d={revisionCloudPath(cl.bbox)}
                  className={`cloud ${focused ? "cloud--focus cloud--pulse" : ""}`}
                  stroke={color}
                  strokeWidth={focused ? 2.6 : 1.6}
                  strokeOpacity={focused ? 1 : 0.9}
                  strokeDasharray={cl.dashed ? "5 4" : undefined}
                  style={{ color, cursor: "pointer" }}
                  onMouseEnter={() => onFocus(cl.key)}
                  onMouseLeave={() => onFocus(null)}
                  onClick={() => onSelect?.(cl.key)}
                />
              );
            })}
          </svg>
        </div>
      </div>
    </figure>
  );
}
