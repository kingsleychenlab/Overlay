"""Classical (OpenCV) detector for floor-plan walls and rooms.

No learned model -- pure image processing that reads pixels, so it works on
arbitrary uploaded plans:

  * Walls -> dark-structure mask -> probabilistic Hough segments, then collinear
             axis-aligned fragments are merged so one physical wall becomes one
             node (raw Hough badly over-segments real scans).
  * Rooms -> enclosed interior -> distance transform, whose local maxima seed a
             watershed. One seed per room core separates rooms even where a
             doorway joins them; local-maxima seeding (vs. a single global
             threshold) recovers small rooms a global threshold would drop.

Doors and windows are left to the learned YOLO detector (they are small oriented
symbols classical CV distinguishes poorly). ``meta["produces"]`` records what
this pass emits.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage

from overlay.graph import BBox, ElementGraph, Node


@dataclass
class ClassicalFloorplanDetector:
    """Tunable classical wall/room detector.

    Thresholds are fields so they can be swept during evaluation. Defaults suit
    CubiCasa ``F1_scaled.png`` scans.
    """

    name: str = "classical-cv-v1"

    # Wall mask / Hough.
    wall_open_kernel: int = 3
    hough_threshold: int = 50
    hough_min_line_length: int = 30
    hough_max_line_gap: int = 8
    wall_thickness: int = 4          # half-width used to give a wall a bbox
    # Wall segment consolidation.
    merge_angle_tol: float = 8.0     # deg from axis to count as H/V
    merge_offset_tol: float = 6.0    # px bucket for collinearity
    merge_gap: float = 14.0          # px gap bridged along a wall line
    wall_min_length: float = 18.0    # drop shorter merged fragments (text/noise)

    # Room segmentation.
    barrier_dilate: int = 1          # seal hairline wall gaps before flooding
    room_seed_blur: float = 3.0      # smooth distance transform before peak find
    room_min_separation: int = 25    # min px between room seeds (peak footprint)
    room_min_radius: float = 8.0     # min distance-to-wall for a seed
    min_room_area_frac: float = 0.003

    produces: tuple[str, ...] = ("wall", "room")

    # -- public API --------------------------------------------------------

    def detect(self, image: np.ndarray) -> ElementGraph:
        h, w = image.shape[:2]
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        wall_mask = self._wall_mask(gray)

        graph = ElementGraph(
            meta={
                "kind": "detection",
                "detector": self.name,
                "produces": list(self.produces),
                "image_size": [w, h],
            }
        )
        segments = self._wall_segments(wall_mask)
        self._add_wall_nodes(segments, graph)
        # Rooms flood the raw dark-pixel mask: it forms closed boundaries (the
        # rendered wall segments have doorway/fragment gaps that leak). Furniture
        # inside rooms adds some over-segmentation -- an accepted limitation of
        # heuristic room detection (a trained segmentation model is the upgrade).
        self._detect_rooms(wall_mask, image, graph)
        return graph

    # -- walls -------------------------------------------------------------

    def _wall_mask(self, gray: np.ndarray) -> np.ndarray:
        """Binary mask (255 = wall/dark structure)."""
        _, binary = cv2.threshold(
            gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
        )
        k = np.ones((self.wall_open_kernel, self.wall_open_kernel), np.uint8)
        return cv2.morphologyEx(binary, cv2.MORPH_OPEN, k)

    def _wall_segments(self, wall_mask: np.ndarray) -> list[tuple]:
        """Detected wall center-line segments (Hough, merged, length-filtered)."""
        lines = cv2.HoughLinesP(
            wall_mask,
            rho=1,
            theta=np.pi / 180,
            threshold=self.hough_threshold,
            minLineLength=self.hough_min_line_length,
            maxLineGap=self.hough_max_line_gap,
        )
        if lines is None:
            return []
        # HoughLinesP: (N,1,4) on OpenCV<5, (N,4) on OpenCV 5.
        raw = [tuple(map(float, s)) for s in np.asarray(lines).reshape(-1, 4)]
        return [
            s for s in self._merge_segments(raw)
            if math.hypot(s[2] - s[0], s[3] - s[1]) >= self.wall_min_length
        ]

    def _add_wall_nodes(self, segments: list[tuple], graph: ElementGraph) -> None:
        t = self.wall_thickness
        for idx, (x1, y1, x2, y2) in enumerate(segments):
            length = math.hypot(x2 - x1, y2 - y1)
            orientation = "H" if abs(x2 - x1) >= abs(y2 - y1) else "V"
            bbox = BBox(
                min(x1, x2) - (0 if orientation == "H" else t),
                min(y1, y2) - (t if orientation == "H" else 0),
                max(x1, x2) + (0 if orientation == "H" else t),
                max(y1, y2) + (t if orientation == "H" else 0),
            )
            graph.add_node(
                Node(
                    id=f"wall_{idx}",
                    type="wall",
                    bbox=bbox,
                    polygon=[[x1, y1], [x2, y2]],
                    attributes={
                        "length": round(length, 1),
                        "orientation": orientation,
                        "endpoints": [[x1, y1], [x2, y2]],
                    },
                )
            )

    def _merge_segments(self, segments: list[tuple]) -> list[tuple]:
        """Merge collinear axis-aligned fragments into single wall segments."""
        horiz, vert, other = [], [], []
        for x1, y1, x2, y2 in segments:
            ang = math.degrees(math.atan2(abs(y2 - y1), abs(x2 - x1)))
            if ang <= self.merge_angle_tol:
                horiz.append((x1, y1, x2, y2))
            elif ang >= 90 - self.merge_angle_tol:
                vert.append((x1, y1, x2, y2))
            else:
                other.append((x1, y1, x2, y2))  # diagonal: leave as-is
        return self._merge_axis(horiz, "h") + self._merge_axis(vert, "v") + other

    def _merge_axis(self, segs: list[tuple], axis: str) -> list[tuple]:
        if not segs:
            return []
        # Bucket by perpendicular offset (collinear candidates share a bucket).
        buckets: dict[int, list[tuple]] = {}
        for s in segs:
            x1, y1, x2, y2 = s
            off = (y1 + y2) / 2 if axis == "h" else (x1 + x2) / 2
            buckets.setdefault(round(off / self.merge_offset_tol), []).append(s)

        out: list[tuple] = []
        for group in buckets.values():
            # Project onto the line axis and union overlapping/adjacent ranges.
            def lo_hi(s):
                return (min(s[0], s[2]), max(s[0], s[2])) if axis == "h" \
                    else (min(s[1], s[3]), max(s[1], s[3]))

            def perp(s):
                return (s[1] + s[3]) / 2 if axis == "h" else (s[0] + s[2]) / 2

            group.sort(key=lambda s: lo_hi(s)[0])
            cur_lo, cur_hi = lo_hi(group[0])
            perps = [perp(group[0])]
            for s in group[1:]:
                a, b = lo_hi(s)
                if a <= cur_hi + self.merge_gap:
                    cur_hi = max(cur_hi, b)
                    perps.append(perp(s))
                else:
                    out.append(self._emit(axis, cur_lo, cur_hi, perps))
                    cur_lo, cur_hi, perps = a, b, [perp(s)]
            out.append(self._emit(axis, cur_lo, cur_hi, perps))
        return out

    @staticmethod
    def _emit(axis: str, lo: float, hi: float, perps: list[float]) -> tuple:
        p = sum(perps) / len(perps)
        return (lo, p, hi, p) if axis == "h" else (p, lo, p, hi)

    # -- rooms -------------------------------------------------------------

    def _detect_rooms(
        self, wall_mask: np.ndarray, image: np.ndarray, graph: ElementGraph
    ) -> None:
        h, w = image.shape[:2]
        img_area = float(h * w)

        walls = wall_mask
        if self.barrier_dilate > 0:
            walls = cv2.dilate(walls, np.ones((3, 3), np.uint8),
                               iterations=self.barrier_dilate)
        free = cv2.bitwise_not(walls)

        # Interior = free space not connected to the image border (exterior).
        n_labels, labels = cv2.connectedComponents(free)
        border = set(labels[0, :]) | set(labels[-1, :])
        border |= set(labels[:, 0]) | set(labels[:, -1])
        interior = np.zeros((h, w), np.uint8)
        for lab in range(1, n_labels):
            if lab not in border:
                interior[labels == lab] = 255
        if not interior.any():
            return

        # Seeds = local maxima of the interior distance transform (one per room).
        dist = cv2.distanceTransform(interior, cv2.DIST_L2, 5)
        distb = cv2.GaussianBlur(dist, (0, 0), self.room_seed_blur)
        local_max = ndimage.maximum_filter(distb, size=self.room_min_separation)
        peaks = (distb == local_max) & (distb > self.room_min_radius)
        seed_labels, n_seeds = ndimage.label(peaks)
        if n_seeds == 0:
            return

        # Watershed markers: 1 = background (walls+exterior), 2.. = room cores,
        # 0 = unknown interior to be flooded.
        markers = np.zeros((h, w), np.int32)
        markers[interior == 0] = 1
        for k in range(1, n_seeds + 1):
            markers[seed_labels == k] = k + 1
        cv2.watershed(image, markers)

        min_area = self.min_room_area_frac * img_area
        room_idx = 0
        for label in range(2, n_seeds + 2):
            mask = (markers == label).astype(np.uint8)
            area = float(mask.sum())
            if area < min_area:
                continue
            contours, _ = cv2.findContours(
                mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            if not contours:
                continue
            contour = max(contours, key=cv2.contourArea)
            eps = 0.01 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, eps, True).reshape(-1, 2)
            pts = [(float(x), float(y)) for x, y in approx]
            graph.add_node(
                Node(
                    id=f"room_{room_idx}",
                    type="room",
                    bbox=BBox.from_points(pts),
                    polygon=[[x, y] for x, y in pts],
                    attributes={"area": round(area, 1)},
                )
            )
            room_idx += 1
