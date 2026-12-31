# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Dr. Hayati TASTAN, PAK-BİLİŞİM
# This program is free software, licensed under the GNU General Public License v2.0 or later. See the LICENSE file.
"""Qt 6 dialog that converts an NCZ file to a GeoPackage file."""

import os

from qgis.core import Qgis, QgsSettings
from qgis.PyQt.QtCore import Qt, QUrl, pyqtSignal
from qgis.PyQt.QtGui import QDesktopServices, QPixmap
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .ncz_crs import ncz_info_lines
from .plugin import (
    _group_layers,
    _zoom_to_layers,
    ask_for_crs,
    build_layers,
    load_gpkg_layers,
    load_source,
    write_gpkg,
)

DIALOG_TITLE = "NCZ to GPKG Convertor"
WEBSITE_URL = "https://www.linkedin.com/in/hayatitastan/"
LOGO_SIZE = 96
# Left and right header columns have this width, so the titles stay centered.
HEADER_SIDE_WIDTH = 180
LANGUAGES = (
    ("tr", "Türkçe"),
    ("en", "English"),
    ("de", "Deutsch"),
    ("ru", "Русский"),
    ("ja", "日本語"),
    ("ar", "العربية"),
)
LANGUAGE_SETTINGS_KEY = "ncz_to_gpkg/language"
CATEGORY_KEYS = (
    "Point3D",
    "Line3D",
    "Polygon3D",
    "TextPoint3D",
    "TIN-PolygonZ",
    "TIN-PointZ",
    "TIN-Point",
)

