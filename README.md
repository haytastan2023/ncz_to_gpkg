# NCZ to GPKG (a QGIS 4.xx plugin with multi-language)
name=NCZ to GPKG

qgisMinimumVersion=4.0

description=Convert NCZ drawing files to a GeoPackage file and display them as QGIS layers.

about="NCZ to GPKG" reads NCZ drawing files and adds point, line, polygon and text vector layers named after the file. It reads points, lines, polylines, polygons, arcs, circles, text, symbols, map sheets, blocks and smart objects. UCGEN_MODEL features also become TIN point and polygon layers. It takes the CRS from the file or infers it from the drawing projection, styles features by NCZ layer and drawing colour, and shows Text entities as labels. The interface of this application supports the following languages: Türkçe, English, Deutsch, Русский, 日本語, العربية

version=1.0.0

author=Dr. Hayati TASTAN, 25.12.2026, PAK-BİLİŞİM, Ankara

email=haytastan2023@gmail.com

category=Vector

license=GPL-2.0-or-later

tags=ncz,cad,import,convert,vector,gis,display,tin,pointz,polygonz

icon=icon.png

homepage=https://www.linkedin.com/in/hayatitastan/

repository=https://github.com/haytastan2023/ncz_to_gpkg

tracker=https://github.com/haytastan2023/ncz_to_gpkg/issues

changelog=1.0.0 - First release. Reads NCZ files, converts to a GeoPackage file and displays them in QGIS 4.x.

experimental=False

deprecated=False
