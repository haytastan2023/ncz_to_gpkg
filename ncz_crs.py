# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Dr. Hayati TASTAN, PAK-BİLİŞİM
# This program is free software, licensed under the GNU General Public License v2.0 or later. See the LICENSE file.
"""Coordinate reference system helpers for NCZ drawings.

"""

import math
import re

TURKISH_PROJECTED_CODES = (
    set(range(5253, 5260))
    | set(range(5269, 5276))
    | set(range(2319, 2326))
    | set(range(2206, 2213))
)

MERIDIANS = [27, 30, 33, 36, 39, 42, 45]

DATUM_NAMES = {0: "WGS-84", 1: "ITRF", 4: "ED50", 254: "ED50-HGK"}
PROJECTION_NAMES = {0: "WGS 84", 1: "TUREF", 4: "ED50", 254: "ED50"}
ZONE_WIDTHS = {1: "Geographic", 2: "6 degree", 3: "3 degree"}
ELLIPSOIDS = (
    ("INTERNATIONAL", 6378388.0, 6356911.9461279465),
    ("GRS 1980", 6378137.0, 6356752.314140356),
    ("WGS 84", 6378137.0, 6356752.314245179),
)
ELLIPSOID_BY_DATUM = {
    0: "WGS 84",
    1: "GRS 1980",
    4: "INTERNATIONAL",
    254: "INTERNATIONAL",
}


def normalize_crs_code(value):
    """Return the EPSG digits from "EPSG:5256" / "5256", or ""."""
    match = re.fullmatch(
        r"(?:EPSG:)?(\d{4,6})", str(value or "").strip(), re.IGNORECASE
    )
    return match.group(1) if match else ""


def is_turkish_projected(epsg):
    """True for the Turkish TM / Gauss-Kruger CRSs used by NCZ drawings."""
    code = normalize_crs_code(epsg)
    if not code:
        return False
    return int(code) in TURKISH_PROJECTED_CODES


def _median(values):
    values = sorted(values)
    middle = len(values) // 2
    if len(values) % 2:
        return values[middle]
    return (values[middle - 1] + values[middle]) / 2


def _ellipsoid_name(semi_major, semi_minor, datum_code):
    # ITRF and WGS 84 have almost equal axes, so the datum code stored in the
    # file settles them. ED50 and unknown datums use the stored axes.
    if datum_code == 1:
        return "GRS 1980"
    if datum_code == 0:
        return "WGS 84"
    best_name = None
    best_difference = None
    for name, axis_a, axis_b in ELLIPSOIDS:
        difference = abs(semi_minor - axis_b)
        if abs(semi_major - axis_a) < 1.0 and difference < 0.01:
            if best_difference is None or difference < best_difference:
                best_name = name
                best_difference = difference
    if best_name:
        return best_name
    return ELLIPSOID_BY_DATUM.get(datum_code, "Unknown")


def ncz_info_lines(parsed, epsg):
    """Return the NCZ version and CRS info as display lines."""
    version = str(parsed.get("version_name") or "").strip()
    if version:
        parts = version.split(".")
        if len(parts) > 2:
            version = ".".join(parts[:2])
    else:
        version = "Unknown"
    datum_code = parsed.get("datum_code")
    projection_code = parsed.get("projection_code")
    datum = DATUM_NAMES.get(datum_code, "Unknown")
    ellipsoid = _ellipsoid_name(
        float(parsed.get("semi_major") or 0),
        float(parsed.get("semi_minor") or 0),
        datum_code,
    )
    projection = PROJECTION_NAMES.get(datum_code, "Unknown")
    zone_width = ZONE_WIDTHS.get(projection_code, "Unknown")
    central_meridian = int(parsed.get("central_meridian") or 0)
    central_text = str(central_meridian) if central_meridian > 0 else "Unknown"
    epsg_code = normalize_crs_code(epsg) or "Unknown"
    return [
        f"NCZ Version: {version}",
        f"Datum: {datum}",
        f"Elipsoid: {ellipsoid}",
        f"Projection: {projection}",
        f"Central Median: {central_text}",
        f"Zone width: {zone_width}",
        f"EPSG: {epsg_code}",
    ]


def infer_epsg(projection_text, entities):
    """Infer the EPSG code from the drawing projection text and coordinates."""
    xs = []
    ys = []
    for entity in entities:
        for point in entity.get("coordinates") or []:
            x = float(point.get("x", 0) or 0)
            y = float(point.get("y", 0) or 0)
            if not math.isfinite(x) or not math.isfinite(y) or (x == 0 and y == 0):
                continue
            xs.append(abs(x))
            ys.append(y)
            if len(xs) >= 4000:
                break
        if len(xs) >= 4000:
            break
    if not xs:
        return ""
    easting = _median(xs)
    northing = _median(ys)
    if easting <= 180 and abs(northing) <= 90:
        return "4326"

    text = str(projection_text or "").upper()
    if re.search(r"\bED[\s_-]?50\b|EUROPEAN|HAYFORD|INTERNATIONAL", text):
        datum = "ED50"
    elif re.search(r"TUREF|ITRF|GRS[\s_-]?80", text):
        datum = "TUREF"
    elif re.search(r"WGS", text):
        datum = "WGS84"
    else:
        datum = ""

    if re.search(r"\bUTM\b", text):
        zone_width = "6"
    else:
        width_match = re.search(r"(?<![\d.])([36])(?![\d.])", text)
        zone_width = width_match.group(1) if width_match else ""

    zone_match = re.search(r"(?:ZONE|DILIM|BOLGE)\D{0,4}(\d{1,2})", text) or re.search(
        r"\bTM\s?(\d{2})\b", text
    )
    central_meridian = int(zone_match.group(1)) if zone_match else 0
    if zone_width == "6":
        central_meridian = central_meridian * 6 - 183 if 35 <= central_meridian <= 38 else 0
    elif 9 <= central_meridian <= 15:
        central_meridian *= 3

    is_gauss_kruger = easting >= 1000000
    if is_gauss_kruger:
        zone_index = math.floor(easting / 1000000)
        if not 9 <= zone_index <= 15:
            return ""
        central_meridian = zone_index * 3
        if not datum:
            datum = "TUREF"

    if central_meridian not in MERIDIANS or not datum:
        return ""
    index = MERIDIANS.index(central_meridian)

    if zone_width == "6" and not is_gauss_kruger:
        utm_zone = (central_meridian + 183) // 6
        if not 35 <= utm_zone <= 38:
            return ""
        base = 23035 if datum == "ED50" else 32635
        return str(base + utm_zone - 35)

    if datum == "ED50":
        base = 2206 if is_gauss_kruger else 2319
    else:
        base = 5269 if is_gauss_kruger else 5253
    return str(base + index)
