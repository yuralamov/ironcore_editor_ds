# 01. Спецификация Map Bundle IronCore (v2.0)

## 1. Система координат

- **Внутренние единицы:** метры (`float`), градусы (`0..360`).
- **Выходные единицы:** миллиметры (`int32`), yaw `uint16` (`0..65535`).
- **Начало координат:** центр карты.
  - `+X` = Восток (`yaw=0`), `+Y` = Север (`yaw=16384`)
  - `-X` = Запад (`yaw=32768`), `-Y` = Юг (`yaw=49152`)
  - `+Z` = высота (`Z<0` — вода)

## 2. Состав пакета

```
./data/maps/<map_name>/
├── map.icmap                   # паспорт карты v2.0
├── surface_mask.bin            # uint8-маска (1..9), 16-байт заголовок ICSM
├── splat_map.png               # RGBA-весовая маска (1024×1024, non-premultiplied)
├── tactical_2d.png             # топокарта (2048×2048)
└── env_objects.json            # (опционально) локальные override-объекты карты
```

**Базовый справочник** `assets/specs/env_objects.json` — часть движка C,
не копируется в каждый bundle. См. `doc/10_ENV_OBJECTS_SPEC.md`.

## 3. `map.icmap` v2.0

**Единственная версия — `format_version=2`.** При загрузке `v1`
конвертируется в `v2` при экспорте (редактор — Offline Compiler
**текущего** контракта).

### 3.1. `[META]`

**Обязательные:**
| Ключ | Тип | Описание |
|---|---|---|
| `format_version` | int | Всегда `2` |
| `name` | str | Имя карты |
| `half_width_mm`, `half_height_mm` | int | Половина ширины/высоты |
| `season` | enum | `SUMMER\|AUTUMN\|WINTER\|SPRING` |
| `default_weather` | enum | `CLEAR\|RAIN\|SNOW\|FOG` |
| `sector_grid` | int | `8` |

**Климат и уклоны:**
| `ambient_temp_c` | int | Температура воздуха, °C |
| `ice_thickness_mm` | int | Толщина льда (0 = лето) |
| `time_of_day` | enum | `MORNING\|NOON\|EVENING\|NIGHT` |
| `wind_speed_mm_s` | int | Скорость ветра |
| `wind_direction_u16` | int | Направление |
| `ground_wetness_pct` | int | Влажность 0..100 |
| `fog_density_pct` | int | Туман 0..100 |
| `slope_max_drivable_deg` | int | Макс. уклон (гусеницы; override в chassis.csv) |
| `slope_rollover_deg` | int | Уклон переворота |
| `slope_slip_deg` | int | Уклон начала скольжения |

**Визуальные пресеты редактора (опциональны для C-клиента):**
| `sky_asset` | str | Ключ панорамы из `assets/sky/` |
| `base_surface_type` | int | Код базовой поверхности (1..9) |
| `base_bundle_key` | str | Ключ текстуры базы (surface_fill или texture_presets) |

### 3.2. `[TACTICAL]`

- `BASE_<TEAM>=min_x_mm,min_y_mm,max_x_mm,max_y_mm`
- `SPAWN_<TEAM>=x_mm,y_mm,yaw_u16` — **якорная точка**, C-сервер при выезде
  из ангара выбирает безопасную случайную точку внутри `BASE_*` (без домов,
  деревьев, других машин).
- `CAPTURE_POINT=id,x_mm,y_mm,radius_mm` — опционально для сценариев захвата.

### 3.3. `[SURFACES]` и `[SURFACES_WINTER]`

Формат: `surface_type, min_x_mm, min_y_mm, max_x_mm, max_y_mm` (коды 1..9).

**Приоритет при запекании `surface_mask.bin` зимой (`season=WINTER`):**
1. Зона из `[SURFACES_WINTER]` (полынья `6`, наледь `9` — точечно).
2. Авто-лёд (`5` и `6` из `[SURFACES]` → `9`).
3. Зона из `[SURFACES]`.

### 3.4. `[OBSTACLES]` — 13 колонок, сортировка по `sector_id` 0..63

```
sector_id, asset_id, center_x_mm, center_y_mm, width_mm, length_mm,
height_mm, yaw_u16, wall_armor_mm, destructible,
state, health_pct, ruins_spawn_delay_sec
```

- `width_mm`/`length_mm`: `> 0` — размеры экземпляра; `0` — берутся дефолтные
  `footprint_width_mm`/`footprint_length_mm` из `env_objects.json`.
- `state`: `0=intact`, `1=damaged`, `2=destroyed` (C-клиент сразу использует
  `lod_files.ruins`, C-сервер — геометрию/броню `ruins_asset_id`).
- `health_pct`: 0..100 (% от `structural_hp`).
- `ruins_spawn_delay_sec`: 0..10 сек (C-клиент играет анимацию пыли/обломков,
  потом подменяет меш).

### 3.5. `[VEGETATION]` — 6 колонок

