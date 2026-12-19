"""Построение мешей из IronCoreMap. БЕЗ OpenGL — только numpy.

Тестируется без GL-контекста: возвращает MeshData с interleaved-массивами
и layout-описанием. GL-загрузка — в viewport.py.

GLB-загрузчик: `_load_glb_mesh` (trimesh) — используется для сосен
(pine_tree_lod0.glb) и других .glb-моделей. Кэш: `_GLB_CACHE`.
"""
import math
import os
import sys
from dataclasses import dataclass, field
from typing import List, Tuple

import numpy as np

# Layout: [(location, component_count), ...]
TERRAIN_LAYOUT = [(0, 3), (1, 3), (2, 2)]   # pos, normal, uv
WATER_LAYOUT = [(0, 3), (1, 1)]              # pos, bed_y
OBJECT_LAYOUT = [(0, 3), (1, 3), (2, 3)]     # pos, normal, color


@dataclass
class MeshData:
    """Interleaved float32-данные + layout для GL-атрибутов."""
    vertices: np.ndarray = field(default_factory=lambda: np.zeros((0, 0), dtype=np.float32))
    layout: List[Tuple[int, int]] = field(default_factory=list)

    @property
    def vertex_count(self) -> int:
        if self.vertices.size == 0:
            return 0
        stride = sum(c for _, c in self.layout)
        return int(self.vertices.size // stride)


def _sample_ground_y(heightmap: np.ndarray, hw: float, hh: float, step: float, x_m: float, y_m: float) -> float:
    rows, cols = heightmap.shape
    col_f = (x_m + hw) / step
    row_f = (y_m + hh) / step
    c0 = int(np.clip(math.floor(col_f), 0, cols - 2))
    r0 = int(np.clip(math.floor(row_f), 0, rows - 2))
    tx = float(np.clip(col_f - c0, 0.0, 1.0))
    ty = float(np.clip(row_f - r0, 0.0, 1.0))
    z00 = float(heightmap[r0, c0])
    z10 = float(heightmap[r0, c0 + 1])
    z01 = float(heightmap[r0 + 1, c0])
    z11 = float(heightmap[r0 + 1, c0 + 1])
    return (z00 * (1 - tx) + z10 * tx) * (1 - ty) + (z01 * (1 - tx) + z11 * tx) * ty


def build_terrain_mesh(heightmap: np.ndarray, hw: float, hh: float, step: float) -> MeshData:
    rows, cols = heightmap.shape
    xs = np.linspace(-hw, hw, cols, dtype=np.float32)
    zs = np.linspace(hh, -hh, rows, dtype=np.float32)
    gx, gz = np.meshgrid(xs, zs)
    gy = heightmap.astype(np.float32)

    us = np.linspace(0.0, 1.0, cols, dtype=np.float32)
    vs = np.linspace(0.0, 1.0, rows, dtype=np.float32)
    gu, gv = np.meshgrid(us, vs)

    dy_dz, dy_dx = np.gradient(gy, -step, step)
    nx, ny, nz = -dy_dx, np.ones_like(gy), -dy_dz
    n_len = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / n_len, ny / n_len, nz / n_len

    verts: List[float] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            for rr, cc in ((r, c), (r, c + 1), (r + 1, c + 1), (r, c), (r + 1, c + 1), (r + 1, c)):
                verts.extend([
                    float(gx[rr, cc]), float(gy[rr, cc]), float(gz[rr, cc]),
                    float(nx[rr, cc]), float(ny[rr, cc]), float(nz[rr, cc]),
                    float(gu[rr, cc]), float(gv[rr, cc]),
                ])
    return MeshData(vertices=np.array(verts, dtype=np.float32), layout=TERRAIN_LAYOUT)


def build_water_mesh(heightmap: np.ndarray, hw: float, hh: float, step: float) -> MeshData:
    rows, cols = heightmap.shape
    xs = np.linspace(-hw, hw, cols, dtype=np.float32)
    zs = np.linspace(hh, -hh, rows, dtype=np.float32)
    gx, gz = np.meshgrid(xs, zs)
    gy = heightmap.astype(np.float32)

    verts: List[float] = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            for rr, cc in ((r, c), (r, c + 1), (r + 1, c + 1), (r, c), (r + 1, c + 1), (r + 1, c)):
                verts.extend([
                    float(gx[rr, cc]), 0.0, float(gz[rr, cc]),
                    float(gy[rr, cc]),
                ])
    return MeshData(vertices=np.array(verts, dtype=np.float32), layout=WATER_LAYOUT)


def _append_box(
    out: List[float],
    cx: float, by: float, cz: float,
    w: float, h: float, l: float,
    yaw_deg: float, color: Tuple[float, float, float],
) -> None:
    hw, hl = w * 0.5, l * 0.5
    rad = math.radians(-yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def rot(lx: float, lz: float) -> Tuple[float, float]:
        return cx + lx * ca - lz * sa, cz + lx * sa + lz * ca

    p00, p10 = rot(-hw, -hl), rot(hw, -hl)
    p11, p01 = rot(hw, hl), rot(-hw, hl)
    y0, y1 = by, by + h

    faces = (
        ((p00[0], y0, p00[1]), (p10[0], y0, p10[1]), (p10[0], y1, p10[1]), (p00[0], y1, p00[1])),
        ((p10[0], y0, p10[1]), (p11[0], y0, p11[1]), (p11[0], y1, p11[1]), (p10[0], y1, p10[1])),
        ((p11[0], y0, p11[1]), (p01[0], y0, p01[1]), (p01[0], y1, p01[1]), (p11[0], y1, p11[1])),
        ((p01[0], y0, p01[1]), (p00[0], y0, p00[1]), (p00[0], y1, p00[1]), (p01[0], y1, p01[1])),
        ((p00[0], y1, p00[1]), (p10[0], y1, p10[1]), (p11[0], y1, p11[1]), (p01[0], y1, p01[1])),
    )
    for v0, v1, v2, v3 in faces:
        e1 = np.subtract(v1, v0)
        e2 = np.subtract(v2, v0)
        n = np.cross(e1, e2)
        ln = np.linalg.norm(n)
        n = (n / ln) if ln > 1e-6 else np.array([0.0, 1.0, 0.0])
        for v in (v0, v1, v2, v0, v2, v3):
            out.extend([
                v[0], v[1], v[2],
                float(n[0]), float(n[1]), float(n[2]),
                color[0], color[1], color[2],
            ])


ASSET_COLORS = {
    "brick_house":     (0.64, 0.28, 0.22),
    "barn_wood":       (0.48, 0.34, 0.20),
    "concrete_bunker": (0.45, 0.47, 0.48),
    "ruins_wall":      (0.50, 0.46, 0.42),
    "factory_hangar":  (0.32, 0.38, 0.44),
    "granite_rock":    (0.42, 0.41, 0.40),
}


# Кэш загруженных .glb
_GLB_CACHE: dict = {}


def _load_glb_mesh(filepath: str):
    """Загружает .glb в MeshData (pos + normal + color). Кэширует.

    Возвращает None при ошибке или отсутствии файла — вызывающая сторона
    должна сделать fallback на примитивы.
    """
    if filepath in _GLB_CACHE:
        return _GLB_CACHE[filepath]

    if not os.path.exists(filepath):
        _GLB_CACHE[filepath] = None
        return None

    try:
        import trimesh

        scene = trimesh.load(filepath, force="mesh")
        if isinstance(scene, trimesh.Scene):
            mesh = scene.dump(concatenate=True)
        else:
            mesh = scene

        if len(mesh.vertices) == 0:
            _GLB_CACHE[filepath] = None
            return None

        vertices = mesh.vertices.astype(np.float32)
        if hasattr(mesh, "vertex_normals") and len(mesh.vertex_normals) > 0:
            normals = mesh.vertex_normals.astype(np.float32)
        else:
            normals = np.zeros_like(vertices)

        # Цвета: эвристика по радиусу от оси.
        # Ствол тонкий (r<0.6) — коричневый, крона — зелёная.
        n = len(vertices)
        colors = np.zeros((n, 3), dtype=np.float32)
        for i in range(n):
            r_horiz = math.hypot(float(vertices[i, 0]), float(vertices[i, 2]))
            if r_horiz < 0.6:
                colors[i] = (0.35, 0.22, 0.12)
            else:
                colors[i] = (0.15, 0.35, 0.18)

        interleaved = np.hstack((vertices, normals, colors)).astype(np.float32)
        faces = mesh.faces.flatten()
        out_verts = interleaved[faces]

        result = MeshData(vertices=out_verts, layout=OBJECT_LAYOUT)
        _GLB_CACHE[filepath] = result
        return result
    except Exception as e:
        print(f"[mesh_builder] GLB load failed: {filepath}: {e}", file=sys.stderr)
        _GLB_CACHE[filepath] = None
        return None


def _append_mesh_transformed(
    out: list, mesh, tx: float, ty: float, tz: float,
    scale: float, yaw_deg: float,
) -> None:
    """Добавляет MeshData с трансформацией: масштаб + поворот по Y + перенос."""
    if mesh is None or mesh.vertex_count == 0:
        return

    v = mesh.vertices.reshape(-1, 9)
    pos = v[:, 0:3] * float(scale)
    nor = v[:, 3:6]
    col = v[:, 6:9]

    rad = math.radians(-yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
    rx = x * ca - z * sa
    rz = x * sa + z * ca

    nx, ny, nz = nor[:, 0], nor[:, 1], nor[:, 2]
    rnx = nx * ca - nz * sa
    rnz = nx * sa + nz * ca

    fx = rx + tx
    fy = y + ty
    fz = rz + tz

    for i in range(len(v)):
        out.extend([
            float(fx[i]), float(fy[i]), float(fz[i]),
            float(rnx[i]), float(ny[i]), float(rnz[i]),
            float(col[i, 0]), float(col[i, 1]), float(col[i, 2]),
        ])


def build_objects_mesh(map_obj) -> MeshData:
    """Все объекты (укрытия, деревья, КП) в одном буфере."""
    out: List[float] = []
    hw = float(map_obj.half_width_m)
    hh = float(map_obj.half_height_m)
    step = float(map_obj.height_step_m)

    for obs in map_obj.obstacles:
        by = _sample_ground_y(map_obj.heightmap, hw, hh, step, obs.center_x_m, obs.center_y_m)
        color = ASSET_COLORS.get(obs.asset_id, (0.55, 0.35, 0.28))
        wall_h = obs.height_m * 0.72
        _append_box(
            out, obs.center_x_m, by - 2.0, -obs.center_y_m,
            obs.width_m, wall_h + 2.0, obs.length_m, obs.yaw_deg, color,
        )
        roof_col = (0.32, 0.18, 0.14) if "house" in obs.asset_id else (0.28, 0.30, 0.32)
        _append_box(
            out, obs.center_x_m, by + wall_h, -obs.center_y_m,
            obs.width_m * 0.82, obs.height_m * 0.28, obs.length_m * 0.88,
            obs.yaw_deg, roof_col,
        )

    # --- Загрузка GLB-сосны (кэш) ---
    _root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
    pine_path = os.path.join(_root, "data", "assets", "models", "env", "pine_tree_lod0.glb")
    pine_mesh = _load_glb_mesh(pine_path)

    rng = np.random.default_rng(42)
    for veg in map_obj.vegetation:
        n = int(np.clip((veg.radius_m / 10.0) * veg.tree_density * 3, 5, 15))
        for _ in range(n):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(0, veg.radius_m * 0.88)
            tx = veg.center_x_m + math.cos(ang) * dist
            ty = veg.center_y_m + math.sin(ang) * dist
            by = _sample_ground_y(map_obj.heightmap, hw, hh, step, tx, ty)
            yaw = float(rng.uniform(0, 360))
            scale = float(rng.uniform(0.8, 1.3))

            if pine_mesh is not None:
                _append_mesh_transformed(out, pine_mesh, tx, by, -ty, scale, yaw)
            else:
                tree_h = float(rng.uniform(8.0, 15.0)) * scale
                _append_box(out, tx, by, -ty, 1.3, tree_h * 0.30, 1.3, 0.0, (0.30, 0.20, 0.12))
                _append_box(out, tx, by + tree_h * 0.28, -ty, 6.5, tree_h * 0.40, 6.5, yaw, (0.12, 0.28, 0.13))
                _append_box(out, tx, by + tree_h * 0.65, -ty, 3.8, tree_h * 0.35, 3.8, yaw, (0.16, 0.34, 0.16))

    for cp in map_obj.capture_points:
        by = _sample_ground_y(map_obj.heightmap, hw, hh, step, cp.x_m, cp.y_m)
        _append_box(out, cp.x_m, by, -cp.y_m, 4.0, 12.0, 4.0, 45.0, (0.92, 0.68, 0.12))

    if not out:
        return MeshData(vertices=np.zeros((1, 9), dtype=np.float32), layout=OBJECT_LAYOUT)
    return MeshData(vertices=np.array(out, dtype=np.float32), layout=OBJECT_LAYOUT)


def build_sky_mesh() -> MeshData:
    """Огромная сфера для скайбокса."""
    try:
        import trimesh
        sphere = trimesh.creation.icosphere(subdivisions=3, radius=5000.0)
        vertices = sphere.vertices.astype(np.float32)
    except Exception:
        # Fallback: простая UV-сфера (без trimesh)
        vertices = _fallback_sky_sphere(radius=5000.0, segments=32)

    n = len(vertices)
    normals = np.zeros((n, 3), dtype=np.float32)
    colors = np.ones((n, 3), dtype=np.float32)
    interleaved = np.hstack((vertices, normals, colors))

    if 'sphere' in dir():
        try:
            faces = sphere.faces.flatten()
            out_verts = interleaved[faces]
            return MeshData(vertices=out_verts.astype(np.float32), layout=OBJECT_LAYOUT)
        except Exception:
            pass

    return MeshData(vertices=interleaved.astype(np.float32), layout=OBJECT_LAYOUT)


def _fallback_sky_sphere(radius: float, segments: int) -> np.ndarray:
    """UV-сфера (без trimesh). Возвращает (N, 3) вершины."""
    verts = []
    for i in range(segments + 1):
        theta = math.pi * i / segments
        for j in range(segments + 1):
            phi = 2 * math.pi * j / segments
            x = radius * math.sin(theta) * math.cos(phi)
            y = radius * math.cos(theta)
            z = radius * math.sin(theta) * math.sin(phi)
            verts.append([x, y, z])
    return np.array(verts, dtype=np.float32)
