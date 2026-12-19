"""Единая точка инициализации QApplication для GUI и headless-рендера.

ВАЖНО: этот модуль НЕ выставляет QT_QPA_PLATFORM. Платформа — ответственность
вызывающего:
  * GUI-запуск (main.py) — системная по умолчанию (xcb/wayland);
  * тесты — tests/conftest.py ставит "offscreen" ДО импорта этого модуля;
  * headless CLI — сам скрипт выставляет "offscreen" в os.environ.

Иначе тесты/CI тянут GUI в offscreen и главное окно никогда не откроется.
"""
from PySide6.QtWidgets import QApplication

_app = None


def ensure_qt_app() -> QApplication:
    """Возвращает (создавая при необходимости) единственный QApplication.

    Идемпотентна: повторные вызовы безопасны.
    """
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app