# In the checkbox labels, * is the name of the input NCZ file.
TRANSLATIONS = {
    "en": {
        "window_title": DIALOG_TITLE,
        "heading": "NCZ => GPKG\nConvertor",
        "language": "Language",
        "input_button": "Select input NCZ file",
        "input_placeholder": "Input NCZ file here",
        "output_button": "Select output GPKG file",
        "output_placeholder": "Output GPKG file here",
        "cancel": "Cancel",
        "close": "Close",
        "ncz_info": "NCZ info",
        "info": {
            "version": "NCZ Version",
            "datum": "Datum",
            "ellipsoid": "Elipsoid",
            "projection": "Projection",
            "central_meridian": "Central Median",
            "zone_width": "Zone width",
            "geographic": "Geographic",
            "degree_6": "6 degree",
            "degree_3": "3 degree",
            "unknown": "Unknown",
        },
        "convert": "Convert",
        "display": "Convert and Display",
        "checks": {
            "Point3D": "Convert POINT graphics to a *-Point3D layer (PointZ)",
            "Line3D": "Convert LINE graphics to a *-Line3D layer (LineZ)",
            "Polygon3D": "Convert POLYGON graphics to a *-Polygon3D layer (PolygonZ)",
            "TextPoint3D": (
                "Convert TEXT graphics to a *-TextPoint3D layer (TextPointZ)"
            ),
            "TIN-PolygonZ": (
                "Convert TIN graphics to a *-TIN-PolygonZ layer (3D PolygonZ)"
            ),
            "TIN-PointZ": "Convert TIN graphics to a *-TIN-PointZ layer (3D PointZ)",
            "TIN-Point": (
                "Convert TIN graphics to a *-TIN-Point layer (2D Point + Z)"
            ),
        },
        "logo_tooltip": "Open {url}",
        "input_filter": "Netcad drawing (*.ncz);;All files (*)",
        "select_input": "Select an input NCZ file.",
        "select_output": "Select an output GPKG file.",
        "input_not_found": "The input file was not found:\n{path}",
        "select_layer": "Select at least one layer to convert.",
        "read_failed": "Could not read {name}:\n{error}",
        "unknown_crs": (
            "The drawing coordinate system is unknown. "
            "The NCZ file was not converted."
        ),
        "no_shapes": (
            "No drawable shapes were found in this NCZ file "
            "for the selected layers."
        ),
        "write_failed": "Could not write the GeoPackage file:\n{error}",
        "converted": "Converted {count} features in {layers} layer(s) to {name}.",
        "crs_prompt": (
            "The coordinate system could not be determined from the file.\n"
            "Select the CRS of the drawing:"
        ),
    },
    "tr": {
        "window_title": "NCZ - GPKG Dönüştürücü",
        "heading": "NCZ => GPKG\nDönüştürücü",
        "language": "Dil",
        "input_button": "Girdi NCZ dosyasını seç",
        "input_placeholder": "Girdi NCZ dosyası buraya",
        "output_button": "Çıktı GPKG dosyasını seç",
        "output_placeholder": "Çıktı GPKG dosyası buraya",
        "cancel": "İptal",
        "close": "Kapat",
        "ncz_info": "NCZ bilgisi",
        "info": {
            "version": "NCZ Sürümü",
            "datum": "Datum",
            "ellipsoid": "Elipsoit",
            "projection": "Projeksiyon",
            "central_meridian": "Merkez Boylam",
            "zone_width": "Dilim Genişliği",
            "geographic": "Coğrafi",
            "degree_6": "6 derece",
            "degree_3": "3 derece",
            "unknown": "Bilinmiyor",
        },
        "convert": "Dönüştür",
        "display": "Dönüştür ve Göster",
        "checks": {
            "Point3D": (
                "POINT grafiklerini *-Point3D katmanına dönüştür (PointZ)"
            ),
            "Line3D": (
                "LINE grafiklerini *-Line3D katmanına dönüştür (LineZ)"
            ),
            "Polygon3D": (
                "POLYGON grafiklerini *-Polygon3D katmanına dönüştür (PolygonZ)"
            ),
            "TextPoint3D": (
                "TEXT grafiklerini *-TextPoint3D katmanına dönüştür (TextPointZ)"
            ),
            "TIN-PolygonZ": (
                "TIN grafiklerini *-TIN-PolygonZ katmanına dönüştür "
                "(3D PolygonZ)"
            ),
            "TIN-PointZ": (
                "TIN grafiklerini *-TIN-PointZ katmanına dönüştür (3D PointZ)"
            ),
            "TIN-Point": (
                "TIN grafiklerini *-TIN-Point katmanına dönüştür (2D Point + Z)"
            ),
        },
        "logo_tooltip": "{url} adresini aç",
        "input_filter": "Netcad çizimi (*.ncz);;Tüm dosyalar (*)",
        "select_input": "Bir girdi NCZ dosyası seçin.",
        "select_output": "Bir çıktı GPKG dosyası seçin.",
        "input_not_found": "Girdi dosyası bulunamadı:\n{path}",
        "select_layer": "Dönüştürmek için en az bir katman seçin.",
        "read_failed": "{name} okunamadı:\n{error}",
        "unknown_crs": (
            "Çizimin koordinat sistemi bilinmiyor. "
            "NCZ dosyası dönüştürülmedi."
        ),
        "no_shapes": (
            "Bu NCZ dosyasında seçilen katmanlar için "
            "çizilebilir şekil bulunamadı."
        ),
        "write_failed": "GeoPackage dosyası yazılamadı:\n{error}",
        "converted": (
            "{count} özellik, {layers} katman olarak "
            "{name} dosyasına dönüştürüldü."
        ),
        "crs_prompt": (
            "Koordinat sistemi dosyadan belirlenemedi.\n"
            "Çizimin koordinat sistemini seçin:"
        ),
    },
    "de": {
        "window_title": "NCZ-zu-GPKG-Konverter",
        "heading": "NCZ => GPKG\nKonverter",
        "language": "Sprache",
        "input_button": "Eingabe-NCZ-Datei auswählen",
        "input_placeholder": "Eingabe-NCZ-Datei hier",
        "output_button": "Ausgabe-GPKG-Datei auswählen",
        "output_placeholder": "Ausgabe-GPKG-Datei hier",
        "cancel": "Abbrechen",
        "close": "Schließen",
        "ncz_info": "NCZ-Info",
        "info": {
            "version": "NCZ-Version",
            "datum": "Datum",
            "ellipsoid": "Ellipsoid",
            "projection": "Projektion",
            "central_meridian": "Zentraler Meridian",
            "zone_width": "Zonenbreite",
            "geographic": "Geografisch",
            "degree_6": "6 Grad",
            "degree_3": "3 Grad",
            "unknown": "Unbekannt",
        },
        "convert": "Konvertieren",
        "display": "Konvertieren und Anzeigen",
        "checks": {
            "Point3D": (
                "POINT-Grafiken in eine *-Point3D-Ebene umwandeln (PointZ)"
            ),
            "Line3D": (
                "LINE-Grafiken in eine *-Line3D-Ebene umwandeln (LineZ)"
            ),
            "Polygon3D": (
                "POLYGON-Grafiken in eine *-Polygon3D-Ebene umwandeln (PolygonZ)"
            ),
            "TextPoint3D": (
                "TEXT-Grafiken in eine *-TextPoint3D-Ebene umwandeln "
                "(TextPointZ)"
            ),
            "TIN-PolygonZ": (
                "TIN-Grafiken in eine *-TIN-PolygonZ-Ebene umwandeln "
                "(3D-PolygonZ)"
            ),
            "TIN-PointZ": (
                "TIN-Grafiken in eine *-TIN-PointZ-Ebene umwandeln (3D-PointZ)"
            ),
            "TIN-Point": (
                "TIN-Grafiken in eine *-TIN-Point-Ebene umwandeln "
                "(2D-Point + Z)"
            ),
        },
        "logo_tooltip": "{url} öffnen",
        "input_filter": "Netcad-Zeichnung (*.ncz);;Alle Dateien (*)",
        "select_input": "Wählen Sie eine Eingabe-NCZ-Datei aus.",
        "select_output": "Wählen Sie eine Ausgabe-GPKG-Datei aus.",
        "input_not_found": "Die Eingabedatei wurde nicht gefunden:\n{path}",
        "select_layer": "Wählen Sie mindestens eine Ebene zum Konvertieren aus.",
        "read_failed": "{name} konnte nicht gelesen werden:\n{error}",
        "unknown_crs": (
            "Das Koordinatensystem der Zeichnung ist unbekannt. "
            "Die NCZ-Datei wurde nicht konvertiert."
        ),
        "no_shapes": (
            "In dieser NCZ-Datei wurden für die ausgewählten Ebenen "
            "keine darstellbaren Formen gefunden."
        ),
        "write_failed": "Die GeoPackage-Datei konnte nicht geschrieben werden:\n{error}",
        "converted": "{count} Objekte in {layers} Ebene(n) nach {name} konvertiert.",
        "crs_prompt": (
            "Das Koordinatensystem konnte nicht aus der Datei ermittelt werden.\n"
            "Wählen Sie das Koordinatensystem der Zeichnung aus:"
        ),
    },
    "ru": {
        "window_title": "Конвертер NCZ в GPKG",
        "heading": "NCZ => GPKG\nКонвертер",
        "language": "Язык",
        "input_button": "Выбрать входной файл NCZ",
        "input_placeholder": "Входной файл NCZ",
        "output_button": "Выбрать выходной файл GPKG",
        "output_placeholder": "Выходной файл GPKG",
        "cancel": "Отмена",
        "close": "Закрыть",
        "ncz_info": "О NCZ",
        "info": {
            "version": "Версия NCZ",
            "datum": "Датум",
            "ellipsoid": "Эллипсоид",
            "projection": "Проекция",
            "central_meridian": "Центральный меридиан",
            "zone_width": "Ширина зоны",
            "geographic": "Географическая",
            "degree_6": "6 градусов",
            "degree_3": "3 градуса",
            "unknown": "Неизвестно",
        },
        "convert": "Создать GPKG",
        "display": "Создать и показать",
        "checks": {
            "Point3D": (
                "Преобразовать графику POINT в слой *-Point3D (PointZ)"
            ),
            "Line3D": (
                "Преобразовать графику LINE в слой *-Line3D (LineZ)"
            ),
            "Polygon3D": (
                "Преобразовать графику POLYGON в слой *-Polygon3D (PolygonZ)"
            ),
            "TextPoint3D": (
                "Преобразовать графику TEXT в слой *-TextPoint3D "
                "(TextPointZ)"
            ),
            "TIN-PolygonZ": (
                "Преобразовать графику TIN в слой *-TIN-PolygonZ (3D PolygonZ)"
            ),
            "TIN-PointZ": (
                "Преобразовать графику TIN в слой *-TIN-PointZ (3D PointZ)"
            ),
            "TIN-Point": (
                "Преобразовать графику TIN в слой *-TIN-Point (2D Point + Z)"
            ),
        },
        "logo_tooltip": "Открыть {url}",
        "input_filter": "Чертеж Netcad (*.ncz);;Все файлы (*)",
        "select_input": "Выберите входной файл NCZ.",
        "select_output": "Выберите выходной файл GPKG.",
        "input_not_found": "Входной файл не найден:\n{path}",
        "select_layer": "Выберите хотя бы один слой для преобразования.",
        "read_failed": "Не удалось прочитать {name}:\n{error}",
        "unknown_crs": (
            "Система координат чертежа неизвестна. "
            "Файл NCZ не преобразован."
        ),
        "no_shapes": (
            "В этом файле NCZ не найдено объектов "
            "для выбранных слоев."
        ),
        "write_failed": "Не удалось записать файл GeoPackage:\n{error}",
        "converted": (
            "Преобразовано объектов: {count}, слоев: {layers}, "
            "в файл {name}."
        ),
        "crs_prompt": (
            "Систему координат не удалось определить из файла.\n"
            "Выберите систему координат чертежа:"
        ),
    },
    "ja": {
        "window_title": "NCZ to GPKG コンバーター",
        "heading": "NCZ => GPKG\nコンバーター",
        "language": "言語",
        "input_button": "入力 NCZ ファイルを選択",
        "input_placeholder": "入力 NCZ ファイル",
        "output_button": "出力 GPKG ファイルを選択",
        "output_placeholder": "出力 GPKG ファイル",
        "cancel": "キャンセル",
        "close": "閉じる",
        "ncz_info": "NCZ 情報",
        "info": {
            "version": "NCZ バージョン",
            "datum": "測地系",
            "ellipsoid": "楕円体",
            "projection": "投影法",
            "central_meridian": "中央経線",
            "zone_width": "ゾーン幅",
            "geographic": "地理座標",
            "degree_6": "6 度",
            "degree_3": "3 度",
            "unknown": "不明",
        },
        "convert": "変換",
        "display": "変換して表示",
        "checks": {
            "Point3D": (
                "POINT グラフィックを *-Point3D レイヤーに変換（PointZ）"
            ),
            "Line3D": (
                "LINE グラフィックを *-Line3D レイヤーに変換（LineZ）"
            ),
            "Polygon3D": (
                "POLYGON グラフィックを *-Polygon3D レイヤーに変換（PolygonZ）"
            ),
            "TextPoint3D": (
                "TEXT グラフィックを *-TextPoint3D レイヤーに変換（TextPointZ）"
            ),
            "TIN-PolygonZ": (
                "TIN グラフィックを *-TIN-PolygonZ レイヤーに変換（3D PolygonZ）"
            ),
            "TIN-PointZ": (
                "TIN グラフィックを *-TIN-PointZ レイヤーに変換（3D PointZ）"
            ),
            "TIN-Point": (
                "TIN グラフィックを *-TIN-Point レイヤーに変換（2D Point + Z）"
            ),
        },
        "logo_tooltip": "{url} を開く",
        "input_filter": "Netcad 図面 (*.ncz);;すべてのファイル (*)",
        "select_input": "入力 NCZ ファイルを選択してください。",
        "select_output": "出力 GPKG ファイルを選択してください。",
        "input_not_found": "入力ファイルが見つかりません:\n{path}",
        "select_layer": "変換するレイヤーを 1 つ以上選択してください。",
        "read_failed": "{name} を読み込めませんでした:\n{error}",
        "unknown_crs": (
            "図面の座標系が不明です。NCZ ファイルは変換されませんでした。"
        ),
        "no_shapes": (
            "この NCZ ファイルには、選択したレイヤーで"
            "描画できる図形がありません。"
        ),
        "write_failed": "GeoPackage ファイルを書き込めませんでした:\n{error}",
        "converted": (
            "{count} 個のフィーチャを {layers} 個のレイヤーとして "
            "{name} に変換しました。"
        ),
        "crs_prompt": (
            "ファイルから座標系を特定できませんでした。\n"
            "図面の座標系を選択してください:"
        ),
    },
    "ar": {
        "window_title": "محول NCZ إلى GPKG",
        "heading": "NCZ => GPKG\nالمحوّل",
        "language": "اللغة",
        "input_button": "اختر ملف NCZ للإدخال",
        "input_placeholder": "ملف NCZ للإدخال",
        "output_button": "اختر ملف GPKG للإخراج",
        "output_placeholder": "ملف GPKG للإخراج",
        "cancel": "إلغاء",
        "close": "إغلاق",
        "ncz_info": "معلومات NCZ",
        "info": {
            "version": "إصدار NCZ",
            "datum": "المرجع الجيوديسي",
            "ellipsoid": "المجسم الإهليلجي",
            "projection": "الإسقاط",
            "central_meridian": "خط الطول المركزي",
            "zone_width": "عرض النطاق",
            "geographic": "جغرافي",
            "degree_6": "6 درجات",
            "degree_3": "3 درجات",
            "unknown": "غير معروف",
        },
        "convert": "تحويل",
        "display": "تحويل وعرض",
        "checks": {
            "Point3D": "تحويل رسومات POINT إلى طبقة *-Point3D (PointZ)",
            "Line3D": "تحويل رسومات LINE إلى طبقة *-Line3D (LineZ)",
            "Polygon3D": (
                "تحويل رسومات POLYGON إلى طبقة *-Polygon3D (PolygonZ)"
            ),
            "TextPoint3D": (
                "تحويل رسومات TEXT إلى طبقة *-TextPoint3D (TextPointZ)"
            ),
            "TIN-PolygonZ": (
                "تحويل رسومات TIN إلى طبقة *-TIN-PolygonZ (3D PolygonZ)"
            ),
            "TIN-PointZ": (
                "تحويل رسومات TIN إلى طبقة *-TIN-PointZ (3D PointZ)"
            ),
            "TIN-Point": (
                "تحويل رسومات TIN إلى طبقة *-TIN-Point (2D Point + Z)"
            ),
        },
        "logo_tooltip": "فتح {url}",
        "input_filter": "رسم Netcad (*.ncz);;كل الملفات (*)",
        "select_input": "اختر ملف NCZ للإدخال.",
        "select_output": "اختر ملف GPKG للإخراج.",
        "input_not_found": "لم يتم العثور على ملف الإدخال:\n{path}",
        "select_layer": "اختر طبقة واحدة على الأقل للتحويل.",
        "read_failed": "تعذرت قراءة {name}:\n{error}",
        "unknown_crs": (
            "نظام إحداثيات الرسم غير معروف. لم يتم تحويل ملف NCZ."
        ),
        "no_shapes": (
            "لم يتم العثور على أشكال قابلة للرسم في ملف NCZ هذا "
            "للطبقات المحددة."
        ),
        "write_failed": "تعذرت كتابة ملف GeoPackage:\n{error}",
        "converted": (
            "تم تحويل {count} معلمًا في {layers} طبقة إلى {name}."
        ),
        "crs_prompt": (
            "تعذر تحديد نظام الإحداثيات من الملف.\n"
            "اختر نظام إحداثيات الرسم:"
        ),
    },
}

