# 04. Конвенции Blender-шаблонов

## 1. Имена узлов (не переименовывать)

**Техника:**
- Меши: `hull`, `turret`, `gun_barrel`, `tracks` (или `wheels`).
- Empty: `turret_pivot`, `gun_trunnion`, `muzzle_point`,
  `gunner_sight_pos`, `commander_hatch_pos`, `smoke_launchers`.

**Окружение:**
- `<id>_lod0`, `<id>_lod1`, `<id>_ruins` — раздельные `.glb`.
- Внутри `_lod0`: `main` (основная геометрия), `detail` (опционально).

## 2. Текстуры

Один материал на объект. PBR: `albedo.png`, `normal.png`, `roughness.png`,
`metallic.png`, `ao.png` (1024×1024). `detail_normal.png` — микрорельеф.

## 3. Экспорт

- glTF 2.0 (`*.glb`).
- `Selected Objects`, `Apply Modifiers`.
- Up-axis: Y (стандарт glTF).
- Текстуры — рядом в `assets/textures/<id>/`, не внутри `.glb`.

## 4. Шаблоны (Phase 4)

Генерируются скриптами `templates/blender/scripts/gen_*.py` (`bpy`):
- `gen_vehicle_template.py` — иерархия Empty-узлов.
- `gen_env_template.py` — LOD-иерархия.

Моделлер не переименовывает узлы в шаблоне.

## 5. Что даёт конвенция

- C-клиент находит узлы по имени.
- `*.icveh` ссылается на те же имена.
- LOD-файлы взаимозаменяемы по имени префикса.
