# IronCore World Design Studio (ironcore-editor-ds)

Автономный кроссплатформенный редактор карт, биомов и техники для
тактического танкового экшена **[IronCore](https://github.com/yuralamov/ironcore)**.

## Статус (декабрь 2026)

Phase 1–3 + расширения. Ядро, UI, небо, базовая поверхность, пресеты карт,
3D-виды (orbit / commander / gunner), WASD-управление, сохранение черновиков,
контекстные панели инструментов. **229 тестов, все зелёные.**

Phase 4 (техника `.icveh`) — в планах.

## Что это

**Offline Compiler.** Редактор готовит детерминированные данные для
C-сервера и C-клиента IronCore:

- **C-сервер** получает `surface_mask.bin` — O(1) поиск типа грунта и
  препятствий по сетке 8×8.
- **C-клиент** получает `splat_map.png` (весовая маска PBR-слоёв)
  и `tactical_2d.png` (готовая топокарта для планшета и миникарты).

## Что на выходе

```
./data/maps/<map_name>/
├── map.icmap          # паспорт карты v2.0 (все секции)
├── surface_mask.bin   # uint8-маска проходимости (коды 1..9, 16-байт заголовок)
├── splat_map.png      # RGBA-весовая маска PBR-слоёв (1024×1024, non-premultiplied)
├── tactical_2d.png    # топографический планшет (2048×2048)
└── env_objects.json   # (опционально) локальный каталог карты: уникальные объекты / override
```

**Базовый справочник** `assets/specs/env_objects.json` — **источник правды в
C-проекте** (`IronCore/assets/specs/`). В редакторе — копия
`data/assets/specs/env_objects.json`, синхронизируется вручную (см.
`doc/10_ENV_OBJECTS_SPEC.md`).

## Установка

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Требования: Python 3.10+, OpenGL 3.3+ для 3D-вьюпорта.

## Запуск

```bash
python3 main.py
```

## Быстрый старт

1. **Запуск:** `python3 main.py`
2. **Импорт из OSM:** кнопка «Импорт из OSM» → координаты → имя. Прогресс-бар показывает этапы (DEM → OSM → парсинг → готово).
3. **Или с нуля:** «3.1 Поверхность» → «Залить всю карту», потом кисти.
4. **Пресет карты:** combo «Пресет карты» → 18 вариантов (сезон/время/погода/ветер).
5. **Экспорт:** кнопка «Экспорт в IronCore» → `./data/maps/<имя>/`.

## Возможности

**2D-планшет:** 8 инструментов (выделение, кисть рельефа, кисть текстуры,
дорога-линия, зона-прямоугольник, лес-круг, здание, тактический знак).
Undo/redo через Command pattern, один stroke = одна команда.

**3D-вьюпорт:** небо (панорама 2:1), рельеф с PBR-текстурами (albedo + normal),
вода с глубиной, деревья (`.glb` из Blender), здания. Смена текстуры —
в реальном времени. Три вида камеры (`orbit` / `commander` / `gunner`),
WASD-движение, стрелки — поворот.

**Импорт OSM+DEM:** реальные локации с OpenStreetMap + SRTM 90m. Реки,
дороги, здания, леса. Анонимизация координат. Прогресс-бар по этапам.

**Текстурные комплекты:** `data/assets/textures/<tool>/<bundle>/` — кисть
выбирает комплект. См. `doc/08_TEXTURE_BUNDLES.md`.

**Небо:** `data/assets/sky/<bundle>/panorama.png` (equirectangular 2:1).
Combo в панели META. Сохраняется в `map.icmap` (`sky_asset`).

**Базовая поверхность:** «залить всю карту» одним материалом. Слой
`BASE_SURFACE` — самый нижний. Управляется `base_surface_type` +
`base_bundle_key`. Undo — `Ctrl+Z`.

**Черновик:** `.icdraft` (JSON) в `data/drafts/`. Файл → Сохранить черновик
(`Ctrl+D`), Открыть черновик (`Ctrl+Shift+O`). Сохраняет карту + UI-состояние.
Undo-история не сохраняется.

**Пресеты карт:** 18 штук в `data/presets/map_presets.json`.

**Локализация:** RU + EN через `core/i18n/`.

## Документация

- [doc/01_SPECIFICATION.md](doc/01_SPECIFICATION.md — формат Map Bundle (v2.0)
- [doc/02_ARCHITECTURE_AND_PIPELINE.md](doc/02_ARCHITECTURE_AND_PIPELINE.md) — границы Python/C, пайплайн
- [doc/03_FUTURE_CONTRACTS.md](doc/03_FUTURE_CONTRACTS.md) — техника `.icveh`, LOD, PBR
- [doc/04_BLENDER_TEMPLATES.md](doc/04_BLENDER_TEMPLATES.md) — конвенции Blender
- [doc/05_USER_GUIDE.md](doc/05_USER_GUIDE.md) — пошаговый туториал
- [doc/06_HOTKEYS.md](doc/06_HOTKEYS.md) — горячие клавиши
- [doc/07_TROUBLESHOOTING.md](doc/07_TROUBLESHOOTING.md) — решение проблем
- [doc/08_TEXTURE_BUNDLES.md](doc/08_TEXTURE_BUNDLES.md) — как добавить комплект текстур
- [doc/09_BLENDER_BASICS.md](doc/09_BLENDER_BASICS.md) — Blender для новичков
- [doc/10_ENV_OBJECTS_SPEC.md](doc/10_ENV_OBJECTS_SPEC.md) — спецификация `env_objects.json`
- [doc/11_VEHICLE_MODEL_SPEC.md](doc/11_VEHICLE_MODEL_SPEC.md) — ТЗ для модели танка

## Лицензия

GPLv3. См. `LICENSE`.
