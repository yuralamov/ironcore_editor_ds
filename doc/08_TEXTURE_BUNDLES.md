# 08. Текстурные комплекты

## 1. Структура

```
data/assets/textures/<tool_dir>/
├── preset.json
├── <bundle_folder>/
│   ├── albedo.png       ← обязательный
│   ├── normal.png       ← опционально
│   ├── roughness.png    ← опционально
│   └── ao.png           ← опционально
```

## 2. Куда класть

| Тип | surface_type | Каталог |
|---|---|---|
| Трава | 1 | `terrain_grass/` |
| Асфальт | 2 | `terrain_asphalt/` |
| Грунт | 3 | `terrain_dirt/` |
| Болото | 4 | `terrain_swamp/` |
| Брод | 5 | `terrain_ford/` |
| Глубокая вода | 6 | `terrain_water/` |
| Бетон | 7 | `terrain_concrete/` |
| Щебень | 8 | `terrain_gravel/` |
| Лёд | 9 | `terrain_ice/` |

## 3. Где брать текстуры

**Poly Haven** (polyhaven.com/textures) — CC0. Поиск: `grass`, `dirt`, `ground`,
`mud`, `rocky`, `asphalt`, `snow`.

Скачивать PNG 2K: **Diffuse, Normal GL, Rough, AO**.

**НЕ:** JPG, Displacement, Mask, Blend, Gltf.

## 4. `preset.json` (на уровне tool_dir)

```json
{
  "surface_type": 1,
  "items": {
    "grass_ground_2k": {
      "display_name": "Луг",
      "display_name_en": "Meadow",
      "tile_size_m": 8.0,
      "url": "https://polyhaven.com/a/grass_ground"
    }
  }
}
```

**Fallback:** комплект с `albedo.png` без записи в `items` → `display_name`
= имя каталога, `tile_size_m` = 8.0, `url` = "".

## 5. Архив и черновики

Каталоги `_*` игнорируются сканером (`_archive/`, `_draft/`).

## 6. Просмотр

В левой панели «3.2» → «Материал поверхности» → «Комплект».
Превью в правой панели — текстура, название, ссылка, тайлинг.

## 7. Типичные проблемы

| Симптом | Причина |
|---|---|
| Комплект не в списке | Нет `albedo.png` или каталог `_*` |
| Превью пустое | Файл не читается |
| В 3D чёрный квадрат | Не хватает `normal.png` — fallback |

## 8. Синхронизация с C-проектом

`env_objects.json` — **две идентичные копии**:
- `ironcore_editor_ds/data/assets/specs/env_objects.json`
- `IronCore/assets/specs/env_objects.json`

**Источник правды — C** (`IronCore/assets/specs/`). Редактируется в C-проекте,
копируется в редактор. При расхождении — `diff -q`.

## 9. Поверхность (заливка всей карты) — `surface_fill/`

```
data/assets/textures/surface_fill/
├── preset.json
└── <local_bundle>/
```

```json
{
  "items": {
    "fill_grass_meadow": {
      "display_name": "Луг (трава)",
      "display_name_en": "Grass meadow",
      "bundle_path": "terrain_grass/grass_ground_2k",
      "surface_type": 1,
      "tile_size_m": 8.0,
      "url": "https://polyhaven.com/a/grass_ground"
    }
  }
}
```

`bundle_path` — относительно `data/assets/textures/`. Может ссылаться
на существующий `terrain_*/*` или на локальный `surface_fill/*`.

Fallback: нет `albedo.png` → пропускается.
