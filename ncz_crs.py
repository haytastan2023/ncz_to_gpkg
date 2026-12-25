# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Dr. Hayati TASTAN, PAK-BİLİŞİM
# This program is free software, licensed under the GNU General Public License v2.0 or later. See the LICENSE file.
"""Coordinate reference system helpers for NCZ drawings.

This is a small port of the CRS helpers in the web app's
assets/js/nczImport.js (inferEpsg, normalizeCrsCode) and the Turkish
projected CRS detection from assets/js/ncz/crs.js (nczProjection).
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


def normalize_crs_code(value):
    """Return the EPSG digits from "EPSG:5256" / "5256", or ""."""
    match = re.match(
        r"^(?:EPSG:)?(\d{4,6})$", str(value or "").strip(), re.IGNORECASE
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