```
asset_id, center_x_mm, center_y_mm, radius_mm, density_pct, seed
```

- `asset_id` — ключ из `env_objects.json` (`pine_tree_thick`, `fir_tree_thick`,
  `bush_dense`, ...). Legacy `pine_forest`/`oak_forest`/`bushes`/`tall_grass`
  мэппятся на реальные при экспорте.
- `seed` — ненулевой uint32 (xorshift32). При `seed=0` writer генерирует
  FNV-1a хэш от `(asset_id, cx_mm, cy_mm)`. C-сервер и C-клиент разворачивают
  одинаковые позиции стволов.

### 3.6. `[TACTICAL_SYMBOLS]`

```
sector_id, symbol_id, center_x_mm, center_y_mm, radius_mm, yaw_u16, team
```

Инженерные заграждения: `at_hedgehog`, `dragon_teeth`, `minefield_at`,
`minefield_ap`, `abatis`.

### 3.7. `[HEIGHTMAP]`

`step_mm`, `cols`, `rows`, затем `rows` строк по `cols` мм (сглажено через
`smooth_shorelines`, русла сохранены).

## 4. `surface_mask.bin` — заголовок 16 байт + тело

**Заголовок (little-endian):** `ICSM` (4b) + `cols:u32` + `rows:u32` + `step_mm:u32`.
**Тело:** `rows * cols` байт (`uint8_t`, коды 1..9).

## 5. Коды поверхностей (1..9)

| Код | Тип | Speed | Grip | Dust | Sound | audio_mul |
|---|---|---|---|---|---|---|
| 1 | PLOWED_FIELD | 0.70 | 0.75 | 0.15 | SOFT | 0.85 |
| 2 | ASPHALT | 1.00 | 1.00 | 0.00 | ASPHALT | 1.00 |
| 3 | DIRT_ROAD | 0.85 | 0.80 | 0.55 | DIRT | 0.95 |
| 4 | SWAMP | 0.25 | 0.35 | 0.00 | MUD | 0.75 |
| 5 | SHALLOW_FORD | 0.45 | 0.50 | 0.00 | WATER | 1.10 |
| 6 | DEEP_WATER | 0.00 | 0.00 | 0.00 | SUBMERGED | 0.00 |
| 7 | CONCRETE | 1.00 | 0.95 | 0.00 | HARD | 1.25 |
| 8 | GRAVEL | 0.65 | 0.70 | 0.90 | CRUNCH | 1.20 |
| 9 | ICE | 0.80 | 0.35 | 0.00 | ICE | 1.05 |

**Пылевой шлейф:** при `ground_wetness_pct > 50%` пыль (`dust_amount`) → 0.0.

## 6. `splat_map.png` (1024×1024, RGBA8888, non-premultiplied)

| Канал | Смысл | Значения |
|---|---|---|
| R | Трава / лесная подстилка | 255 на лугах/в лесу, 0 на дорогах/в воде |
| G | Пашня / грунтовка / щебень / грязь | 255 на просёлке и щебне, 80..150 на пашне |
| B | Асфальт / бетон / каменистые склоны | 255 на шоссе, бетоне, скалах (slope > 30°) |
| A | Влажность / отмель / вода / лёд | 0 сухо, ~140 влажный берег/брод, 255 русло/озеро/лёд |

**Важно:** при сохранении — **non-premultiplied** (`QImage.Format_RGBA8888`, не
`Format_RGBA8888_Premultiplied`), иначе пиксели с A=0 на суше потеряют R/G/B.

## 7. `tactical_2d.png` (2048×2048, ARGB32)

Готовая штабная топографическая карта: изогипсы, леса, дороги, водоёмы,
**базы и CP**, координатная сетка. **Без значков спавнов (танков)** — их
рисует C-клиент как динамику.

## 8. Зимний режим

- `ice_thickness_mm < 50` → лёд проламывается всеми машинами.
- `max_safe_mass_kg = (ice_thickness_mm²) / 3`.
- `ambient_temp_c <= 0` → гололёд на асфальте/бетоне (grip −35%).
- `ambient_temp_c <= -15` → разряд АКБ (+25%), `shell_velocity` −3%.

## 9. Формула урона (только C-сервер, int32_t)

```c
if (ammo_type == HE || ammo_type == HEAT)
    shell_power = actual_pen_mm + (explosive_g / 10);
else
    shell_power = actual_pen_mm;

if (shell_power < wall_armor_mm) damage = 0;
else damage = ((shell_power - wall_armor_mm) * 75) / 100;

hp_remaining -= damage;
if (hp_remaining <= 0) {
    state = 2;
    schedule_ruins_spawn(ruins_spawn_delay_sec);
}
```

## 10. Связанные документы

- `doc/02_ARCHITECTURE_AND_PIPELINE.md`
- `doc/10_ENV_OBJECTS_SPEC.md`
- `doc/08_TEXTURE_BUNDLES.md`
