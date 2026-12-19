"""Регрессия: экспорт ВСЕГДА пересобирает файл с актуальным format_version.

Баг: в `icmap_writer` было `map_obj.format_version or ICMAP_FORMAT_VERSION`.
При загрузке v1-карты (format_version=1) → экспорт писал 1.
Фикс: всегда пишем ICMAP_FORMAT_VERSION.
"""
from core.domain.constants import ICMAP_FORMAT_VERSION
from core.domain.map_model import IronCoreMap
from core.exporters.icmap_writer import format_icmap
from core.terrain.smoothing import smooth_shorelines


def _make_v1_icmap_text() -> str:
    return (
        "[META]\n"
        "format_version=1\n"
        "name=OldCard\n"
        "half_width_mm=500000\n"
        "half_height_mm=500000\n"
        "season=SUMMER\n"
        "default_weather=CLEAR\n"
        "sector_grid=8\n"
        "\n"
        "[TACTICAL]\n"
        "\n"
        "[SURFACES]\n"
        "\n"
        "[OBSTACLES]\n"
        "\n"
        "[VEGETATION]\n"
        "\n"
        "[HEIGHTMAP]\n"
        "step_mm=25000\n"
        "cols=41\n"
        "rows=41\n"
        + "\n".join(["0 " * 41 for _ in range(41)])
        + "\n"
    )


def test_load_v1_then_export_writes_v2():
    m = IronCoreMap.load_icmap_from_text(_make_v1_icmap_text())
    assert m.format_version == 1  # из файла

    smoothed = smooth_shorelines(m.heightmap, float(m.height_step_m))
    out = format_icmap(m, smoothed)

    assert f"format_version={ICMAP_FORMAT_VERSION}" in out
    assert "format_version=1" not in out


def test_export_contains_all_v2_sections():
    m = IronCoreMap.load_icmap_from_text(_make_v1_icmap_text())
    smoothed = smooth_shorelines(m.heightmap, float(m.height_step_m))
    out = format_icmap(m, smoothed)

    for section in (
        "[META]", "[TACTICAL]", "[SURFACES]", "[SURFACES_WINTER]",
        "[OBSTACLES]", "[VEGETATION]", "[TACTICAL_SYMBOLS]", "[HEIGHTMAP]",
    ):
        assert section in out, f"секция {section} отсутствует"


def test_export_meta_contains_all_v2_fields():
    m = IronCoreMap.load_icmap_from_text(_make_v1_icmap_text())
    smoothed = smooth_shorelines(m.heightmap, float(m.height_step_m))
    out = format_icmap(m, smoothed)

    for field in (
        "format_version=", "name=", "half_width_mm=", "half_height_mm=",
        "season=", "default_weather=", "time_of_day=", "ambient_temp_c=",
        "ice_thickness_mm=", "wind_speed_mm_s=", "wind_direction_u16=",
        "ground_wetness_pct=", "fog_density_pct=",
        "slope_max_drivable_deg=", "slope_rollover_deg=", "slope_slip_deg=",
        "sky_asset=", "base_surface_type=", "base_bundle_key=", "sector_grid=",
    ):
        assert field in out, f"поле {field} отсутствует в [META]"
