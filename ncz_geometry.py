# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Dr. Hayati TASTAN, PAK-BİLİŞİM
# This program is free software, licensed under the GNU General Public License v2.0 or later. See the LICENSE file.
"""Convert parsed NCZ entities to simple geometry coordinates.

Coordinates stay in the drawing's own CRS; the QGIS layer carries that CRS and lets
QGIS/PROJ reproject the geometry for display.
"""

import math


def _angle_to_radians(angle):
    if abs(angle) <= 2 * math.pi + 1e-6:
        return angle
    return angle * math.pi / 180


def _sample_arc(centre, radius, start_angle, end_angle, steps):
    if not radius > 0:
        return None
    start = _angle_to_radians(start_angle)
    end = _angle_to_radians(end_angle)
    if abs(end - start) <= 1e-9:
        end = start + 2 * math.pi
    while end < start:
        end += 2 * math.pi
    span = end - start
    cx, cy = centre
    return [
        (
            cx + math.cos(start + span * step / steps) * radius,
            cy + math.sin(start + span * step / steps) * radius,
        )
        for step in range(steps + 1)
    ]


def _close_ring(points):
    ring = list(points)
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    return ring


def entity_geometry(entity, keep_z=False):
    """Return (geometry_type, coordinates) or None.

    geometry_type is "Point", "LineString" or "Polygon".
    - Point: (x, y) or (x, y, z) with keep_z=True
    - LineString: [(x, y), ...] or [(x, y, z), ...] with keep_z=True
    - Polygon: [[(x, y), ...]] or [[(x, y, z), ...]] with keep_z=True (one closed ring)

    With keep_z=True point, line and polygon geometries keep the NCZ vertex
    heights. Arc and circle geometry stays 2D.
    """
    kind = entity.get("geometry_kind")
    raw = []
    for coordinate in entity.get("coordinates") or []:
        x = float(coordinate.get("x"))
        y = float(coordinate.get("y"))
        if not math.isfinite(x) or not math.isfinite(y):
            return None
        z = coordinate.get("z")
        z = float(z) if z is not None else 0.0
        if not math.isfinite(z):
            z = 0.0
        raw.append((x, y, z))
    if not raw:
        return None

    if kind in ("Point", "Text", "Symbol", "Block"):
        return "Point", raw[0][:3] if keep_z else raw[0][:2]
    if kind == "Arc":
        line = _sample_arc(
            raw[0][:2],
            float(entity.get("radius") or 0),
            float(entity.get("start_angle") or 0),
            float(entity.get("end_angle") or 0),
            24,
        )
        return ("LineString", line) if line else None
    if kind == "Circle":
        ring = _sample_arc(
            raw[0][:2], float(entity.get("radius") or 0), 0.0, 2 * math.pi, 72
        )
        return ("Polygon", [_close_ring(ring)]) if ring else None
    if kind in ("Line", "Polyline"):
        if len(raw) < 2:
            return None
        if keep_z:
            return "LineString", list(raw)
        return "LineString", [(x, y) for x, y, _ in raw]
    if kind in ("Polygon", "Triangle", "MapSheet", "SmartObject"):
        if len(raw) < 3:
            return None
        if keep_z:
            return "Polygon", [_close_ring(raw)]
        return "Polygon", [_close_ring([(x, y) for x, y, _ in raw])]
    return None
