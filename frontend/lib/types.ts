export type Vec = [number, number];
export type BBox = [number, number, number, number];
export type ChangeKind = "added" | "removed" | "modified";

export interface GNode {
  id: string;
  type: string;
  bbox: BBox;
  centroid: Vec;
  polygon: number[][] | null;
  attributes: Record<string, unknown>;
}

export interface Graph {
  nodes: GNode[];
  edges: unknown[];
  meta: Record<string, unknown>;
}

export interface Change {
  kind: ChangeKind;
  element_type: string;
  attributes: string[];
  a_id?: string | null;
  b_id?: string | null;
  before?: GNode | null;
  after?: GNode | null;
  detail: Record<string, unknown>;
}

export interface Side {
  graph: Graph;
  image_size: Vec;
  image?: string;
}

export interface DiffResult {
  id?: string;
  title?: string;
  before: Side;
  after: Side;
  changes: Change[];
  counts: Record<ChangeKind, number>;
}

export interface SampleMeta {
  id: string;
  title: string;
  counts: Record<ChangeKind, number>;
}

export interface ApiConfig {
  element_types: string[];
  colors: Record<string, string>;
  change_colors: Record<ChangeKind, string>;
  detector: string;
  openings_model: string | null;
}

export const KIND_ORDER: ChangeKind[] = ["added", "removed", "modified"];

export const CHANGE_COLORS: Record<ChangeKind, string> = {
  added: "#3FB950",
  removed: "#F85149",
  modified: "#E3B341",
};
