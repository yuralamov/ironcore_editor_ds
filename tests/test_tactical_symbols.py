"""Условные знаки: модель, сериализация, рендер."""
import os

from core.domain.map_model import IronCoreMap
from core.domain.tactical_symbol import TacticalSymbol
from core.exporters.icmap_reader import read_icmap
from core.exporters.icmap_writer import write_icmap
from core.render.tactical_2d import render_tactical_2d_png
from core.terrain.smoothing import smooth_shorelines


def _map_with_symbols():
    m = IronCoreMap(name="Symbols", half_width_m=500, half_height_m=500, height_step_m=25)
    m.heightmap[:] = 3.0
    m.tactical_symbols = [
        TacticalSymbol("at_hedgehog", 100.0, 100.0, 0.0, 0.0, ""),
        TacticalSymbol("dragon_teeth", 150.0, 100.0, 0.0, 45.0, ""),
        TacticalSymbol("minefield_at", -200.0, -150.0, 30.0, 0.0, "ALPHA"),
        TacticalSymbol("minefield_ap", -250.0, -150.0, 25.0, 0.0, "BRAVO"),
        TacticalSymbol("abatis", 0.0, 0.0, 20.0, 30.0, ""),
    ]
    return m


def test_symbols_section_written(tmp_path):
    m = _map_with_symbols()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = tmp_path / "sym.icmap"
    write_icmap(str(path), m, smoothed)
    content = path.read_text()
    assert "[TACTICAL_SYMBOLS]" in content
    assert "at_hedgehog" in content
    assert "minefield_at" in content
    assert "ALPHA" in content


def test_symbols_roundtrip(tmp_path):
    m = _map_with_symbols()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = tmp_path / "sym.icmap"
    write_icmap(str(path), m, smoothed)

    loaded = read_icmap(str(path))
    assert len(loaded.tactical_symbols) == 5
    by_id = {s.symbol_id: s for s in loaded.tactical_symbols}
    assert set(by_id) == {"at_hedgehog", "dragon_teeth", "minefield_at", "minefield_ap", "abatis"}
    assert abs(by_id["minefield_at"].radius_m - 30.0) < 0.001
    assert by_id["minefield_at"].team == "ALPHA"


def test_symbols_sorted_by_sector(tmp_path):
    m = IronCoreMap(name="Sort", half_width_m=1000, half_height_m=1000, height_step_m=25)
    m.tactical_symbols = [
        TacticalSymbol("at_hedgehog", 800.0, 800.0),
        TacticalSymbol("at_hedgehog", -800.0, -800.0),
        TacticalSymbol("at_hedgehog", 0.0, 0.0),
    ]
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = tmp_path / "sorted.icmap"
    write_icmap(str(path), m, smoothed)

    in_sec = False
    sec_ids = []
    for line in path.read_text().splitlines():
        if line.strip() == "[TACTICAL_SYMBOLS]":
            in_sec = True
            continue
        if in_sec and line.startswith("["):
            break
        if in_sec and line and not line.startswith("#"):
            sec_ids.append(int(line.split(",")[0]))
    assert sec_ids == sorted(sec_ids)


def test_render_with_symbols_creates_png(tmp_path):
    m = _map_with_symbols()
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = str(tmp_path / "tactical.png")
    render_tactical_2d_png(path, m, smoothed, size_px=256)
    assert os.path.getsize(path) > 1000


def test_symbols_affect_rendering(tmp_path):
    m1 = IronCoreMap(name="NoSym", half_width_m=500, half_height_m=500, height_step_m=25)
    m1.heightmap[:] = 3.0
    m1.tactical_symbols = []

    m2 = IronCoreMap(name="WithSym", half_width_m=500, half_height_m=500, height_step_m=25)
    m2.heightmap[:] = 3.0
    m2.tactical_symbols = [
        TacticalSymbol("minefield_at", 0.0, 0.0, 100.0, 0.0, "ALPHA"),
        TacticalSymbol("at_hedgehog", -150.0, -150.0, 0.0, 0.0, ""),
        TacticalSymbol("abatis", 0.0, 150.0, 80.0, 0.0, ""),
    ]

    p1 = str(tmp_path / "no.png")
    p2 = str(tmp_path / "with.png")
    render_tactical_2d_png(p1, m1, smooth_shorelines(m1.heightmap, 25.0), size_px=256)
    render_tactical_2d_png(p2, m2, smooth_shorelines(m2.heightmap, 25.0), size_px=256)
    assert os.path.getsize(p1) != os.path.getsize(p2)


def test_unknown_symbol_id_does_not_crash(tmp_path):
    m = IronCoreMap(name="Future", half_width_m=250, half_height_m=250, height_step_m=25)
    m.heightmap[:] = 3.0
    m.tactical_symbols = [TacticalSymbol("future_symbol_x", 0.0, 0.0, 20.0, 0.0, "")]
    smoothed = smooth_shorelines(m.heightmap, 25.0)
    path = str(tmp_path / "future.png")
    render_tactical_2d_png(path, m, smoothed, size_px=128)
    assert os.path.getsize(path) > 0
