"""Plain geometry helpers for rules. Standard library only, so it ports line by line to TypeScript."""
from __future__ import annotations
import math


def foot_point(box):
    """Bottom centre of [x1, y1, x2, y2]: where the object touches the ground."""
    x1, y1, x2, y2 = box
    return ((x1 + x2) / 2.0, y2)


def to_pixels(polygon, width, height):
    """Zone points are stored as fractions of the frame (0-1)."""
    return [(x * width, y * height) for x, y in polygon]


def inside(pt, polygon_px):
    """Ray casting point-in-polygon. Points on the edge count as inside."""
    x, y = pt
    n, hit = len(polygon_px), False
    for i in range(n):
        x1, y1 = polygon_px[i]
        x2, y2 = polygon_px[(i + 1) % n]
        if _on_segment(x, y, x1, y1, x2, y2):
            return True
        if (y1 > y) != (y2 > y):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xc:
                hit = not hit
    return hit


def _on_segment(x, y, x1, y1, x2, y2, eps=1e-6):
    cross = (x - x1) * (y2 - y1) - (y - y1) * (x2 - x1)
    if abs(cross) > eps * max(1.0, math.hypot(x2 - x1, y2 - y1)):
        return False
    return min(x1, x2) - eps <= x <= max(x1, x2) + eps and min(y1, y2) - eps <= y <= max(y1, y2) + eps


def point_box_gap(pt, box):
    """Pixel distance from a point to the nearest point of a box (0 when inside)."""
    x, y = pt
    x1, y1, x2, y2 = box
    return math.hypot(max(x1 - x, 0.0, x - x2), max(y1 - y, 0.0, y - y2))


def gap_xy(pt, box):
    """Sideways and up-down pixel gaps from a point to a box (0 inside the box's span)."""
    x, y = pt
    x1, y1, x2, y2 = box
    return max(x1 - x, 0.0, x - x2), max(y1 - y, 0.0, y - y2)


def bottom_band(box, frac=0.3):
    """Lower part of a vehicle box: a rough stand-in for its footprint on the ground."""
    x1, y1, x2, y2 = box
    return [x1, y2 - frac * (y2 - y1), x2, y2]


def height(box):
    return box[3] - box[1]


def centre(box):
    return ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)


def touches_edge(box, width, height, margin=0.015):
    """True when a box is cut by the left, right or bottom edge (its foot point is then not where the object
    stands). `margin` is a fraction of the frame: detectors often stop a few pixels short of the edge."""
    x1, y1, x2, y2 = box
    mx, my = margin * width, margin * height
    return x1 <= mx or x2 >= width - mx or y2 >= height - my


def median3(values):
    """Median of the last three values (or fewer): removes one-frame jumps of a box."""
    v = sorted(values[-3:])
    return v[len(v) // 2]


def check_corners(zones, use_case_id):
    """Rules that measure on the ground need zones of exactly 4 corners."""
    for z in zones:
        if len(z['polygon']) != 4:
            raise ValueError(f"{use_case_id}: zone '{z['name']}' needs exactly 4 corners "
                             f"(it has {len(z['polygon'])})")



# ---- lines (2-point zones: line crossing, stop lines) ----
def side(pt, a, b):
    """Which side of the line a->b a point is on: +1 side A, -1 side B, 0 on the line. Side A is to the left when
    walking from point 1 (a) to point 2 (b) in picture coordinates (y down); the zone editor labels the sides the
    same way."""
    c = (b[0] - a[0]) * (pt[1] - a[1]) - (b[1] - a[1]) * (pt[0] - a[0])
    return (c < 0) - (c > 0)


def crosses(p, q, a, b, margin=0.05):
    """True when the move p->q crosses the segment a->b (lengthened by `margin` of its length at each end, so a
    foot point that clips the very end of the line still counts)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    a2, b2 = (a[0] - margin * dx, a[1] - margin * dy), (b[0] + margin * dx, b[1] + margin * dy)
    d1, d2 = side(p, a2, b2), side(q, a2, b2)
    d3, d4 = side(a2, p, q), side(b2, p, q)
    return d1 != d2 and d1 != 0 and d2 != 0 and d3 != d4


def box_meets_polygon(box, polygon_px):
    """True when a box and a polygon overlap (a box corner inside the polygon, or a polygon point inside the box)."""
    x1, y1, x2, y2 = box
    if any(inside(p, polygon_px) for p in ((x1, y1), (x2, y1), (x2, y2), (x1, y2), ((x1 + x2) / 2, (y1 + y2) / 2))):
        return True
    return any(x1 <= px <= x2 and y1 <= py <= y2 for px, py in polygon_px)


def check_line(zones, use_case_id):
    """Line rules need zones of exactly 2 points."""
    for z in zones:
        if len(z['polygon']) != 2:
            raise ValueError(f"{use_case_id}: line '{z['name']}' needs exactly 2 points (it has {len(z['polygon'])})")
