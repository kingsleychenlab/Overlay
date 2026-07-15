import { bboxForSide, changeKey, sidesFor } from "./changes";
import type { BBox, Change, ChangeKind } from "./types";

export interface Cloud {
  key: string;
  change: Change;
  index: number;
  kind: ChangeKind;
  bbox: BBox;
  dashed: boolean; // dashed = "where it used to be" (removed, or modified old position)
}

/** Clouds for one side in split view. */
export function cloudsForSide(
  changes: Change[],
  side: "before" | "after",
  visible: Set<ChangeKind>,
): Cloud[] {
  const out: Cloud[] = [];
  changes.forEach((c, index) => {
    if (!visible.has(c.kind) || !sidesFor(c.kind).includes(side)) return;
    const bbox = bboxForSide(c, side);
    if (!bbox) return;
    const dashed = c.kind === "removed" || (c.kind === "modified" && side === "before");
    out.push({ key: changeKey(c, index), change: c, index, kind: c.kind, bbox, dashed });
  });
  return out;
}

/** Clouds for the single overlaid viewport (after image; removed shown where it was). */
export function cloudsOverlay(changes: Change[], visible: Set<ChangeKind>): Cloud[] {
  const out: Cloud[] = [];
  changes.forEach((c, index) => {
    if (!visible.has(c.kind)) return;
    const side = c.kind === "removed" ? "before" : "after";
    const bbox = bboxForSide(c, side);
    if (!bbox) return;
    out.push({
      key: changeKey(c, index),
      change: c,
      index,
      kind: c.kind,
      bbox,
      dashed: c.kind === "removed",
    });
  });
  return out;
}
