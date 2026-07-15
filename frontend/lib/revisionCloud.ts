import type { BBox } from "./types";

/**
 * Build an SVG path for a "revision cloud" — the scalloped outline drafters
 * draw around a change on an engineering drawing. Arcs bulge outward as the
 * rectangle perimeter is traversed clockwise.
 *
 * Coordinates are in image space; the enclosing <svg> uses a matching viewBox.
 */
export function revisionCloudPath(bbox: BBox, radius = 6, pad = 7): string {
  let [x0, y0, x1, y1] = bbox;
  x0 -= pad;
  y0 -= pad;
  x1 += pad;
  y1 += pad;
  // Guarantee a minimum size so tiny elements still read as a cloud.
  if (x1 - x0 < radius * 3) {
    const cx = (x0 + x1) / 2;
    x0 = cx - radius * 1.5;
    x1 = cx + radius * 1.5;
  }
  if (y1 - y0 < radius * 3) {
    const cy = (y0 + y1) / 2;
    y0 = cy - radius * 1.5;
    y1 = cy + radius * 1.5;
  }

  const pts: Array<[number, number]> = [];
  const edge = (ax: number, ay: number, bx: number, by: number) => {
    const len = Math.hypot(bx - ax, by - ay);
    const n = Math.max(2, Math.round(len / (radius * 1.5)));
    for (let i = 0; i < n; i++) {
      const t = i / n;
      pts.push([ax + (bx - ax) * t, ay + (by - ay) * t]);
    }
  };
  edge(x0, y0, x1, y0); // top  →
  edge(x1, y0, x1, y1); // right ↓
  edge(x1, y1, x0, y1); // bottom ←
  edge(x0, y1, x0, y0); // left ↑

  let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)} `;
  for (let i = 1; i <= pts.length; i++) {
    const [px, py] = pts[i % pts.length];
    d += `A ${radius} ${radius} 0 0 1 ${px.toFixed(1)} ${py.toFixed(1)} `;
  }
  return d + "Z";
}
