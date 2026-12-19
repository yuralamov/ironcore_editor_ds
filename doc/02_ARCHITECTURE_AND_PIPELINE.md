# 02. Архитектура и пайплайн

## 1. Offline Compiler (Python) vs Runtime Engine (Pure C)

* **`ironcore_editor_ds`**: геодезия, редактирование, компиляция пакета.
* **`IronCore` (C)**: сервер (O(1) по маске, `8x8` сектора) и клиент (рендер).

## 2. Границы ответственности

| Модуль | Делает | Не делает |
|---|---|---|
| `core/domain` | модели данных, конверсии, константы, пресеты | I/O, рендер, Qt |
| `core/terrain` | кисти, сглаживание, изогипсы | знание о exporters |
| `core/exporters` | запись/чтение icmap/bin | рендер PNG |
| `core/render` | PNG-рендер (Qt) | запись icmap |
| `core/pipeline` | оркестрация шагов, единый источник правды | бизнес-логика |
| `ui/*` | Qt-виджеты, инструменты | экспорт напрямую |

## 3. Единый источник правды (критично)

`map_compiler.compile_map_bundle`:
1. `smoothed_hm = smooth_shorelines(map_obj.heightmap)` — **один раз**.
2. `build_surface_mask(map_obj, smoothed_hm)` — **не** `map_obj.heightmap`.
3. Все производные (icmap, splat, tactical) — из одного `smoothed_hm`.

## 4. Кисти (локальный bbox)

`BrushContext` — кэш `meshgrid`, создаётся при смене карты.
`TerrainBrush.apply_at` — по локальному bbox (radius+pad). `strength_per_sec × dt`,
`spacing_m` отсекает шумные применения.

## 5. Сезонность

`smooth_shorelines` сезонно-нейтрален. `create_winter_frozen_clone`
не мутирует heightmap: зимний режим определяется `season` в маске
(`z<0 → ICE=9`), PNG (лёд), 3D-шейдере.

## 6. Инъекция рендереров

`compile_map_bundle(renderers=None)`:
- `None` — автопоиск `core.render.*`;
- `{}` — пропустить PNG (тесты), с `RuntimeWarning`;
- `dict` — явные callables.

## 7. Undo (Command pattern)

`PaintHeightmapCommand(bbox, before, after)`, `AddObjectCommand`,
`RemoveObjectCommand`, `MoveObjectCommand`, `ReplaceBaseSurfaceCommand`.
Один stroke = одна команда. `UndoStack.push_applied` — для команд,
применённых в процессе stroke (без повторного `apply()`).

## 8. Тестовая среда (PySide6)

`core/render/*` использует `QPainter + QFont` → требует живого QApplication
(иначе `qt_assert → SIGABRT`).

`tests/conftest.py`:
- ставит `QT_QPA_PLATFORM=offscreen` до импорта PySide6;
- создаёт QApplication один раз (session-scoped autouse).

## 9. Платформы Qt: GUI vs headless

| Контекст | `QT_QPA_PLATFORM` | Кто выставляет |
|---|---|---|
| GUI (`python3 main.py`) | системная | никто (дефолт Qt) |
| pytest | `offscreen` | `tests/conftest.py` |
| Headless CLI | `offscreen` | сам скрипт |

`core/render/qt_context.ensure_qt_app()` **не выставляет** `QT_QPA_PLATFORM`
— ответственность вызывающего.

## 10. Локализация (i18n)

`core/i18n/{ru,en}.json` — плоские key-value. `load(lang)` обновляет
`_translations` **in-place** (`clear()` + `update()`), не пересоздаёт dict
(иначе внешние ссылки теряются).

`main.py` вызывает `load_i18n("ru")`. `tests/conftest.py` — тоже.

## 11. Текстурные комплекты (texture bundles)

`data/assets/textures/<tool_dir>/` — один каталог = один инструмент = один
`surface_type`. Внутри — `preset.json` + подпапки-комплекты.
`core/domain/texture_presets.py`:
`load_all()`, `list_bundles(surface_type)`, `get_bundle(st, folder)`,
`first_bundle(st)`.
Fallback: комплект с `albedo.png` без записи в `items` → `display_name` =
имя каталога. Каталоги `_*` игнорируются.

## 12. 3D-вьюпорт

Скайбокс (сфера R=5000, `SKY_FRAG`, без мипмапов — иначе шов размывается).
Трава — PBR albedo + normal (`TERRAIN_FRAG`), `uTileSize` uniform.
Fallback: bundle нет → плоский цвет. `CompiledProgram` кэширует
glGetUniformLocation. `try/except` при компиляции → fallback-рендер.

## 13. Небо (sky_presets)

`data/assets/sky/<bundle>/panorama.png` — equirectangular 2:1.
`core/domain/sky_presets.py` — `load_all`, `list_bundles`, `get_bundle`,
`first_bundle`. `MapViewport3D.set_active_sky(key)`. В `[META]` → `sky_asset`.
Требование: 2:1 (2048×1024), 8-bit RGB. `.hdr` → ffmpeg → PNG.

## 14. Базовая поверхность и инструмент «Поверхность»

- `base_surface_type` (1..9) + `base_bundle_key` (surface_fill или texture_presets).
- Слой `BASE_SURFACE` — первым в `ALL_LAYERS`. Гипсометрия при включённой
  базе — `land_alpha=180` (база просвечивает).
- `ReplaceBaseSurfaceCommand`: сохраняет старое (`base_*`, `surfaces`), ставит
  новое, `surfaces = []`.
- `data/assets/textures/surface_fill/preset.json`: `items{key: {bundle_path,
  surface_type, tile_size_m, url}}`. `bundle_path` — относительно
  `data/assets/textures/`. Fallback: нет `albedo.png` → пропускается.

## 15. Кастомные виджеты (`ui/widgets.py`)

`SelectAllDoubleSpinBox` / `SelectAllSpinBox` — при фокусе и клике мышью
выделяют всё число. `QTimer.singleShot(0, self.selectAll)` в `focusInEvent`
и `mousePressEvent` — `selectAll` после внутренней обработки Qt.

**Важно для `inspector_panel._populate`:** per-field `setEnabled` через set
`enabled` (не blanket-disable — Qt теряет фокус, каскад `focusInEvent` →
`selectAll` визуально выделяет все поля).

## 16. Гарантии экспорта

`core/exporters/icmap_writer.format_icmap` **всегда** пишет актуальные
`format_version=2`, все v2-секции и поля. Регрессия:
`tests/test_v1_load_export_v2.py`.

- `surface_mask.bin` — заголовок 16 байт (ICSM + cols + rows + step_mm).
- `[VEGETATION]` — реальный `asset_id` + ненулевой `seed` (FNV-1a).
- `[OBSTACLES]` — 13 колонок.

## 17. Двухуровневый `env_objects.json`

**Источник правды — C-проект** (`IronCore/assets/specs/env_objects.json`).
Копия в редакторе — `data/assets/specs/env_objects.json`. Редактируется
в C-проекте, копируется в редактор.

**Локальный per-map файл** `assets/maps/<name>/env_objects.json` —
опционально. Загружается поверх базового, поддерживает `inherits_from`
от базовых объектов и переопределение параметров. Глубина наследования
проверяется на отсутствие циклов.

Базовый файл — self-contained (без `inherits_from` внутри).

См. `doc/10_ENV_OBJECTS_SPEC.md`.
