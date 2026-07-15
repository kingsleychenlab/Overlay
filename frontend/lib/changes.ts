import type { BBox, Change, ChangeKind } from "./types";

/** The node a change points at on a given side of the comparison. */
export function nodeForSide(c: Change, side: "before" | "after") {
  if (side === "before") return c.before ?? null;
  return c.after ?? null;
}

/** Which sides a change is visible on (removed → before only, added → after only). */
export function sidesFor(kind: ChangeKind): Array<"before" | "after"> {
  if (kind === "added") return ["after"];
  if (kind === "removed") return ["before"];
  return ["before", "after"];
}

export function bboxForSide(c: Change, side: "before" | "after"): BBox | null {
  const n = nodeForSide(c, side);
  return n ? n.bbox : null;
}

/** Human summary, e.g. "moved 46 px", "resized +18%", "added". */
export function describeChange(c: Change): string {
  if (c.kind === "added") return "added";
  if (c.kind === "removed") return "removed";
  const parts: string[] = [];
  if (c.attributes.includes("position")) {
    const d = c.detail["displacement_px"];
    parts.push(typeof d === "number" ? `moved ${Math.round(d)} px` : "moved");
  }
  if (c.attributes.includes("size")) {
    const a = c.detail["area_change"];
    parts.push(typeof a === "number" ? `resized ${a > 0 ? "+" : ""}${Math.round(a * 100)}%` : "resized");
  }
  if (c.attributes.includes("type")) parts.push("retyped");
  return parts.join(" · ") || "modified";
}

/** A stable per-change id for React keys and focus tracking. */
export function changeKey(c: Change, i: number): string {
  return `${c.kind}:${c.element_type}:${c.a_id ?? ""}:${c.b_id ?? ""}:${i}`;
}
