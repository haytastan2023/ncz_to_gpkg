# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Dr. Hayati TASTAN, PAK-BİLİŞİM
# This program is free software, licensed under the GNU General Public License v2.0 or later. See the LICENSE file.
"""Pure-Python reader for Netcad NCZ drawing files.

"""

import math
import re
import struct

GEOMETRY_BLOCK_KINDS = {21, 22}
CONTAINER_BLOCK_KINDS = {0, 5, 14, 48, 108, 111, 132, 150, 180}
DECODERS = {1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 15}
COORDINATE_LIMIT = 100000000
RAD_TO_DEG = 180 / math.pi
OEM_TURKISH = {221: "I", 222: "S", 208: "G", 240: "g", 253: "i", 254: "s"}


def _js_round(value):
    return math.floor(value + 0.5)


def _normalize_angle(value):
    return ((value % 360) + 360) % 360


def parse_ncz(buffer):
    data = bytes(buffer)
    length = len(data)
    metadata = {
        "layer_names": [],
        "layer_colors": [],
        "layer_widths": [],
        "version_name": "",
        "projection_text": "",
        "projection_code": None,
        "datum_code": None,
        "central_meridian": 0,
        "semi_major": 0.0,
        "semi_minor": 0.0,
        "epsg": "",
    }
    records = []
    unsupported = {}

    def u8(offset):
        return data[offset] if 0 <= offset < length else 0

    def u16(offset):
        if 0 <= offset and offset + 2 <= length:
            return struct.unpack_from("<H", data, offset)[0]
        return 0

    def u32(offset):
        if 0 <= offset and offset + 4 <= length:
            return struct.unpack_from("<I", data, offset)[0]
        return 0

    def f32(offset):
        if 0 <= offset and offset + 4 <= length:
            return struct.unpack_from("<f", data, offset)[0]
        return 0.0

    def f64(offset):
        if 0 <= offset and offset + 8 <= length:
            return struct.unpack_from("<d", data, offset)[0]
        return 0.0

    def raw(offset, count):
        if count <= 0 or offset < 0 or offset >= length:
            return b""
        return data[offset : min(offset + count, length)]

    def text(offset, count):
        result = []
        for byte in raw(offset, count):
            result.append(OEM_TURKISH.get(byte, chr(byte)))
        return "".join(result).rstrip("\0")

    def length_prefixed_text(length_offset, text_offset, max_length=240):
        if (
            length_offset < 0
            or length_offset >= length
            or text_offset < 0
            or text_offset >= length
        ):
            return ""
        size = u8(length_offset)
        if size <= 0 or size > max_length or text_offset + size > length:
            return ""
        return text(text_offset, size).strip("\0 ")

    def positive_f32(offset, upper=100000):
        if offset < 0 or offset + 4 > length:
            return None
        value = f32(offset)
        if math.isfinite(value) and 0 < value <= upper:
            return value
        return None

    def valid_pair(x, y):
        return (
            math.isfinite(x)
            and math.isfinite(y)
            and abs(x) <= COORDINATE_LIMIT
            and abs(y) <= COORDINATE_LIMIT
        )

    def point(first, second, z=0.0):
        return {"x": second, "y": first, "z": z}

    def color_argb(red, green, blue):
        return ((255 << 24) | (red << 16) | (green << 8) | blue) & 0xFFFFFFFF

    def aligned_geometry_record(position):
        if position + 24 >= length or u8(position) not in GEOMETRY_BLOCK_KINDS:
            return False
        size = u32(position + 1) + 4
        if size < 10 or position + 5 + u32(position + 1) > length:
            return False
        record_type = u8(position + 6)
        y = f64(position + 8)
        x = f64(position + 16)
        return (
            1 <= record_type <= 15
            and valid_pair(x, y)
            and (abs(x) >= 10 or x == 0)
            and (abs(y) >= 10 or y == 0)
        )

    def read_epsg(base, max_length):
        haystack = data[base : min(base + max_length, length)]
        start_tag = haystack.find(b"<SRS>")
        if start_tag < 0:
            return ""
        position = base + start_tag + 5
        value = []
        while position < length and u8(position) != 60:
            value.append(text(position, 1) or "\0")
            position += 1
        return "".join(value).strip()


    def apply_metadata(block):
        kind = block["kind"]
        offset = block["offset"]
        size = block["size"]
        if kind == 25:
            if not metadata["version_name"]:
                metadata["version_name"] = text(offset + 6, u8(offset + 5))
            return
        if kind == 6:
            if offset + 17 >= length:
                return
            count = u16(offset + 16)
            for index in range(count):
                item = offset + 18 + index * 29
                if item + 29 > length:
                    break
                name = text(item + 5, u8(item + 4))
                if name.strip():
                    metadata["layer_names"].append(name)
            return
        if kind != 28:
            return
        name = text(offset + 6, u8(offset + 5))
        if name == "MPROJ":
            if offset + 21 < length:
                projections = {1: "Geographic", 2: "6", 3: "3"}
                datums = {0: "WGS-84", 1: "ITRF", 4: "ED50", 254: "ED50-HGK"}
                metadata["projection_code"] = u8(offset + 16)
                metadata["datum_code"] = u8(offset + 17)
                metadata["central_meridian"] = int(u8(offset + 21))
                if offset + 25 <= length:
                    metadata["central_meridian"] = struct.unpack_from(
                        "<i", data, offset + 21
                    )[0]
                if offset + 65 <= length and metadata["central_meridian"] <= 0:
                    dom = f64(offset + 57)
                    if math.isfinite(dom) and dom > 0:
                        metadata["central_meridian"] = _js_round(dom / 1000000)
                if offset + 41 <= length:
                    semi_major = f64(offset + 25)
                    semi_minor = f64(offset + 33)
                    if math.isfinite(semi_major):
                        metadata["semi_major"] = semi_major
                    if math.isfinite(semi_minor):
                        metadata["semi_minor"] = semi_minor
                metadata["projection_text"] = (
                    f"{datums.get(u8(offset + 17), 'Undefined')} / "
                    f"{projections.get(u8(offset + 16), 'Undefined')} / "
                    f"Zone {u8(offset + 21)}"
                )
        elif name == "TILED_XML":
            metadata["epsg"] = read_epsg(offset, min(size + 1, length - offset))
        elif name == "LEX.ST2" and offset + 20 < length:
            count = u8(offset + 20)
            for index in range(count):
                start = offset + 23 + index * 256
                color = start + 56
                if color + 2 >= length:
                    break
                metadata["layer_colors"].append(
                    color_argb(u8(color), u8(color + 1), u8(color + 2))
                )
                width = 0
                if start + 71 < length and (u8(start + 71) & 0x10):
                    value = f64(start + 63)
                    if 0 < value < 100:
                        width = _js_round(value * 1000) / 1000
                metadata["layer_widths"].append(width)

    def index_record(offset, size, shift):
        if offset + 7 >= length:
            return
        records.append(
            {
                "base": offset,
                "size": size,
                "shift": shift,
                "type": u8(offset + 6),
                "layer": u8(offset + 7),
            }
        )

    def scan_embedded_geometry(container):
        position = container["offset"] + 5
        end = container["offset"] + container["size"]
        while position + 6 < end:
            if u8(position) not in GEOMETRY_BLOCK_KINDS or u8(position + 5) != u8(
                position + 6
            ):
                position += 1
                continue
            size = u32(position + 1) + 4
            if size < 7 or position + size + 1 > end:
                position += 1
                continue
            index_record(position, size, 28 if u8(position) == 22 else 0)
            position += size + 1

    def scan_blocks():
        position = 0
        while position + 5 < length:
            size = u32(position + 1) + 4
            if size < 4 or position + size + 1 > length:
                position += 1
                continue
            kind = u8(position)
            if kind in GEOMETRY_BLOCK_KINDS and u8(position + 6) == 15:
                next_position = position + size + 1
                if not aligned_geometry_record(next_position):
                    for shift in range(1, 512):
                        if aligned_geometry_record(next_position + shift):
                            size += shift
                            break
            block = {"kind": kind, "offset": position, "size": size}
            if kind in GEOMETRY_BLOCK_KINDS and size >= 7:
                index_record(position, size, 28 if kind == 22 else 0)
            elif kind in CONTAINER_BLOCK_KINDS:
                scan_embedded_geometry(block)
            else:
                apply_metadata(block)
            position += size + 1

    def _layer_value(values, code, transform=None):
        for candidate in (code, code - 1):
            if 0 <= candidate < len(values):
                value = values[candidate]
                return transform(value) if transform is not None else value
        return None

    def layer_name(code):
        value = _layer_value(metadata["layer_names"], code)
        return value if value is not None else ""

    def layer_color(code):
        value = _layer_value(metadata["layer_colors"], code)
        if value is None:
            return None
        red = (value >> 16) & 255
        green = (value >> 8) & 255
        blue = value & 255
        if red == 0 and green == 0 and blue <= 1:
            return color_argb(0, 0, 0)
        return value

    def resolve_color(layer, code):
        if code == 1:
            return color_argb(0, 0, 255)
        if code == 255:
            return color_argb(255, 0, 0)
        if code == 0:
            return layer_color(layer)
        return None

    def layer_width(code):
        value = _layer_value(metadata["layer_widths"], code)
        if value is None or value <= 0:
            return None
        return value

    def base_entity(record, kind, coordinates, extra=None):
        color = resolve_color(record["layer"], u8(record["base"] + 37))
        if color is None:
            color = resolve_color(record["layer"], 0)
        entity = {
            "geometry_kind": kind,
            "layer_code": record["layer"],
            "layer_name": layer_name(record["layer"]),
            "color_argb": color,
            "name": "",
            "label_text": "",
            "text_height": 0,
            "rotation_degrees": 0,
            "box_width": 0,
            "box_height": 0,
            "scale": 0,
            "grid_x": 0,
            "grid_y": 0,
            "radius": 0,
            "start_angle": 0,
            "end_angle": 0,
            "is_closed": False,
            "coordinates": coordinates,
            "properties": {},
            "line_width": layer_width(record["layer"]),
        }
        if extra:
            entity.update(extra)
        return entity

    def first_vertex(record):
        base = record["base"]
        return [f64(base + 8), f64(base + 16), f32(base + 24)]

    def z_with_fallback(record):
        base = record["base"]
        z = f32(base + 24)
        return f32(base + 28) if z == 0 else z

    def points_equal(a, b):
        return (
            abs(a["x"] - b["x"]) < 0.001
            and abs(a["y"] - b["y"]) < 0.001
            and abs(a["z"] - b["z"]) < 0.001
        )

    def distance(a, b):
        return math.hypot(a["x"] - b["x"], a["y"] - b["y"], a["z"] - b["z"])

    def ring_is_closed(points):
        if len(points) < 4:
            return False
        if points_equal(points[0], points[-1]):
            return True
        if len(points) < 5:
            return False
        first_edge = distance(points[0], points[1])
        last_edge = distance(points[-2], points[-1])
        gap = distance(points[0], points[-1])
        reference = min(first_edge, last_edge)
        return reference > 0.001 and gap <= max(reference * 0.2, 0.05)

    def rectangle_metrics(points):
        if len(points) < 5:
            return None
        if points_equal(points[0], points[-1]):
            ring = [dict(p) for p in points[:-1]]
        else:
            ring = [dict(p) for p in points]
        if len(ring) > 4:
            changed = True
            while changed and len(ring) > 4:
                changed = False
                for index in range(len(ring)):
                    before = ring[(index - 1 + len(ring)) % len(ring)]
                    here = ring[index]
                    after = ring[(index + 1) % len(ring)]
                    ax = here["x"] - before["x"]
                    ay = here["y"] - before["y"]
                    bx = after["x"] - here["x"]
                    by = after["y"] - here["y"]
                    length_a = math.hypot(ax, ay)
                    length_b = math.hypot(bx, by)
                    if (
                        length_a < 0.001
                        or length_b < 0.001
                        or abs(ax * by - ay * bx) / (length_a * length_b) <= 0.02
                    ):
                        ring.pop(index)
                        changed = True
                        break
        if len(ring) != 4:
            return None
        edges = []
        for index in range(4):
            current = ring[index]
            following = ring[(index + 1) % 4]
            edges.append((following["x"] - current["x"], following["y"] - current["y"]))
        lengths = [math.hypot(x, y) for x, y in edges]
        if any(item < 0.001 for item in lengths):
            return None

        def close(a, b):
            return abs(a - b) <= max(max(abs(a), abs(b)) * 0.02, 0.02)

        if not close(lengths[0], lengths[2]) or not close(lengths[1], lengths[3]):
            return None
        for index in range(4):
            a = edges[index]
            b = edges[(index + 1) % 4]
            if (
                abs(
                    (a[0] * b[0] + a[1] * b[1])
                    / (lengths[index] * lengths[(index + 1) % 4])
                )
                > 0.03
            ):
                return None
        return {
            "width": lengths[0],
            "height": lengths[1],
            "rotation": (math.atan2(edges[0][1], edges[0][0]) * RAD_TO_DEG + 360) % 360,
        }

    def corner_ring(first, second, width, height, bottom, side):
        p0 = (first, second)
        p1 = (p0[0] + bottom[0] * width, p0[1] + bottom[1] * width)
        p2 = (p1[0] + side[0] * height, p1[1] + side[1] * height)
        p3 = (p0[0] + side[0] * height, p0[1] + side[1] * height)
        return [point(a, b) for a, b in (p0, p1, p2, p3, p0)]

    def rotated_rectangle(first, second, width, height, rotation):
        angle = rotation * math.pi / 180
        return corner_ring(
            first,
            second,
            width,
            height,
            (math.cos(angle), -math.sin(angle)),
            (math.sin(angle), math.cos(angle)),
        )

    def smart_object_ring(first, second, width, height, rotation):
        angle = rotation * math.pi / 180
        return corner_ring(
            first,
            second,
            width,
            height,
            (math.sin(angle), math.cos(angle)),
            (math.cos(angle), -math.sin(angle)),
        )

    def printable_prefixed_name(start, end):
        bounded = min(end, length)
        for index in range(max(0, start), max(0, bounded - 2)):
            size = u8(index)
            if size <= 0 or size > 64 or index + 1 + size > bounded:
                continue
            value = text(index + 1, size).strip("\0 ")
            if value and all(ord(char) >= 32 or char == "\t" for char in value):
                return value
        return ""

    def is_name_byte(value):
        return (
            48 <= value <= 57
            or 65 <= value <= 90
            or 97 <= value <= 122
            or value == 45
            or value == 95
        )

    def plan_box_name(record):
        end = min(length, record["base"] + record["size"] + 1)
        start = record["base"]
        for position in range(start, max(start, end - 3)):
            if data[position : position + 4].decode("latin-1").lower() != "plan":
                continue
            next_position = position + 4
            while (
                next_position < end
                and next_position - position < 32
                and is_name_byte(u8(next_position))
            ):
                next_position += 1
            name = data[position:next_position].decode("latin-1").strip("\0 ")
            if len(name) > 4 and re.fullmatch(r"\d+", name[4:]):
                return name
        return ""

    def parse_properties(start, end):
        entries = []
        index = max(0, start)
        while index < end - 4:
            key_length = u8(index)
            value_type_offset = index + 1 + key_length
            valid = 1 <= key_length <= 40 and value_type_offset + 2 < end
            if valid:
                key = raw(index + 1, key_length).decode("latin-1")
                valid = (
                    re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", key) is not None
                    and u8(value_type_offset) in (0x03, 0x09, 0x0F, 0x12)
                )
                if valid:
                    value_length = u8(value_type_offset + 1)
                    display_length_offset = value_type_offset + 2 + value_length
                    display_length = u8(display_length_offset)
                    if (
                        display_length_offset < end
                        and display_length_offset + 1 + display_length <= end
                    ):
                        entries.append(
                            {
                                "key": key,
                                "value": raw(
                                    value_type_offset + 2, value_length
                                ).decode("utf-8", errors="replace"),
                                "display": raw(
                                    display_length_offset + 1, display_length
                                ).decode("utf-8", errors="replace"),
                            }
                        )
                        index = display_length_offset + 1 + display_length
                        continue
            index += 1
        unset = {
            entry["display"]
            for entry in entries
            if entry["key"].startswith("chk")
            and entry["key"].endswith("IsNull")
            and entry["value"] == "True"
        }
        result = {}
        for entry in entries:
            key = entry["key"]
            if key.startswith("chk") and key.endswith("IsNull"):
                continue
            if entry["display"] in unset:
                continue
            if not entry["value"].strip():
                continue
            result[key] = entry["value"].strip()
        return result

    def ascii_token(start, end):
        bounded = min(end, length)
        position = max(0, start)
        while position < bounded:
            if not is_name_byte(u8(position)):
                position += 1
                continue
            token_start = position
            while position < bounded and is_name_byte(u8(position)):
                position += 1
            if position - token_start >= 3:
                return raw(token_start, position - token_start).decode(
                    "ascii", errors="replace"
                )
        return ""

    def decode(record):
        base = record["base"]
        size = record["size"]
        shift = record["shift"]
        record_type = record["type"]
        end = base + size + 1
        first, second, z = first_vertex(record)
        first_valid = valid_pair(first, second)
        shifted = base + shift
        coordinates = None

        if record_type == 1:
            if not first_valid:
                return None
            name_offset = shifted + 86
            return base_entity(
                record,
                "Point",
                [point(first, second, z_with_fallback(record))],
                {"name": text(name_offset + 1, u8(name_offset))},
            )

        if record_type == 2:
            tail = base + size
            second_first = f64(tail - 19)
            second_second = f64(tail - 11)
            if not first_valid or not valid_pair(second_first, second_second):
                return None
            return base_entity(
                record,
                "Line",
                [
                    point(first, second, z),
                    point(second_first, second_second, f32(tail - 3)),
                ],
            )

        if record_type == 3:
            if not first_valid:
                return None
            return base_entity(
                record,
                "Circle",
                [point(first, second, z)],
                {"radius": abs(f64(base + 50) - f64(base + 66)) / 2},
            )

        if record_type == 4:
            if not first_valid:
                return None
            return base_entity(
                record,
                "Arc",
                [point(first, second, z)],
                {
                    "radius": f64(shifted + 86),
                    "start_angle": f64(shifted + 104),
                    "end_angle": f64(shifted + 112),
                },
            )

        if record_type == 5:
            if not first_valid:
                return None
            label = (
                length_prefixed_text(shifted + 97, shifted + 98)
                or length_prefixed_text(shifted + 86, shifted + 87)
                or length_prefixed_text(base + 97, base + 98)
                or length_prefixed_text(base + 86, base + 87)
            )
            height = positive_f32(shifted + 86)
            if height is None:
                height = positive_f32(base + 86)
            if not label or height is None:
                return None
            return base_entity(
                record,
                "Text",
                [point(first, second, z_with_fallback(record))],
                {
                    "label_text": label,
                    "text_height": height,
                    "rotation_degrees": _normalize_angle(
                        f32(shifted + 90) * RAD_TO_DEG
                    ),
                },
            )

        if record_type == 6:
            if not first_valid:
                return None
            code_offset = shifted + 94
            if code_offset < base or code_offset >= length:
                code_offset = base + 94
            symbol_size = positive_f32(shifted + 86)
            if symbol_size is None:
                symbol_size = positive_f32(base + 86)
            if symbol_size is None:
                symbol_size = 5
            return base_entity(
                record,
                "Symbol",
                [point(first, second, z)],
                {
                    "label_text": f"S{u8(code_offset)}",
                    "text_height": symbol_size,
                    "rotation_degrees": _normalize_angle(
                        f32(shifted + 90) * RAD_TO_DEG
                    ),
                },
            )

        if record_type == 7:
            label = text(shifted + 87, u8(shifted + 86))
            count = math.floor((size + 1 - 113 - shift) / 24)
            if count < 2:
                return None
            coordinates = []
            for index in range(count):
                vertex = shifted + 113 + index * 24
                if vertex + 24 > length:
                    break
                a = f64(vertex)
                b = f64(vertex + 8)
                if valid_pair(a, b):
                    coordinates.append(point(a, b, f64(vertex + 16)))
            if len(coordinates) < 2:
                return None
            closed = ring_is_closed(coordinates)
            if closed and not points_equal(coordinates[0], coordinates[-1]):
                coordinates.append(dict(coordinates[0]))
            rectangle = rectangle_metrics(coordinates)
            return base_entity(
                record,
                "Polygon" if closed else "Polyline",
                coordinates,
                {
                    "label_text": label,
                    "is_closed": closed,
                    "box_width": rectangle["width"] if rectangle else 0,
                    "box_height": rectangle["height"] if rectangle else 0,
                    "rotation_degrees": rectangle["rotation"] if rectangle else 0,
                },
            )

        if record_type == 9:
            if not first_valid:
                return None
            start = shifted + 122
            if start + 8 > end:
                return None
            coordinates = []
            bad_streak = 0
            position = start
            while position < end - 7:
                delta_first = f32(position)
                delta_second = f32(position + 4)
                if not math.isfinite(delta_first) or not math.isfinite(delta_second):
                    if coordinates:
                        bad_streak += 1
                        if bad_streak >= 4:
                            break
                    position += 18
                    continue
                a = first + delta_first
                b = second + delta_second
                if not valid_pair(a, b):
                    if coordinates:
                        bad_streak += 1
                        if bad_streak >= 4:
                            break
                    position += 18
                    continue
                bad_streak = 0
                nxt = point(a, b, z)
                previous = coordinates[-1] if coordinates else None
                if (
                    previous is None
                    or abs(previous["x"] - nxt["x"]) >= 0.0001
                    or abs(previous["y"] - nxt["y"]) >= 0.0001
                ):
                    coordinates.append(nxt)
                position += 18
            if len(coordinates) < 2:
                return None
            return base_entity(record, "Polyline", coordinates)

        if record_type == 10:
            second_first = f64(shifted + 104)
            second_second = f64(shifted + 112)
            if not first_valid or not valid_pair(second_first, second_second):
                return None
            width = abs(second_first - first)
            height = abs(second_second - second)
            rotation = _normalize_angle(f32(shifted + 120) * RAD_TO_DEG)
            return base_entity(
                record,
                "Polygon",
                rotated_rectangle(first, second, width, height, rotation),
                {
                    "is_closed": True,
                    "box_width": width,
                    "box_height": height,
                    "rotation_degrees": rotation,
                    "label_text": plan_box_name(record),
                },
            )

        if record_type == 11:
            a = f64(base + 50)
            b = f64(base + 58)
            c = f64(base + 66)
            d = f64(base + 74)
            if not valid_pair(a, b) or not valid_pair(c, d):
                return None
            low_first = min(a, c)
            high_first = max(a, c)
            low_second = min(b, d)
            high_second = max(b, d)
            if (
                abs(high_first - low_first) < 0.001
                or abs(high_second - low_second) < 0.001
            ):
                return None
            return base_entity(
                record,
                "MapSheet",
                [
                    point(low_first, low_second),
                    point(high_first, low_second),
                    point(high_first, high_second),
                    point(low_first, high_second),
                    point(low_first, low_second),
                ],
                {
                    "is_closed": True,
                    "box_width": high_first - low_first,
                    "box_height": high_second - low_second,
                    "label_text": printable_prefixed_name(base + 86, end),
                },
            )

        if record_type == 12:
            def vertex(first_offset, second_offset, z_offset=None):
                if (
                    base + first_offset + 8 > length
                    or base + second_offset + 8 > length
                ):
                    return None
                a = f64(base + first_offset)
                b = f64(base + second_offset)
                if not valid_pair(a, b):
                    return None
                return point(
                    a, b, 0.0 if z_offset is None else f32(base + z_offset)
                )

            a = vertex(8, 16, 24)
            b = vertex(86, 94, 102)
            c = vertex(106, 114, 122)
            if a is None or b is None or c is None:
                return None
            cross = (b["x"] - a["x"]) * (c["y"] - a["y"]) - (
                b["y"] - a["y"]
            ) * (c["x"] - a["x"])
            if abs(cross) <= 0.0001:
                return None
            return base_entity(
                record, "Triangle", [a, b, c], {"is_closed": True}
            )

        if record_type == 13:
            if not first_valid:
                return None
            return base_entity(
                record,
                "Block",
                [point(first, second, z)],
                {
                    "label_text": printable_prefixed_name(shifted + 86, end),
                    "rotation_degrees": _normalize_angle(
                        f32(shifted + 118) * RAD_TO_DEG
                    ),
                },
            )

        if record_type == 15:
            if not first_valid:
                return None
            width = f64(base + 169)
            height = f64(base + 177)
            grid_x = f64(base + 185)
            grid_y = f64(base + 193)
            if not (0.001 <= width <= 100000 and 0.001 <= height <= 100000):
                a = f64(base + 66)
                b = f64(base + 74)
                if not valid_pair(a, b):
                    return None
                width = abs(b - second)
                height = abs(a - first)
            if (
                width < 0.001
                or height < 0.001
                or width > 100000
                or height > 100000
            ):
                return None
            if not math.isfinite(grid_x) or grid_x < 0 or grid_x > 100000:
                grid_x = 0
            if not math.isfinite(grid_y) or grid_y < 0 or grid_y > 100000:
                grid_y = 0
            angle_grads = f32(base + 82)
            rotation = (
                _normalize_angle(angle_grads * 0.9)
                if math.isfinite(angle_grads)
                else 0
            )
            scale = f32(base + 86)
            record_bytes = raw(base, max(0, end - base))
            label = (
                "BASIC"
                if b"BASIC" in record_bytes
                else ascii_token(base + 145, end)
            )
            properties = parse_properties(base + 140, end)
            return base_entity(
                record,
                "SmartObject",
                smart_object_ring(first, second, width, height, rotation),
                {
                    "is_closed": True,
                    "box_width": width,
                    "box_height": height,
                    "rotation_degrees": rotation,
                    "scale": scale if math.isfinite(scale) else 0,
                    "grid_x": grid_x,
                    "grid_y": grid_y,
                    "label_text": label,
                    "properties": properties,
                },
            )

        return None

    scan_blocks()
    entities = []
    for record in records:
        if record["type"] not in DECODERS:
            unsupported[record["type"]] = unsupported.get(record["type"], 0) + 1
            continue
        entity = decode(record)
        if entity is not None:
            entities.append(entity)
    has_smart_object = any(
        entity["geometry_kind"] == "SmartObject" for entity in entities
    )
    if has_smart_object:
        output_entities = [
            entity
            for entity in entities
            if not (
                entity["geometry_kind"] == "Symbol"
                and entity["layer_code"] == 0
                and entity["label_text"] == "S0"
            )
        ]
    else:
        output_entities = entities

    return {
        "entities": output_entities,
        "layer_names": metadata["layer_names"],
        "layer_colors": metadata["layer_colors"],
        "version_name": metadata["version_name"],
        "epsg": metadata["epsg"],
        "projection_text": metadata["projection_text"],
        "projection_code": metadata["projection_code"],
        "datum_code": metadata["datum_code"],
        "central_meridian": metadata["central_meridian"],
        "semi_major": metadata["semi_major"],
        "semi_minor": metadata["semi_minor"],
        "unsupported_geometry_types": unsupported,
        "parser_backend": "python",
    }
