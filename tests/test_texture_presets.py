"""texture_presets: скан tool_dir → bundles, fallback, фильтр `_*`."""
import json

from core.domain import texture_presets as tp


def _make_bundle(tool_dir, folder, with_albedo=True, **files):
    d = tool_dir / folder
    d.mkdir()
    if with_albedo:
        (d / "albedo.png").write_bytes(b"\x89PNG")
    for name in files:
        (d / f"{name}.png").write_bytes(b"")
    return d


def _make_tool(root, tool_name, surface_type=None, items=None):
    tool_dir = root / tool_name
    tool_dir.mkdir()
    meta = {"items": items or {}}
    if surface_type is not None:
        meta["surface_type"] = surface_type
    (tool_dir / "preset.json").write_text(json.dumps(meta))
    return tool_dir


def test_scan_single_tool_multiple_bundles(tmp_path):
    tool_dir = _make_tool(tmp_path, "terrain_grass", 1, {
        "grass_ground_2k": {"display_name": "Луг", "tile_size_m": 8.0},
        "sparse_grass_2k": {"display_name": "Сухая", "tile_size_m": 6.0, "url": "https://x"},
    })
    _make_bundle(tool_dir, "grass_ground_2k")
    _make_bundle(tool_dir, "sparse_grass_2k")

    tp.load_all(tmp_path)
    bundles = tp.list_bundles(1)
    assert len(bundles) == 2
    by_name = {b.folder_name: b for b in bundles}
    assert by_name["grass_ground_2k"].display_name == "Луг"
    assert by_name["sparse_grass_2k"].url == "https://x"


def test_fallback_uses_folder_name_when_not_in_preset(tmp_path):
    tool_dir = _make_tool(tmp_path, "terrain_grass", 1, {"known": {"display_name": "Известный"}})
    _make_bundle(tool_dir, "known")
    _make_bundle(tool_dir, "unknown_dir")

    tp.load_all(tmp_path)
    bundles = {b.folder_name: b for b in tp.list_bundles(1)}
    assert bundles["unknown_dir"].display_name == "unknown_dir"
    assert bundles["unknown_dir"].tile_size_m == 8.0


def test_dir_without_albedo_is_skipped(tmp_path):
    tool_dir = _make_tool(tmp_path, "terrain_grass", 1, {})
    _make_bundle(tool_dir, "broken", with_albedo=False)
    tp.load_all(tmp_path)
    assert tp.list_bundles(1) == []


def test_tool_without_surface_type_is_ignored(tmp_path):
    tool_dir = _make_tool(tmp_path, "no_type", surface_type=None)
    _make_bundle(tool_dir, "b")
    tp.load_all(tmp_path)
    assert tp.list_tools() == []


def test_underscore_dirs_are_skipped(tmp_path):
    tool_dir = _make_tool(tmp_path, "terrain_grass", 1, {})
    _make_bundle(tool_dir, "b")
    arch = tmp_path / "_archive"
    arch.mkdir()
    (arch / "preset.json").write_text(json.dumps({"surface_type": 1}))
    _make_bundle(tool_dir, "_draft")

    tp.load_all(tmp_path)
    names = [b.folder_name for b in tp.list_bundles(1)]
    assert names == ["b"]
    assert tp.get_tool("_archive") is None


def test_first_bundle_is_deterministic(tmp_path):
    tool_dir = _make_tool(tmp_path, "terrain_grass", 1, {"b2": {}, "a1": {}})
    _make_bundle(tool_dir, "b2")
    _make_bundle(tool_dir, "a1")
    tp.load_all(tmp_path)
    assert tp.first_bundle(1).folder_name == "a1"


def test_get_bundle_by_name(tmp_path):
    tool_dir = _make_tool(tmp_path, "terrain_grass", 1, {"grass_ground_2k": {"display_name": "X"}})
    _make_bundle(tool_dir, "grass_ground_2k")
    tp.load_all(tmp_path)
    assert tp.get_bundle(1, "grass_ground_2k").display_name == "X"
    assert tp.get_bundle(1, "nonexistent") is None


def test_optional_maps(tmp_path):
    tool_dir = _make_tool(tmp_path, "terrain_grass", 1, {"b": {}})
    _make_bundle(tool_dir, "b")
    tp.load_all(tmp_path)
    b = tp.get_bundle(1, "b")
    assert not b.has_normal()
    assert not b.has_ao()

    (tool_dir / "b" / "normal.png").write_bytes(b"")
    (tool_dir / "b" / "ao.png").write_bytes(b"")
    tp.load_all(tmp_path)
    b = tp.get_bundle(1, "b")
    assert b.has_normal()
    assert b.has_ao()


def test_two_tools_two_surface_types(tmp_path):
    g = _make_tool(tmp_path, "terrain_grass", 1, {"a": {}})
    d = _make_tool(tmp_path, "terrain_dirt", 3, {"b": {}})
    _make_bundle(g, "a")
    _make_bundle(d, "b")

    tp.load_all(tmp_path)
    assert len(tp.list_bundles(1)) == 1
    assert len(tp.list_bundles(3)) == 1
    assert tp.get_tool_by_surface(1).name == "terrain_grass"
    assert tp.get_tool_by_surface(3).name == "terrain_dirt"
