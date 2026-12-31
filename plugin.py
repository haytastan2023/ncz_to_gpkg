# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Dr. Hayati TASTAN, PAK-BİLİŞİM
# This program is free software, licensed under the GNU General Public License v2.0 or later. See the LICENSE file.
"""NCZ to GPKG: convert Netcad NCZ files to QGIS layers and GeoPackage files.

Targets QGIS 4.x (Qt 6 / PyQt6). The plugin parses a .ncz drawing, infers the
CRS when the file has none, and builds Point3D, TextPoint3D, Line3D,
Polygon3D and TIN layers named after the file. The layers use categorized styles from the
NCZ colours, the TextPoint3D layer shows labels, and the selected layers can
be written to a GeoPackage file with their styles inside the file.
"""

import json
import os

from qgis.core import (
    Qgis,
    QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsField,
    QgsFillSymbol,
    QgsGeometry,
    QgsLayerTreeLayer,
    QgsLineString,
    QgsLineSymbol,
    QgsMapLayer,
    QgsMapLayerLegendUtils,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPoint,
    QgsPolygon,
    QgsPointXY,
    QgsProject,
    QgsProperty,
    QgsRectangle,
    QgsRendererCategory,
    QgsTextFormat,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QMetaType
from qgis.PyQt.QtGui import QAction, QColor, QIcon
from qgis.PyQt.QtWidgets import QInputDialog

from .ncz_crs import MERIDIANS, infer_epsg, is_turkish_projected, normalize_crs_code
from .ncz_geometry import entity_geometry
from .ncz_parser import parse_ncz

DEFAULT_COLOR = "#0e9f8e"
# NCZ angles are counter-clockwise; QGIS labels and markers rotate clockwise.
CLOCKWISE_ROTATION = '- "rotation_degrees"'

GEOMETRY_CATEGORY = {
    "Point": "Point3D",
    "LineString": "Line3D",
    "Polygon": "Polygon3D",
}
# Layer names after the file stem, in creation and display order (top first).
LAYER_CATEGORIES = (
    "Point3D",
    "TextPoint3D",
    "Line3D",
    "Polygon3D",
    "TIN-Point",
    "TIN-PointZ",
    "TIN-PolygonZ",
)
# Layer geometry type and z flag for each layer category.
LAYER_GEOMETRY_TYPES = {
    "Point3D": ("PointZ", True),
    "TextPoint3D": ("PointZ", True),
    "Line3D": ("LineStringZ", True),
    "Polygon3D": ("PolygonZ", True),
    "TIN-PolygonZ": ("PolygonZ", True),
    "TIN-PointZ": ("PointZ", True),
    "TIN-Point": ("Point", False),
}
TIN_LAYER_NAME = "UCGEN_MODEL"
# Sheet-frame layers and the UCGEN_MODEL triangles in the Polygon3D layer
# start unchecked.
UNCHECKED_POLYGON_LAYERS = {"PINDEX_1000", "CIZPEN", TIN_LAYER_NAME}

_FALLBACK_CRS_GROUPS = (
    ("TUREF / TM", 5253, 6),
    ("TUREF / GK", 5269, 3),
    ("ED50 / TM", 2319, 6),
    ("ED50 / GK", 2206, 3),
)


def _fallback_crs_labels():
    labels = ["EPSG:4326 - WGS 84"]
    labels.extend(
        f"EPSG:{base + index} - {title}{meridian} ({degree} degree)"
        for title, base, degree in _FALLBACK_CRS_GROUPS
        for index, meridian in enumerate(MERIDIANS)
    )
    labels.append("EPSG:3857 - WGS 84 / Pseudo-Mercator")
    return labels


FALLBACK_CRS_LABELS = _fallback_crs_labels()


def _make_fields(include_z=False, include_z_text=False):
    fields = [
        QgsField("layer_name", QMetaType.Type.QString),
        QgsField("layer_code", QMetaType.Type.Int),
        QgsField("geometry_kind", QMetaType.Type.QString),
        QgsField("name", QMetaType.Type.QString),
        QgsField("symbol_number", QMetaType.Type.Int),
        QgsField("color", QMetaType.Type.QString),
        QgsField("text_height", QMetaType.Type.Double),
        QgsField("rotation_degrees", QMetaType.Type.Double),
        QgsField("properties", QMetaType.Type.QString),
        QgsField("style_key", QMetaType.Type.QString),
    ]
    if include_z:
        fields.append(QgsField("z", QMetaType.Type.Double))
    if include_z_text:
        fields.append(QgsField("Z", QMetaType.Type.QString))
    return fields


def _entity_color(entity):
    argb = entity.get("color_argb")
    if not argb:
        return QColor(DEFAULT_COLOR)
    value = int(argb) & 0xFFFFFFFF
    return QColor((value >> 16) & 255, (value >> 8) & 255, value & 255)


def _entity_symbol_number(entity):
    label = entity.get("label_text") or ""
    if label.startswith("S") and label[1:].isdigit():
        return int(label[1:])
    return 0


def _layer_category(entity, geometry_type):
    if entity.get("geometry_kind") == "Text":
        return "TextPoint3D"
    return GEOMETRY_CATEGORY[geometry_type]


def _is_tin_entity(entity):
    layer_name = (entity.get("layer_name") or "").strip().upper()
    return layer_name == TIN_LAYER_NAME


def _collect_tin_shapes(entities, drop_frame):
    """Return UCGEN_MODEL polygons and their unique vertices.

    Returns (polygons, vertices): polygons is a list of (entity, ring) with
    closed (x, y, z) rings; vertices is a list of (entity, (x, y, z)) with
    each unique vertex once.
    """
    polygons = []
    vertices = []
    seen = set()
    for entity in entities:
        layer_code = entity.get("layer_code") or 0
        if drop_frame and layer_code == 0:
            continue
        if not _is_tin_entity(entity):
            continue
        geom = entity_geometry(entity, keep_z=True)
        if geom is None:
            continue
        geometry_type, coordinates = geom
        if geometry_type != "Polygon":
            continue
        ring = coordinates[0]
        polygons.append((entity, ring))
        for x, y, z in ring:
            key = (x, y, z)
            if key in seen:
                continue
            seen.add(key)
            vertices.append((entity, (x, y, z)))
    return polygons, vertices


def _to_qgs_geometry(geometry_type, coordinates, with_z=False):
    if geometry_type == "Point":
        if with_z:
            return QgsGeometry(QgsPoint(*coordinates))
        return QgsGeometry.fromPointXY(QgsPointXY(coordinates[0], coordinates[1]))
    if geometry_type == "LineString":
        if with_z:
            line = QgsLineString([
                QgsPoint(point[0], point[1], point[2] if len(point) > 2 else 0)
                for point in coordinates
            ])
            return QgsGeometry(line)
        return QgsGeometry.fromPolylineXY([QgsPointXY(x, y) for x, y in coordinates])
    ring = coordinates[0]
    if with_z:
        line = QgsLineString([
            QgsPoint(point[0], point[1], point[2] if len(point) > 2 else 0)
            for point in ring
        ])
        polygon = QgsPolygon()
        polygon.setExteriorRing(line)
        return QgsGeometry(polygon)
    return QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in ring]])


