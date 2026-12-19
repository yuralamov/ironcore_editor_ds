"""CLI: импорт OSM+DEM → экспорт Map Bundle → диагностический отчёт."""
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import argparse
import traceback
from collections import Counter

import numpy as np

from core.domain.map_model import IronCoreMap
from core.exporters.icmap_reader import read_icmap
from core.importers import dem, sector
from core.pipeline.map_compiler import compile_map_bundle
from core.terrain.smoothing import smooth_shorelines


def _fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _check(ok: bool, label: str, detail: str = "") -> bool:
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {label}" + (f" — {detail}" if detail else ""))
    return ok


def run_offline(name: str) -> IronCoreMap:
    m = IronCoreMap(name=name, half_width_m=1000, half_height_m=1000, height_step_m=25)
    rows, cols = m.heightmap.shape
    m.heightmap = dem.procedural_fallback(rows, cols, 1000.0, 1000.0)
    m._dem_used = False
    return m


def run_online(lat: float, lon: float, name: str, half_size_m: int) -> IronCoreMap:
    return sector.import_osm_sector(lat, lon, name, half_size_m=half_size_m)


def print_import_stats(m: IronCoreMap) -> None:
    print("\n=== Импорт ===")
    dem_used = getattr(m, "_dem_used", None)
    print(f"  Карта: {m.name} ({m.half_width_m * 2} × {m.half_height_m * 2} м)")
    if dem_used is None:
        print("  DEM: неизвестно")
    else:
        print(f"  DEM: {'реальный SRTM' if dem_used else 'fallback (процедурный)'}")
    print(f"  Season: {m.season}, Weather: {m.default_weather}")
    print(f"  Surfaces: {len(m.surfaces)}")
    if m.surfaces:
        types = Counter(s.surface_type for s in m.surfaces)
        labels = {1: "Field", 2: "Asphalt", 3: "Dirt", 4: "Swamp",
                  5: "Ford", 6: "DeepWater", 7: "Concrete", 8: "Gravel", 9: "Ice"}
        for t, n in sorted(types.items()):
            print(f"    {t:>2} {labels.get(t, '?'):<12}: {n}")
    print(f"  Obstacles: {len(m.obstacles)}")
    if m.obstacles:
        for a, n in Counter(o.asset_id for o in m.obstacles).most_common():
            print(f"    {a:<18}: {n}")
    print(f"  Vegetation: {len(m.vegetation)}")
    if m.vegetation:
        for a, n in Counter(v.asset_id for v in m.vegetation).most_common():
            print(f"    {a:<18}: {n}")
    print(f"  Symbols: {len(m.tactical_symbols)}")
    print(f"  Bases: {len(m.bases)}, Spawns: {len(m.spawns)}, CP: {len(m.capture_points)}")


def print_height_stats(m: IronCoreMap) -> None:
    hm = m.heightmap
    print("\n=== Высоты ===")
    print(f"  min={hm.min():.2f}  max={hm.max():.2f}  mean={hm.mean():.2f}")
    for p in (5, 15, 50, 85, 95):
        print(f"  p{p:>02}: {np.percentile(hm, p):.2f}")
    below = 100.0 * float(np.mean(hm < 0))
    print(f"  Вода (Z<0): {below:.1f}%")


def run_sanity_checks(m: IronCoreMap, bundle_dir: str) -> bool:
    print("\n=== Sanity-проверки ===")
    ok = True

    for f in ("map.icmap", "surface_mask.bin", "splat_map.png", "tactical_2d.png"):
        p = os.path.join(bundle_dir, f)
        size = os.path.getsize(p) if os.path.exists(p) else 0
        ok &= _check(size > 0, f"bundle/{f}", _fmt_size(size))

    try:
        reloaded = read_icmap(os.path.join(bundle_dir, "map.icmap"))
        ok &= _check(len(reloaded.obstacles) == len(m.obstacles),
                     "roundtrip: obstacles", f"{len(reloaded.obstacles)}/{len(m.obstacles)}")
        ok &= _check(len(reloaded.surfaces) == len(m.surfaces),
                     "roundtrip: surfaces", f"{len(reloaded.surfaces)}/{len(m.surfaces)}")
        ok &= _check(len(reloaded.vegetation) == len(m.vegetation),
                     "roundtrip: vegetation", f"{len(reloaded.vegetation)}/{len(m.vegetation)}")
        ok &= _check(len(reloaded.tactical_symbols) == len(m.tactical_symbols),
                     "roundtrip: symbols", f"{len(reloaded.tactical_symbols)}/{len(m.tactical_symbols)}")
    except Exception as e:
        ok = False
        print(f"  [FAIL] roundtrip icmap: {e}")
        traceback.print_exc()

    hw, hh = m.half_width_m, m.half_height_m
    out_of_bounds = [o for o in m.obstacles
                     if abs(o.center_x_m) > hw or abs(o.center_y_m) > hh]
    ok &= _check(len(out_of_bounds) == 0, "все obstacles в bounds",
                 f"{len(out_of_bounds)} снаружи")

    bad_surf = [s for s in m.surfaces if s.min_x_m >= s.max_x_m or s.min_y_m >= s.max_y_m]
    ok &= _check(len(bad_surf) == 0, "все surfaces min<max", f"{len(bad_surf)} битых")

    bad_veg = [v for v in m.vegetation if v.radius_m <= 0]
    ok &= _check(len(bad_veg) == 0, "все vegetation radius>0", f"{len(bad_veg)} битых")

    return ok


def print_bundle_files(bundle_dir: str) -> None:
    print(f"\n=== Bundle: {bundle_dir} ===")
    for f in sorted(os.listdir(bundle_dir)):
        p = os.path.join(bundle_dir, f)
        print(f"  {f:<24} {_fmt_size(os.path.getsize(p))}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Реальный импорт OSM+DEM → bundle")
    parser.add_argument("--lat", type=float, help="Широта центра")
    parser.add_argument("--lon", type=float, help="Долгота центра")
    parser.add_argument("--name", default="Test_01", help="Имя карты")
    parser.add_argument("--half-size", type=int, default=1000)
    parser.add_argument("--base-dir", default="./data/maps")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()

    if not args.offline and (args.lat is None or args.lon is None):
        parser.error("нужны --lat и --lon (или --offline)")

    print(f"=== Импорт: {args.name} ===")
    try:
        if args.offline:
            m = run_offline(args.name)
        else:
            print(f"  OSM+DEM запрос: lat={args.lat}, lon={args.lon}, half_size={args.half_size} м")
            m = run_online(args.lat, args.lon, args.name, args.half_size)
    except Exception as e:
        print(f"ИМПОРТ УПАЛ: {e}", file=sys.stderr)
        traceback.print_exc()
        return 1

    print_import_stats(m)
    print_height_stats(m)

    print("\n=== Экспорт ===")
    try:
        bundle_dir = compile_map_bundle(m, base_dir=args.base_dir)
        print(f"  OK: {bundle_dir}")
    except Exception as e:
        print(f"ЭКСПОРТ УПАЛ: {e}", file=sys.stderr)
        traceback.print_exc()
        return 1

    print_bundle_files(bundle_dir)
    ok = run_sanity_checks(m, bundle_dir)

    print(f"\n=== {'ВСЁ ОК' if ok else 'ЕСТЬ ПРОБЛЕМЫ'} ===")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
