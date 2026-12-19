# 11. ТЗ: 3D-модель бронетехники

## 0. Цель и стиль

**Стиль:** реализм уровня *Gunner, HEAT, PC!* / *Squad*.
**Эталон:** Т-34-76 обр. 1940.
**Бюджет:** 15 000 – 35 000 треугольников (LOD0).
**Текстуры:** PBR 2K.

## 1. Соглашения: координаты, единицы

**Blender (моделирование):**
- `+X` — правая сторона танка
- `+Y` — вперёд
- `+Z` — вверх
- 1 Blender unit = 1 метр
- **Origin** — на земле под центром гусениц.

**glTF:**
- Blender `+Z` → glTF `+Y`
- Blender `+Y` → glTF `−Z`
- Клиент конвертирует в свою систему.

## 2. Состав модели

**Входит:** корпус, башня, ствол+маска, гусеницы, катки, надгусеничные
полки, люки, ящики ЗИП, тросы, поручни, упрощённый интерьер боевого
отделения, Empty-узлы.

**НЕ входит:** декали пробитий, динамические колеи, дым/пыль, остов (отдельный
`.glb`), модули ДЗ, внешние пулемёты.

## 3. Иерархия узлов

```
t34_76
├── hull
├── turret
│   ├── turret_pivot
│   ├── gun_barrel
│   │   ├── gun_trunnion
│   │   └── muzzle_point
│   ├── gunner_sight_pos
│   └── commander_hatch_pos
├── tracks_left / tracks_right
├── wheels_left / wheels_right
└── smoke_launchers
```

**Минимальный набор для клиента:**
`hull`, `turret`, `turret_pivot`, `gun_barrel`, `gun_trunnion`,
`muzzle_point`, `gunner_sight_pos`, `commander_hatch_pos`,
`tracks_left/right`, `wheels_left/right`.

Empty-узлы — только позиция (`Apply All Transforms`). Origin каждого меша
— в логическом центре.

## 4. Габариты (Т-34-76)

| Параметр | Значение |
|---|---|
| Длина корпуса | 5.92 м |
| Длина с орудием | 6.68 м |
| Ширина | 3.00 м |
| Высота (крыша башни) | 2.45 м |
| Клиренс | 0.40 м |
| Высота корпуса | 1.10 м |
| Масса | 26 500 кг |

Корпус: наклон лобового верхнего ~60°, нижнего ~53°, корма почти
вертикальная.

Башня: цилиндрическая с конусностью. Диаметр основания ~1.70, верха ~1.55.
Высота ~0.90. Погон 1.42.

Орудие: калибр 76.2 (bore r=0.0381), длина ствола 3.16 м (от казённика),
2.70 м (от маски). Углы подъёма −5°..+28°. Yaw ±360°.

Гусеницы: ширина 500 мм, шаг 172 мм, 74 трака на сторону, длина контакта
4.70 м. Катки: 5 на сторону, диаметр 830 мм.

## 5. Меши и полигонаж

- Quads и triangles. Без n-gons.
- Без внутренних полигонов.
- Нормали наружу (`Shift+N`).
- Bevel 0.01–0.02 м на острых углах.
- Без subdivision surface.

**Бюджет (LOD0):** hull 3–4.5K, turret 2.5–3.5K, gun_barrel 1.2–1.8K,
wheels 4–6K, tracks 1.5–2.5K, детали 1.5–3K, интерьер 2–4K. **Итого ~20K.**

## 6. Текстуры (PBR)

`albedo.png` (sRGB), `normal.png` (GL, Y+), `roughness.png`,
`metallic.png`, `ao.png` — 2K. Опционально `detail_normal.png`.

**UV:** Smart UV Project или ручная. Единая texel density ~250–300 px/m.

**Цвет:** 4БО зелёный `#3E4B2A`; зимний белый `#E8E8E0`.

## 7. Empty-узлы (пивоты)

| Узел | Позиция (Blender, м) | Ось | Родитель |
|---|---|---|---|
| `turret_pivot` | `(0, −0.20, 1.50)` | Z | `hull` |
| `gun_trunnion` | `(0, +1.80, 1.75)` | X | `turret_pivot` |
| `muzzle_point` | `(0, +4.50, 1.75)` | +Y | `gun_barrel` |
| `gunner_sight_pos` | `(−0.40, +0.40, 2.30)` | +Y | `turret_pivot` |
| `commander_hatch_pos` | `(+0.40, −0.20, 2.50)` | +Y | `turret_pivot` |
| `smoke_launchers` | `(0, −0.60, 2.10)` | +Y | `turret_pivot` |

## 8. Интерьер (F2/F3)

Только то, что видит игрок: казённик орудия, маховики, прицел наводчика,
стены/пол боевого отделения, купол командира с триплексами,
радиостанция. Бюджет 2–4K треугольников. Отдельный меш `interior`
(клиент скрывает на дальних дистанциях).

## 9. LOD

- **LOD0:** 15–25K tris, полный интерьер, полные текстуры.
- **LOD1:** 3–5K tris, без интерьера, гусеницы — одна лента, упрощённые
  катки.
- **Wreck:** `<id>_wreck.glb`, отдельный меш.

## 10. Экспорт

`File` → `Export` → `glTF 2.0 (.glb)`:
- `Selected Objects` ✅, `Apply Modifiers` ✅
- `Y Up` ✅
- `Materials: Export`, `Images: Keep original`
- `Draco: ❌`

`data/assets/models/vehicles/<id>/<id>_lod0.glb` + `textures/`.

## 11. Проверка

```bash
python3 -c "
import trimesh
s = trimesh.load('data/assets/models/vehicles/t34_76/t34_76_lod0.glb', force='mesh')
print(len(s.vertices), len(s.faces))
"
```

< 30K faces. Иерархия: `hull`, `turret_pivot`, `gun_barrel`, `muzzle_point`,
`gunner_sight_pos`, `commander_hatch_pos`.

## 12. Паспорт `.icveh`

Структура — `doc/03_FUTURE_CONTRACTS.md`.

## 13. Если скачиваете модель

**Источники:** Sketchfab (CC0/CC-BY), BlenderKit, Free3D, CGTrader.
**Проверить:** лицензия, полигонаж, текстуры, пропорции.
**Адаптировать:** разделить, переименовать, позиционировать Origin,
создать Empty, иерархия, экспорт.