def _line_width_value(line_width):
    return float(line_width) if line_width else 0.4


def _make_marker_symbol(color, is_text):
    symbol = QgsMarkerSymbol.createSimple(
        {
            "name": "triangle" if is_text else "circle",
            "color": color.name(),
            "outline_color": color.name(),
            "outline_width": "0.2",
            "size": "2.4",
        }
    )
    if is_text:
        symbol.setSizeUnit(Qgis.RenderUnit.MapUnits)
        symbol.setDataDefinedSize(QgsProperty.fromField("text_height"))
        symbol.setDataDefinedAngle(QgsProperty.fromExpression(CLOCKWISE_ROTATION))
        symbol.setOpacity(0.0)
    return symbol


def _make_symbol(geometry_type, color, line_width, is_text):
    if geometry_type == "Point":
        return _make_marker_symbol(color, is_text)
    if geometry_type == "LineString":
        return QgsLineSymbol.createSimple(
            {"line_color": color.name(), "line_width": f"{line_width:g}"}
        )
    symbol = QgsFillSymbol.createSimple(
        {
            "color": color.name(),
            "outline_color": color.name(),
            "outline_width": "0.26",
            "style": "solid",
        }
    )
    symbol.setOpacity(0.35)
    return symbol


def _style_key(layer_label, color, line_width):
    key = f"{layer_label}|{color.name()}"
    if line_width is not None:
        key += f"|{line_width:g}"
    return key


