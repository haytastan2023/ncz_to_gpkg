# NCZ to GPKG (a QGIS 4.xx plugin with multi-language)

Convert NCZ drawing files to a GeoPackage file and display them as QGIS layers.

## Version

1.0.4

## 3D layers

The plugin reads NCZ coordinates with their heights and builds 3D vector layers
named after the file:

- `*-Point3D` (PointZ): point features.
- `*-TextPoint3D` (PointZ): text features, shown with labels.
- `*-Line3D` (LineStringZ): line and polyline features.
- `*-Polygon3D` (PolygonZ): polygon and triangle features. `UCGEN_MODEL`
  triangles are also in `*-Polygon3D` and start unchecked in the legend.

`*-Point3D` and `*-TextPoint3D` have a `Z` text attribute. Its value is the
elevation, formatted with two decimals (for example `72.78`).

For `UCGEN_MODEL` features, the plugin also builds these TIN layers:

- `*-TIN-Point` (Point): unique vertices as 2D points with a `z` number
  attribute.
- `*-TIN-PointZ` (PointZ): unique vertices with Z.
- `*-TIN-PolygonZ` (PolygonZ): triangle polygons with Z.

The layers use categorized styles from the NCZ layer and drawing colour. Sheet
frames (`PINDEX_1000`, `CIZPEN`) and `UCGEN_MODEL` triangles start unchecked
in `*-Polygon3D`. The plugin takes the CRS from the file or infers it from the
drawing projection. The interface supports Türkçe, English, Deutsch, Русский,
日本語 and العربية.

name=NCZ to GPKG

qgisMinimumVersion=4.0

description=Convert NCZ drawing files to a GeoPackage file and display them as QGIS layers.

about="NCZ to GPKG" reads NCZ drawing files and adds 3D point, text point, line and polygon layers named after the file: *-Point3D (PointZ), *-TextPoint3D (PointZ), *-Line3D (LineStringZ) and *-Polygon3D (PolygonZ). Point3D and TextPoint3D have a Z text attribute with the elevation in xxxx.yy format. It reads points, lines, polylines, polygons, arcs, circles, text, symbols, map sheets, blocks and smart objects. UCGEN_MODEL features also become TIN point and polygon layers and the UCGEN_MODEL triangles are added to Polygon3D. It takes the CRS from the file or infers it from the drawing projection, styles features by NCZ layer and drawing colour, and shows Text entities as labels. The interface of this application supports the following languages: Türkçe, English, Deutsch, Русский, 日本語, العربية The NCZ file format was originally developed by NetCAD software and is also supported by other software tools. NetCAD is a registered trademark of its respective owner. Other software tools that produce NCZ files may also be owned by their respective companies. This plugin does not contain, include, or incorporate any part of the NetCAD software or any other third-party software. This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 2 of the License, or (at your option) any later version. It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY. See the LICENSE file for the full text.

version=1.0.4

author=Dr. Hayati TASTAN, 25.12.2026, PAK-BİLİŞİM, Ankara

email=haytastan2023@gmail.com

category=Vector

license=GPL-2.0-or-later

tags=ncz,cad,import,convert,vector,gis,display,tin,point3d,textpoint3d,line3d,polygon3d,pointz,polygonz

icon=icon.png

homepage=https://www.linkedin.com/in/hayatitastan/

repository=https://github.com/haytastan2023/ncz_to_gpkg

tracker=https://github.com/haytastan2023/ncz_to_gpkg/issues

changelog=1.0.4 - Graphics are converted to 3D layers (Point3D, TextPoint3D, Line3D, Polygon3D) with a Z attribute. 1.0.0 - First release. Reads NCZ files, converts to a GeoPackage file and displays them in QGIS 4.x.

experimental=False

deprecated=False
