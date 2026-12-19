# 09. Blender для новичков

## Установка

- **Blender 4.x** — blender.org/download.
- На Linux: `snap install blender --classic`.
- Аддоны не нужны — `glTF 2.0` встроен.

## Первая модель: сосна

Планируется подробная инструкция:
1. Ствол-цилиндр.
2. Крона из скрещённых плоскостей.
3. PBR-материал (albedo + normal + alpha clip).
4. Экспорт в `data/assets/models/env/pine_tree_lod0.glb`.

## Конвенции имён

- `<id>_lod0.glb` — основная модель.
- `<id>_lod1.glb` — LOD для дистанции >300 м.
- `<id>_ruins.glb` — разрушенная версия.

## Куда класть

- Окружение: `data/assets/models/env/`
- Техника: `data/assets/models/vehicles/` (Phase 4).
- Текстуры: `data/assets/textures/<id>/` (`albedo.png`, `normal.png`,
  `roughness.png`, `metallic.png`, `ao.png`).

## Экспорт

`File` → `Export` → `glTF 2.0 (.glb)`:
- `Selected Objects` ✅
- `Apply Modifiers` ✅
- `Materials` → `Export` (текстуры рядом, не внутри).

## Что дальше

Полная документация — `doc/04_BLENDER_TEMPLATES.md` (Phase 4).
