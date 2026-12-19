# 03. Будущие контракты (Phase 4+)

## 1. Техника (`*.icveh` + `*.glb`)

`assets/vehicles/<id>.glb` — единый файл с иерархией:

**Меши:** `hull`, `turret`, `gun_barrel`, `tracks` / `wheels`.
**Empty-узлы:** `turret_pivot`, `gun_trunnion`, `muzzle_point`,
`gunner_sight_pos`, `commander_hatch_pos`, `smoke_launchers`.

**Паспорт `<id>.icveh` (JSON):**
```json
{
  "format_version": 1,
  "id": "tank_t72",
  "display_name": "T-72 Ural",
  "source_credits": "...",
  "mass_kg": 41000,
  "nodes": {
    "hull":   {"glb_node": "hull",   "armor_mm": {"front": 200, "side": 80, "rear": 40}},
    "turret": {"glb_node": "turret", "yaw_limit_deg": [-360, 360]},
    "gun":    {"glb_node": "gun_barrel", "elevation_deg": [-6, 14]}
  },
  "empties": {
    "muzzle_point": "muzzle_point",
    "gunner_sight_pos": "gunner_sight_pos",
    "commander_hatch_pos": "commander_hatch_pos"
  }
}
```

## 2. LOD

- `<id>_lod0.glb` — близкий (<300 м, прицел).
- `<id>_lod1.glb` — дальний (>300 м).
- `<id>_ruins.glb` — разрушенная версия.

## 3. PBR-текстуры

`assets/textures/<id>/`: `albedo.png`, `normal.png`, `roughness.png`,
`metallic.png`, `ao.png` (1024×1024). `detail_normal.png` — микрорельеф
вблизи (для прицела наводчика).

## 4. Окружение (`[META]`, опционально)

Будущие поля (сейчас не пишутся):

- `time_of_day` — уже в v2.0.
- `wind_speed_mm_s`, `wind_direction_u16`, `ground_wetness_pct`, `fog_density_pct`
  — уже в v2.0.

## 5. Порядок внедрения

1. Карты (Phase 1–3) — готово.
2. Техника: `.icveh` + GLB-привязка к карте (Phase 4).
3. LOD/PBR — параллельно с Blender-пайплайном.

## 6. `env_objects.json` v2 (см. `doc/10_ENV_OBJECTS_SPEC.md`)

Двухуровневая модель: base (C-проект) + per-map (bundle). `cliff_rock`,
`factory_hangar`, `rubble_default` — системные объекты.

## 7. Горные гряды (в v2.0)

Пороги `slope_*` в `[META]`, `cliff_rock` — неразрушимый монолит.
C-сервер вычисляет уклон из `heightmap`.

## 8. Формула урона (только C-сервер, v2.0)

`damage = ((shell_power - wall_armor_mm) * 75) / 100`.