def _apply_categorized_style(layer, geometry_type, styles, is_text, is_polygon):
    layer_counts = {}
    for layer_label, _, _ in styles.values():
        layer_counts[layer_label] = layer_counts.get(layer_label, 0) + 1
    categories = []
    for key, (layer_label, color, width) in styles.items():
        label = layer_label
        if layer_counts[layer_label] > 1:
            if geometry_type == "LineString":
                label = f"{label} ({color.name()}, {width:g})"
            else:
                label = f"{label} ({color.name()})"
        symbol = _make_symbol(geometry_type, color, width, is_text)
        render = not (
            is_polygon
            and (layer_label or "").strip().upper() in UNCHECKED_POLYGON_LAYERS
        )
        categories.append(QgsRendererCategory(key, symbol, label, render))
    layer.setRenderer(QgsCategorizedSymbolRenderer("style_key", categories))


def _enable_name_labels(layer):
    settings = QgsPalLayerSettings()
    settings.fieldName = "name"
    text_format = QgsTextFormat()
    text_format.setSize(2.5)
    text_format.setSizeUnit(Qgis.RenderUnit.MapUnits)
    settings.setFormat(text_format)
    properties = settings.dataDefinedProperties()
    for key, field in (
        (QgsPalLayerSettings.Property.Color, "color"),
        (QgsPalLayerSettings.Property.Size, "text_height"),
    ):
        properties.setProperty(key, QgsProperty.fromField(field))
    properties.setProperty(
        QgsPalLayerSettings.Property.LabelRotation,
        QgsProperty.fromExpression(CLOCKWISE_ROTATION),
    )
    layer.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    layer.setLabelsEnabled(True)


