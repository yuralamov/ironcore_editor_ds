"""Единый источник правды. Все производные файлы — из smoothed_hm.

Рендереры (PNG) инжектируются:
  * renderers=None  — автопоиск core.render.*; если не найдены → warning;
  * renderers={}    — пропустить PNG (для тестов);
  * renderers=dict  — явные callables {"splat": fn, "tactical": fn}.
"""
import os
import warnings

from core.exporters.icmap_writer import write_icmap
from core.exporters.mask_bin import build_surface_mask, save_surface_mask_bin
from core.terrain.smoothing import smooth_shorelines


def compile_map_bundle(
    map_obj,
    base_dir: str = "./data/maps",
    renderers: dict = None,
    include_tactical_overlay: bool = True,
) -> str:
    """Компилирует Map Bundle. Возвращает путь к каталогу.

    ЕДИНЫЙ ИСТОЧНИК ПРАВДЫ: smoothed_hm.
      * surface_mask.bin строится из smoothed_hm (не map_obj.heightmap);
      * splat_map.png — из smoothed_hm;
      * tactical_2d.png — из smoothed_hm;
      * map.icmap [HEIGHTMAP] — из smoothed_hm.
    """
    bundle_dir = os.path.join(base_dir, map_obj.name)
    os.makedirs(bundle_dir, exist_ok=True)

    # 1. Сглаживание с сохранением русел — единственный вход для всех шагов
    smoothed_hm = smooth_shorelines(map_obj.heightmap, float(map_obj.height_step_m))

    # 2. surface_mask.bin — из smoothed_hm (фикс «невидимой реки»)
    mask, step_m = build_surface_mask(map_obj, smoothed_hm, step_m=5)
    save_surface_mask_bin(
        os.path.join(bundle_dir, "surface_mask.bin"), mask, step_m
    )

    # 3. Рендереры (опционально)
    resolved = _resolve_renderers(renderers)
    if "splat" in resolved:
        resolved["splat"](
            os.path.join(bundle_dir, "splat_map.png"),
            map_obj, smoothed_hm, 1024,
        )
    else:
        warnings.warn(
            "splat_map.png: рендерер не сконфигурирован (renderers={}).",
            RuntimeWarning,
        )
    if "tactical" in resolved:
        resolved["tactical"](
            os.path.join(bundle_dir, "tactical_2d.png"),
            map_obj, smoothed_hm, 2048, include_tactical_overlay,
        )
    else:
        warnings.warn(
            "tactical_2d.png: рендерер не сконфигурирован (renderers={}).",
            RuntimeWarning,
        )

    # 4. map.icmap — из smoothed_hm
    write_icmap(
        os.path.join(bundle_dir, "map.icmap"), map_obj, smoothed_hm
    )

    return bundle_dir


def _resolve_renderers(renderers) -> dict:
    """None -> автопоиск; {} -> пусто; dict -> как есть."""
    if renderers is not None:
        return dict(renderers)
    try:
        from core.render.splat_png import save_splat_map_png
        from core.render.tactical_2d import render_tactical_2d_png
        return {
            "splat": save_splat_map_png,
            "tactical": render_tactical_2d_png,
        }
    except ImportError:
        return {}
