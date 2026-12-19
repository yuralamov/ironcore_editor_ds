"""Глобальная конфигурация pytest для IronCore Editor.

QT_QPA_PLATFORM=offscreen ДОЛЖНО быть выставлено ДО импорта PySide6,
поэтому оно здесь, а не в core/render/qt_context.py. В GUI-запуске
(main.py) платформа не трогается — используется системная.
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtGui import QImage

from core.render.qt_context import ensure_qt_app
from core.i18n import load as load_i18n
from core.domain import texture_presets, sky_presets, surface_fill_presets, map_presets


@pytest.fixture(scope="session", autouse=True)
def _bootstrap_i18n_and_textures():
    """Загружает русскую локализацию и пресеты текстур для всех тестов."""
    load_i18n("ru")
    texture_presets.load_all()
    sky_presets.load_all()
    surface_fill_presets.load_all()
    map_presets.load_all()
    yield


@pytest.fixture(scope="session", autouse=True)
def _qapplication():
    yield ensure_qt_app()


@pytest.fixture(scope="session")
def read_png_rgba():
    def _read(path: str) -> np.ndarray:
        img = QImage(path).convertToFormat(QImage.Format_RGBA8888)
        assert not img.isNull(), f"PNG не создан/повреждён: {path}"
        h, w = img.height(), img.width()
        return np.frombuffer(img.constBits(), dtype=np.uint8).reshape((h, w, 4)).copy()
    return _read
