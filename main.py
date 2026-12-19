"""IronCore World & Vehicle Studio (DS) — точка входа."""
import sys

from core.render.qt_context import ensure_qt_app
from core.i18n import load as load_i18n
from core.domain import (
    texture_presets, sky_presets, surface_fill_presets, map_presets,
)
from ui.main_window import MainWindow


def main() -> int:
    # Загрузка i18n и всех пресетов — до создания окна
    load_i18n("ru")
    texture_presets.load_all()
    sky_presets.load_all()
    surface_fill_presets.load_all()
    map_presets.load_all()

    app = ensure_qt_app()
    app.setStyle("Fusion")
    app.setApplicationName("IronCore World & Vehicle Studio (DS)")
    app.setApplicationDisplayName("IronCore World & Vehicle Studio (DS)")

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
