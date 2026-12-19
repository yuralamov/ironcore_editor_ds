# 07. Решение проблем

## Окно редактора не открывается

**Симптом:** `python3 main.py` завершается, окно не появляется.

**Причина 1:** `QT_QPA_PLATFORM=offscreen`.

```bash
echo $QT_QPA_PLATFORM
unset QT_QPA_PLATFORM
python3 main.py
```

**Причина 2:** нет OpenGL 3.3+. `glxinfo | grep "OpenGL version"`.
Программный рендер: `LIBGL_ALWAYS_SOFTWARE=1 python3 main.py`.

## 3D-вкладка показывает «3D недоступно»

**Причина:** шейдеры не скомпилировались (GL < 3.3, старый драйвер).

```bash
python3 -c "from OpenGL import GL; print(GL.glGetString(GL.GL_VERSION))"
```

Должно быть 3.3+. Иначе — обновите драйвер.

## Overpass недоступен

**Симптом:** `RuntimeError: All Overpass mirrors failed`.

**Решение:**
- прокси (`proxychains4 python3 main.py`);
- подождать (rate-limit);
- `--offline` в CLI (процедурный DEM).

## DEM вернул fallback

**Симптом:** в логе `DEM: fallback (процедурный)`.

**Причина:** SRTM 90m не покрывает широты > 60° или оба сервиса недоступны.

## Река «рваная» или исчезла

**Симптом:** на 3D-вьюпорте вода прерывается «островами».

**Причина:** старый `TerrainBrush` давал край кисти `z=0`. **Исправлено:**
RIVER — край −1.3, центр −3.0; FORD — край −0.15, центр −1.0.

## `.icmap` не загружается

1. **Файл повреждён:** `head -20 data/maps/<name>/map.icmap`.
2. **`format_version=1`:** загрузится, но при экспорте станет `2`.
3. **HEIGHTMAP shape:** предупреждение в stderr, heightmap сбросится.

## Экспорт: `format_version=1` в файле

**Причина:** была ошибка `map_obj.format_version or ICMAP_FORMAT_VERSION`.
**Исправлено:** writer всегда пишет `ICMAP_FORMAT_VERSION = 2`.

Проверьте: `grep "format_version" data/maps/<name>/map.icmap` → должно `2`.

## Экспорт: 12 байт в surface_mask.bin вместо 16

**Причина:** старая `save_surface_mask_bin` без `step_mm`.
**Исправлено:** заголовок 16 байт (`ICSM + cols + rows + step_mm`).

```bash
python3 -c "
import struct
with open('data/maps/<name>/surface_mask.bin','rb') as f:
    h = f.read(16)
print(struct.unpack('<4sIII', h))
"
```

## Экспорт: `pine_forest` в [VEGETATION]

**Причина:** старый `_forest_zone` возвращал `pine_forest`.
**Исправлено:** `_forest_zones` → `pine_tree_thick` + FNV-1a seed.
Legacy мэппинг в `icmap_writer._LEGACY_VEGETATION_ASSET`.

## Экспорт: `factory_hangar` нет в env_objects.json

**Причина:** отсутствовал в базовом справочнике.
**Исправлено:** добавлен в `data/assets/specs/env_objects.json`
(BUILDING, metal, 600 hp, 120 armor).

## Кисть «не работает»

1. **Spacing:** движение < 2 м пропускает. Двигайте плавнее.
2. **Сила = 0:** проверьте спиннер.
3. **Неверный слой:** «2. Слои карты» → «Рельеф и водоёмы».

## Значков танков (SPAWN) нет на tactical_2d.png

**Это правильно.** Спавны — якорные точки для C-сервера (он выбирает
безопасную точку в BASE). C-клиент рисует динамику сам.

## Поле в инспекторе не выделяется при клике

**Причина:** старая версия `SelectAllDoubleSpinBox` без `mousePressEvent`.
**Исправлено:** `ui/widgets.py` — `QTimer.singleShot(0, self.selectAll)` в
`focusInEvent` + `mousePressEvent`.

## Ctrl+Z не откатывает, через меню — работает

**Причина:** тройная регистрация Ctrl+Z (QShortcut в двух местах + QAction).
**Исправлено:** оставлен только `QAction` в меню «Правка».

## После Enter в инспекторе выделяются все поля ниже

**Причина:** `_populate` делал `setEnabled(False)` на все поля → Qt терял
фокус → `focusInEvent` → `selectAll`.
**Исправлено:** per-field `setEnabled` через set `enabled`.

## Общая диагностика

```bash
pytest tests/ -v
python3 scripts/run_import_export.py --lat 54.865 --lon 24.065 --name Diagnostic
python3 scripts/debug_splat.py data/maps/Diagnostic/splat_map.png
```
