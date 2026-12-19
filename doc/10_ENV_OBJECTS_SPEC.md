# 10. Спецификация `env_objects.json` v2 (двухуровневая модель)

## 1. Двухуровневая структура

**Уровень 1 — Базовый каталог движка:**
`IronCore/assets/specs/env_objects.json` (источник правды).
Копия в редакторе: `data/assets/specs/env_objects.json`.
**Self-contained:** все объекты — полные паспорта, без `inherits_from`.

**Уровень 2 — Локальный каталог карты (опционально):**
`assets/maps/<map_name>/env_objects.json`.
Загружается поверх базового. **Здесь** поддерживается `inherits_from`
от базовых объектов и переопределение параметров. Циклы проверяются.

**Синхронизация base:** редактируется в C-проекте
(`IronCore/assets/specs/env_objects.json`), затем копируется в редактор:
```bash
cp IronCore/assets/specs/env_objects.json \
   ironcore_editor_ds/data/assets/specs/env_objects.json
```

## 2. Формат файла

**Базовый:**
```json
{
  "format_version": 2,
  "objects": {
    "<asset_id>": { ... полный паспорт ... }
  }
}
```

**Локальный:**
```json
{
  "format_version": 2,
  "objects": {
    "<asset_id>": {
      "inherits_from": "<id_из_базового>",
      "<поле>": "<переопределение>"
    }
  }
}
```

**`format_version` строго 2.** При `!= 2` — отказ загрузки.

## 3. Обязательные системные объекты в базовом каталоге

- `rubble_default` — базовый паспорт обломков (`category: "DEBRIS"`),
  безопасный фоллбек, если `ruins_asset_id` не найден.
- `cliff_rock` — неразрушимый скальный монолит (`wall_armor_mm: 999999`,
  `radio_shielding_pct: 100`, `sound_dampen_pct: 100`).

## 4. Поля паспорта

| Поле | Тип | Описание |
|---|---|---|
| `category` | enum | `TREE\|VEGETATION\|ROCK\|WALL\|BUILDING\|DEBRIS` |
| `footprint_shape` | enum | `point\|circle\|box` |
| `footprint_radius_mm` | int | Для circle/point |
| `footprint_width_mm`, `footprint_length_mm` | int | Эталон для box (если в `.icmap` 0/0) |
| `height_mm` | int | Полная высота |
| `required_vehicle_clearance_mm` | int | 0 = нельзя под; >0 = мин. клиренс машины для проезда над объектом |
| `mass_kg` | int | Масса (импульс при таране) |
| `structural_hp` | int | HP (0 у неразрушимых и DEBRIS) |
| `wall_armor_mm` | int | Эквивалент брони для пробития |
| `penetration_loss_mm` | int | Потеря бронепробиваемости при прохождении навылет |
| `triggers_heat_fuze` | bool | Взводит головной взрыватель HEAT |
| `ignitable` | bool | Загорается от трассеров/фугасов |
| `thermal_destructible` | bool | Разрушается от сильного огневого/фугасного воздействия |
| `crush_min_mass_kg` | int | Мин. масса машины для сноса |
| `crush_min_speed_kmh` | int | Мин. скорость для сноса |
| `destructible` | bool | Разрушается оружием/тараном |
| `ruins_asset_id` | str | Ссылка на руины (пусто для DEBRIS) |
| `material` | enum | `wood\|stone\|metal\|concrete\|foliage` |
| `sound_profile` | enum | `wood\|stone\|metal\|foliage` |
| `lod_files` | obj | `{lod0, lod1, ruins}` — пути `.glb` |
| `concealment_summer_pct` | int | 0..100 |
| `concealment_winter_pct` | int | 0..100 |
| `thermal_block_pct` | int | 0..100 |
| `sound_dampen_pct` | int | 0..100 |
| `radio_shielding_pct` | int | 0..100 (опц., дефолт 0) |

## 5. Специальные объекты

### `cliff_rock` — неразрушимый скальный монолит

`wall_armor_mm: 999999`, `destructible: false`, `radio_shielding_pct: 100`,
`sound_dampen_pct: 100`, `required_vehicle_clearance_mm: 0`.

### `rubble_default` — обломки по умолчанию

Фоллбек для руин без `ruins_asset_id`, фоллбек при отсутствии
`inherits_from` цели.

## 6. Связь с `map.icmap`

- `[OBSTACLES]` — `asset_id` ищется в base + local.
- `[VEGETATION]` — `asset_id` ссылается на паспорт.
- `state=2` → C-клиент использует `lod_files.ruins`.

## 7. Синхронизация с C-проектом

**Источник правды — C** (`IronCore/assets/specs/env_objects.json`).
Редактор копирует к себе в `data/assets/specs/env_objects.json`.

При правках в C-проекте — обязательно синхронизировать:
```bash
cp IronCore/assets/specs/env_objects.json \
   ironcore_editor_ds/data/assets/specs/env_objects.json
diff -q IronCore/assets/specs/env_objects.json \
        ironcore_editor_ds/data/assets/specs/env_objects.json
```

## 8. Локальный per-map файл

`assets/maps/<map_name>/env_objects.json` — **опционально**. Если есть —
загружается поверх base при инициализации карты.

**Назначение:**
- уникальные объекты конкретной локации;
- переопределение параметров базовых объектов под условия карты.

**Поддержка `inherits_from`:** от базового каталога (уникальные объекты
наследуют поля базовых). Циклы запрещены.

**Когда создаётся:** если в редакторе пользователь создал уникальный объект
(не из base) или переопределил параметры объекта. Экспортируется в bundle
как `env_objects.json`.

## 9. Версионирование

`format_version` строго `2`. При `!= 2` — отказ загрузки.
При несовместимых изменениях → `format_version = 3`.

## 10. Список объектов в базовом справочнике (актуальный)

- `rubble_default`, `bush_dense`, `bush_crushed`
- `pine_tree_young`, `pine_tree_thick`, `fir_tree_young`, `fir_tree_thick`,
  `pine_tree_fallen`
- `granite_boulder_small`, `granite_boulder_large`, `rock_rubble`
- `wood_fence`, `wood_fence_broken`
- `brick_house`, `brick_house_ruins`
- `factory_hangar`
- `cliff_rock`