def build_layers(parsed, epsg, stem, categories=None):
    """Create memory vector layers from a parse_ncz result.

    Creates <stem>-Point3D (PointZ, with a Z attribute), <stem>-TextPoint3D
    (PointZ, with a Z attribute), <stem>-Line3D (LineStringZ),
    <stem>-Polygon3D (PolygonZ, with the UCGEN_MODEL triangles unchecked) and,
    for UCGEN_MODEL features, <stem>-TIN-Point (unique vertices as 2D points
    with a z attribute), <stem>-TIN-PointZ (unique vertices as PointZ) and
    <stem>-TIN-PolygonZ (triangle polygons with z) layers for the categories
    that have features, in that order. When categories is given, only those
    categories are made. Returns (layers, feature_count).
    """
    entities = parsed.get("entities") or []
    drop_frame = is_turkish_projected(epsg)
    buckets = {}
    for entity in entities:
        layer_code = entity.get("layer_code") or 0
        if drop_frame and layer_code == 0:
            continue
        is_tin = _is_tin_entity(entity)
        geom = entity_geometry(entity, keep_z=True)
        if geom is None:
            continue
        geometry_type, coordinates = geom
        # UCGEN_MODEL triangles also go to the Polygon3D layer (unchecked).
        # Other UCGEN_MODEL shapes live only in the dedicated TIN layers.
        if is_tin and geometry_type != "Polygon":
            continue
        category = _layer_category(entity, geometry_type)
        buckets.setdefault(category, []).append((entity, geometry_type, coordinates))
    tin_polygons, tin_vertices = _collect_tin_shapes(entities, drop_frame)
    if tin_polygons:
        buckets["TIN-PolygonZ"] = [
            (entity, "Polygon", [ring]) for entity, ring in tin_polygons
        ]
    if tin_vertices:
        values = [(entity, "Point", point) for entity, point in tin_vertices]
        buckets["TIN-PointZ"] = values
        buckets["TIN-Point"] = list(values)

    project = QgsProject.instance()
    used_names = {layer.name() for layer in project.mapLayers().values()}
    layers = []
    feature_count = 0
    for category in LAYER_CATEGORIES:
        if categories is not None and category not in categories:
            continue
        items = buckets.get(category)
        if not items:
            continue
        title = f"{stem}-{category}"
        base_title = title
        suffix = 2
        while title in used_names:
            title = f"{base_title} ({suffix})"
            suffix += 1
        used_names.add(title)

        geometry_type = items[0][1]
        layer_geometry, with_z = LAYER_GEOMETRY_TYPES.get(
            category, (geometry_type, True)
        )
        add_z_attribute = category == "TIN-Point"
        add_z_text = category in ("Point3D", "TextPoint3D")
        layer = QgsVectorLayer(f"{layer_geometry}?crs=EPSG:{epsg}", title, "memory")
        if not layer.isValid():
            continue
        provider = layer.dataProvider()
        provider.addAttributes(
            _make_fields(include_z=add_z_attribute, include_z_text=add_z_text)
        )
        layer.updateFields()
        fields = layer.fields()

        features = []
        styles = {}
        for entity, item_geometry_type, coordinates in items:
            geometry = _to_qgs_geometry(
                item_geometry_type, coordinates, with_z=with_z
            )
            if geometry is None or geometry.isNull():
                continue
            color = _entity_color(entity)
            layer_code = int(entity.get("layer_code") or 0)
            layer_label = entity.get("layer_name") or f"Layer {layer_code}"
            width = (
                _line_width_value(entity.get("line_width"))
                if item_geometry_type == "LineString"
                else None
            )
            style_key = _style_key(layer_label, color, width)
            styles.setdefault(style_key, (layer_label, color, width))
            label = entity.get("label_text") or entity.get("name") or ""
            feature = QgsFeature(fields)
            feature.setGeometry(geometry)
            attributes = [
                layer_label,
                layer_code,
                entity.get("geometry_kind") or "",
                label,
                _entity_symbol_number(entity),
                color.name(),
                float(entity.get("text_height") or 0),
                float(entity.get("rotation_degrees") or 0),
                json.dumps(entity.get("properties") or {}, ensure_ascii=False),
                style_key,
            ]
            if add_z_attribute:
                attributes.append(float(coordinates[2]))
            if add_z_text:
                attributes.append(f"{float(coordinates[2]):.2f}")
            feature.setAttributes(attributes)
            features.append(feature)
        if not features:
            continue
        provider.addFeatures(features)
        layer.updateExtents()
        is_text = category == "TextPoint3D"
        _apply_categorized_style(
            layer, geometry_type, styles, is_text, category == "Polygon3D"
        )
        if is_text:
            _enable_name_labels(layer)
        layers.append(layer)
        feature_count += len(features)
    return layers, feature_count


def load_source(path):
    """Parse an NCZ file and find its CRS and name stem.

    Returns (parsed, epsg, stem). epsg is "" when the file has no usable CRS.
    Raises ValueError when the file has no drawable shapes.
    """
    with open(path, "rb") as handle:
        buffer = handle.read()
    parsed = parse_ncz(buffer)
    entities = parsed.get("entities") or []
    if not entities:
        raise ValueError("No drawable shapes were found in this NCZ file.")
    epsg = normalize_crs_code(parsed.get("epsg", ""))
    if not epsg:
        epsg = infer_epsg(parsed.get("projection_text", ""), entities)
    if epsg and not QgsCoordinateReferenceSystem(f"EPSG:{epsg}").isValid():
        epsg = ""
    stem = os.path.splitext(os.path.basename(path))[0]
    return parsed, epsg, stem


def ask_for_crs(parent, title, prompt):
    """Ask the user for the drawing CRS. Returns an EPSG code or ""."""
    label, ok = QInputDialog.getItem(
        parent,
        title,
        prompt,
        FALLBACK_CRS_LABELS,
        0,
        False,
    )
    if not ok or not label:
        return ""
    return normalize_crs_code(label.split()[0])


