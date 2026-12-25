# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 Dr. Hayati TASTAN, PAK-BİLİŞİM
# This program is free software, licensed under the GNU General Public License v2.0 or later. See the LICENSE file.
"""QGIS plugin entry point for NCZ to GPKG."""


def classFactory(iface):
    from .plugin import NczToGpkgPlugin

    return NczToGpkgPlugin(iface)