STYLE_SHEET = """
QDialog {
    background-color: #fdf98b;
    border: 4px solid #7b0c0c;
}
QLabel#title {
    color: #7b0c0c;
    font-size: 30px;
    font-weight: bold;
}
QLabel#subtitle {
    color: #7b0c0c;
    font-size: 17px;
    font-weight: bold;
}
QLabel#languageLabel {
    color: #7b0c0c;
    font-size: 13px;
    font-weight: bold;
}
QComboBox {
    background-color: white;
    color: #222222;
    border: 1px solid #6f6f6f;
    padding: 3px 6px;
    font-size: 13px;
}
QPushButton {
    background-color: #7b0c0c;
    color: white;
    font-size: 16px;
    font-weight: bold;
    border: none;
    border-radius: 12px;
    padding: 12px 26px;
}
QPushButton:hover {
    background-color: #5f0808;
}
QPushButton:pressed {
    background-color: #4a0606;
}
QLineEdit {
    background-color: white;
    color: #222222;
    border: 1px solid #6f6f6f;
    padding: 5px 6px;
    font-size: 13px;
}
QCheckBox {
    color: #7b0c0c;
    font-size: 14px;
    font-weight: bold;
    spacing: 14px;
    padding: 4px 0px;
}
QCheckBox::indicator {
    width: 22px;
    height: 22px;
    background-color: white;
    border: 2px solid #c9c9c9;
    border-radius: 3px;
}
QCheckBox::indicator:checked {
    background-color: #7b0c0c;
    border: 2px solid #7b0c0c;
}
"""