def _styled_gpkg_layer(gpkg_path, styled):
    """Open one layer from a GeoPackage and copy the NCZ style to it."""
    name = styled.name()
    layer = QgsVectorLayer(f"{gpkg_path}|layername={name}", name, "ogr")
    if not layer.isValid():
        return None
    layer.setRenderer(styled.renderer().clone())
    if styled.labelsEnabled():
        _enable_name_labels(layer)
    return layer


def write_gpkg(layers, gpkg_path):
    """Write vector layers and their styles to a GeoPackage file.

    The first layer creates or replaces the file; later layers are added as
    new layers in the same file. After the data is written, the NCZ colours
    and text labels are saved as the default style of each layer inside the
    file. Returns an error text or "".
    """
    transform_context = QgsCoordinateTransformContext()
    for index, layer in enumerate(layers):
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = layer.name()
        options.fileEncoding = "UTF-8"
        if index == 0:
            options.actionOnExistingFile = (
                QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteFile
            )
        else:
            options.actionOnExistingFile = (
                QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
            )
        result = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer, gpkg_path, transform_context, options
        )
        if result[0] != QgsVectorFileWriter.WriterError.NoError:
            return result[1] or "Could not write the GeoPackage file."
    categories = (
        QgsVectorLayer.StyleCategory.Symbology
        | QgsVectorLayer.StyleCategory.Labeling
    )
    for styled in layers:
        layer = _styled_gpkg_layer(gpkg_path, styled)
        if layer is None:
            return f"Could not reopen layer {styled.name()} to save its style."
        result, message = layer.saveStyleToDatabaseV2(
            "default", "NCZ to GPKG style", True, "", categories
        )
        if result != QgsMapLayer.SaveStyleResult.Success:
            return message or "Could not save the layer style in the GeoPackage."
    return ""


def load_gpkg_layers(gpkg_path, styled_layers):
    """Load the layers written to a GeoPackage with the same styling."""
    loaded = []
    for styled in styled_layers:
        layer = _styled_gpkg_layer(gpkg_path, styled)
        if layer is not None:
            loaded.append(layer)
    return loaded


def _group_layers(layers, group_name):
    project = QgsProject.instance()
    group = project.layerTreeRoot().addGroup(group_name)
    for layer in layers:
        project.addMapLayer(layer, False)
        node = QgsLayerTreeLayer(layer)
        if layer.geometryType() == Qgis.GeometryType.Polygon:
            renderer = layer.renderer()
            for index, category in enumerate(renderer.categories()):
                legend_symbol = category.symbol().clone()
                legend_symbol.setOpacity(1.0)
                QgsMapLayerLegendUtils.setLegendNodeCustomSymbol(
                    node, index, legend_symbol
                )
        group.addChildNode(node)


def _zoom_to_layers(iface, layers):
    project = QgsProject.instance()
    dest_crs = project.crs()
    context = project.transformContext()
    combined = None
    for layer in layers:
        rect = QgsRectangle(layer.extent())
        if rect.isEmpty():
            continue
        if layer.crs() != dest_crs:
            transform_failed = False
            try:
                transform = QgsCoordinateTransform(layer.crs(), dest_crs, context)
                rect = transform.transformBoundingBox(rect)
            except Exception:
                transform_failed = True
            if transform_failed:
                continue
        if combined is None:
            combined = rect
        else:
            combined.combineExtentWith(rect)
    if combined is not None and not combined.isEmpty():
        iface.mapCanvas().setExtent(combined)
        iface.mapCanvas().refresh()


class NczToGpkgPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None

    def initGui(self):
        icon = QIcon(os.path.join(os.path.dirname(__file__), "icon.png"))
        self.action = QAction(
            icon, "NCZ to GPKG Convertor...", self.iface.mainWindow()
        )
        self.action.setObjectName("nczToGpkgImportAction")
        self.action.setWhatsThis(
            "Convert a Netcad NCZ drawing to a GeoPackage and display it"
        )
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu("&NCZ to GPKG", self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.action is not None:
            self.iface.removePluginMenu("&NCZ to GPKG", self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action = None

    def run(self):
        # Imported here to avoid a circular import with dialog.py.
        from .dialog import NczConvertDialog

        dialog = NczConvertDialog(self.iface, self.iface.mainWindow())
        dialog.exec()
