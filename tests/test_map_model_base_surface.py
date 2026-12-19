"""base_surface_type + base_bundle_key в IronCoreMap."""
from core.domain.map_model import IronCoreMap


def test_defaults():
    m = IronCoreMap()
    assert m.base_surface_type == 1
    assert m.base_bundle_key == ""


def test_roundtrip_via_icmap(tmp_path):
    from core.exporters.icmap_reader import read_icmap
    from core.exporters.icmap_writer import write_icmap

    m = IronCoreMap(name="T", half_width_m=500, half_height_m=500)
    m.base_surface_type = 7
    m.base_bundle_key = "fill_concrete"

    path = tmp_path / "t.icmap"
    write_icmap(str(path), m, m.heightmap)

    loaded = read_icmap(str(path))
    assert loaded.base_surface_type == 7
    assert loaded.base_bundle_key == "fill_concrete"


def test_backward_compat_default_bundle_key(tmp_path):
    from core.exporters.icmap_reader import read_icmap

    path = tmp_path / "old.icmap"
    path.write_text(
        "[META]\n"
        "format_version=2\n"
        "name=Old\n"
        "half_width_mm=500000\n"
        "half_height_mm=500000\n"
        "season=SUMMER\n"
        "default_weather=CLEAR\n"
        "default_bundle_key=fill_asphalt\n"
        "sector_grid=8\n"
        "[TACTICAL]\n"
        "[SURFACES]\n"
        "[OBSTACLES]\n"
        "[VEGETATION]\n"
        "[HEIGHTMAP]\n"
        "step_mm=25000\n"
        "cols=41\n"
        "rows=41\n"
        + "\n".join(["0 " * 41 for _ in range(41)])
    )
    loaded = read_icmap(str(path))
    assert loaded.base_bundle_key == "fill_asphalt"