class _ClickableLabel(QLabel):
    """Label that sends clicked when the user releases the left mouse button."""

    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class NczConvertDialog(QDialog):
    """Convert an NCZ file into a GeoPackage with the selected layers."""

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self._texts = TRANSLATIONS["en"]
        self.setWindowTitle(DIALOG_TITLE)
        self.setStyleSheet(STYLE_SHEET)

        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        layout.setContentsMargins(40, 28, 40, 28)
        layout.setSpacing(10)

        # The side columns have the same width, so the titles stay centered.
        header = QGridLayout()
        header.setHorizontalSpacing(12)
        header.setVerticalSpacing(0)

        self.language_label = QLabel()
        self.language_label.setObjectName("languageLabel")
        self.language_combo = QComboBox()
        for code, name in LANGUAGES:
            self.language_combo.addItem(name, code)
        language_row = QHBoxLayout()
        language_row.setSpacing(6)
        language_row.addWidget(self.language_label)
        language_row.addWidget(self.language_combo)
        language_row.addStretch(1)

        titles = QVBoxLayout()
        self.title_label = QLabel()
        self.title_label.setObjectName("title")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titles.addWidget(self.title_label)

        subtitle = QLabel("PAK-BİLİŞİM®")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titles.addWidget(subtitle)

        self.logo_label = _ClickableLabel()
        logo_path = os.path.join(os.path.dirname(__file__), "logo.jpg")
        self.logo_label.setPixmap(
            QPixmap(logo_path).scaled(
                LOGO_SIZE,
                LOGO_SIZE,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.logo_label.setAccessibleName("PAK-BİLİŞİM logo")
        self.logo_label.clicked.connect(self._open_website)

        header.addLayout(
            language_row,
            0,
            0,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
        )
        header.addLayout(titles, 0, 1)
        header.addWidget(
            self.logo_label,
            0,
            2,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
        )
        header.setColumnMinimumWidth(0, HEADER_SIDE_WIDTH)
        header.setColumnMinimumWidth(2, HEADER_SIDE_WIDTH)
        header.setColumnStretch(1, 1)
        layout.addLayout(header)
        layout.addSpacing(12)

        self.input_button = QPushButton()
        self.input_button.clicked.connect(self._select_input)
        layout.addWidget(self.input_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.input_edit = QLineEdit()
        layout.addWidget(self.input_edit)
        layout.addSpacing(8)

        self.output_button = QPushButton()
        self.output_button.clicked.connect(self._select_output)
        layout.addWidget(self.output_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.output_edit = QLineEdit()
        layout.addWidget(self.output_edit)
        layout.addSpacing(10)

        self.checks = {}
        for key in CATEGORY_KEYS:
            check = QCheckBox()
            self.checks[key] = check
            layout.addWidget(check)
        layout.addSpacing(12)

        buttons = QHBoxLayout()
        buttons.setSpacing(16)
        self.cancel_button = QPushButton()
        self.cancel_button.clicked.connect(self.reject)
        self.ncz_info_button = QPushButton()
        self.ncz_info_button.clicked.connect(self._show_ncz_info)
        self.convert_button = QPushButton()
        self.convert_button.clicked.connect(lambda: self._convert(False))
        self.display_button = QPushButton()
        self.display_button.clicked.connect(lambda: self._convert(True))
        for button in (
            self.cancel_button,
            self.ncz_info_button,
            self.convert_button,
            self.display_button,
        ):
            button.setMinimumHeight(50)
            buttons.addWidget(button)
        layout.addLayout(buttons)

        language = QgsSettings().value(LANGUAGE_SETTINGS_KEY, "en")
        if language not in TRANSLATIONS:
            language = "en"
        self.language_combo.setCurrentIndex(self.language_combo.findData(language))
        self.language_combo.currentIndexChanged.connect(self._language_changed)
        self._set_language(language)

    def _language_changed(self):
        language = self.language_combo.currentData()
        QgsSettings().setValue(LANGUAGE_SETTINGS_KEY, language)
        self._set_language(language)

    def _set_language(self, code):
        texts = TRANSLATIONS.get(code, TRANSLATIONS["en"])
        self._texts = texts
        self.setWindowTitle(texts["window_title"])
        self.title_label.setText(texts["heading"])
        self.language_label.setText(texts["language"])
        self.logo_label.setToolTip(texts["logo_tooltip"].format(url=WEBSITE_URL))
        self.input_button.setText(texts["input_button"])
        self.input_edit.setPlaceholderText(texts["input_placeholder"])
        self.output_button.setText(texts["output_button"])
        self.output_edit.setPlaceholderText(texts["output_placeholder"])
        for key, check in self.checks.items():
            check.setText(texts["checks"][key])
        self.cancel_button.setText(texts["cancel"])
        self.ncz_info_button.setText(texts["ncz_info"])
        self.convert_button.setText(texts["convert"])
        self.display_button.setText(texts["display"])

    def _show_ncz_info(self):
        texts = self._texts
        input_path = self.input_edit.text().strip()
        if not input_path:
            self._warn(texts["select_input"])
            return
        if not os.path.isfile(input_path):
            self._warn(texts["input_not_found"].format(path=input_path))
            return
        try:
            parsed, epsg, _stem = load_source(input_path)
        except Exception as exc:  # show the failure to the user
            self._critical(
                texts["read_failed"].format(
                    name=os.path.basename(input_path), error=exc
                )
            )
            return
        info = QDialog(self)
        info.setWindowTitle(texts["ncz_info"])
        info.setStyleSheet(STYLE_SHEET)
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(28, 22, 28, 22)
        info_layout.setSpacing(8)
        for line in ncz_info_lines(parsed, epsg, texts["info"]):
            label = QLabel(line)
            label.setObjectName("subtitle")
            info_layout.addWidget(label)
        close_button = QPushButton(texts["close"])
        close_button.clicked.connect(info.accept)
        info_layout.addWidget(close_button, 0, Qt.AlignmentFlag.AlignRight)
        info.exec()

    def _open_website(self):
        QDesktopServices.openUrl(QUrl(WEBSITE_URL))

    def _select_input(self):
        texts = self._texts
        start = self.input_edit.text().strip()
        path, _ = QFileDialog.getOpenFileName(
            self,
            texts["input_button"],
            start,
            texts["input_filter"],
        )
        if not path:
            return
        self.input_edit.setText(path)
        if not self.output_edit.text().strip():
            self.output_edit.setText(os.path.splitext(path)[0] + ".gpkg")

    def _select_output(self):
        texts = self._texts
        start = self.output_edit.text().strip() or self.input_edit.text().strip()
        path, _ = QFileDialog.getSaveFileName(
            self,
            texts["output_button"],
            start,
            "GeoPackage (*.gpkg)",
        )
        if not path:
            return
        root, extension = os.path.splitext(path)
        if extension.lower() != ".gpkg":
            path = root + ".gpkg"
        self.output_edit.setText(path)

    def _message(self, text):
        if self.iface is not None:
            self.iface.messageBar().pushMessage(
                self._texts["window_title"],
                text,
                level=Qgis.MessageLevel.Success,
                duration=7,
            )

    def _warn(self, text):
        QMessageBox.warning(self, self._texts["window_title"], text)

    def _critical(self, text):
        QMessageBox.critical(self, self._texts["window_title"], text)

    def _convert(self, display):
        texts = self._texts
        input_path = self.input_edit.text().strip()
        output_path = self.output_edit.text().strip()
        if not input_path:
            self._warn(texts["select_input"])
            return
        if not output_path:
            self._warn(texts["select_output"])
            return
        if not os.path.isfile(input_path):
            self._warn(texts["input_not_found"].format(path=input_path))
            return
        categories = [key for key, check in self.checks.items() if check.isChecked()]
        if not categories:
            self._warn(texts["select_layer"])
            return
        try:
            parsed, epsg, stem = load_source(input_path)
        except Exception as exc:  # show the failure to the user
            self._critical(
                texts["read_failed"].format(
                    name=os.path.basename(input_path), error=exc
                )
            )
            return
        if not epsg:
            epsg = ask_for_crs(self, texts["window_title"], texts["crs_prompt"])
        if not epsg:
            self._warn(texts["unknown_crs"])
            return
        layers, count = build_layers(parsed, epsg, stem, categories)
        if not layers:
            self._warn(texts["no_shapes"])
            return
        error = write_gpkg(layers, output_path)
        if error:
            self._critical(texts["write_failed"].format(error=error))
            return
        if display:
            display_layers = load_gpkg_layers(output_path, layers)
            _group_layers(display_layers, stem)
            _zoom_to_layers(self.iface, display_layers)
        self._message(
            texts["converted"].format(
                count=count,
                layers=len(layers),
                name=os.path.basename(output_path),
            )
        )
        self.accept()
