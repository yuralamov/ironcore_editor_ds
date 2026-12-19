"""MapViewport3D: QOpenGLWidget с чистым lifecycle.

Возможности:
  * юниформы кэшируются в CompiledProgram;
  * rebuild мешей — только при dirty-флаге;
  * cleanup в shutdown() / closeEvent();
  * try/except при компиляции шейдеров → fallback-рендер;
  * небо: sky_presets (панорама 2:1, без мипмапов);
  * материалы поверхностей: texture_presets или surface_fill_presets;
  * 3 вида камеры: orbit / commander / gunner;
  * WASD — движение по горизонтали, стрелки — поворот и наклон.
"""
import math
import os
import sys
from typing import Optional

import numpy as np
from OpenGL import GL
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from core.render.qt_context import ensure_qt_app
from ui.viewport.base import CameraState
from ui.viewport.gl.mesh_builder import (
    MeshData, build_objects_mesh, build_terrain_mesh,
    build_water_mesh, build_sky_mesh,
)
from ui.viewport.gl.shaders import CompiledProgram, compile_program, delete_program
from ui.viewport.gl.shaders_strings import (
    OBJECT_FRAG, OBJECT_VERT, TERRAIN_FRAG, TERRAIN_VERT,
    WATER_FRAG, WATER_VERT, SKY_FRAG, SKY_VERT,
)
from ui.viewport.gl.viewport_math import look_at, perspective


class _GLMesh:
    """VAO + VBO + число вершин."""
    __slots__ = ("vao", "vbo", "count")

    def __init__(self):
        self.vao = 0
        self.vbo = 0
        self.count = 0

    def destroy(self) -> None:
        if self.vbo:
            GL.glDeleteBuffers(1, [self.vbo])
        if self.vao:
            GL.glDeleteVertexArrays(1, [self.vao])
        self.vao = 0
        self.vbo = 0
        self.count = 0


class MapViewport3D(QOpenGLWidget):
    """3D-вьюпорт."""

    def __init__(self, map_data, parent=None):
        super().__init__(parent)
        ensure_qt_app()
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(500, 400)

        self._map = map_data
        self._camera = CameraState()
        self._view_mode = "orbit"

        # GPU-объекты
        self._prog_terrain: Optional[CompiledProgram] = None
        self._prog_water: Optional[CompiledProgram] = None
        self._prog_object: Optional[CompiledProgram] = None
        self._prog_sky: Optional[CompiledProgram] = None
        self._mesh_terrain = _GLMesh()
        self._mesh_water = _GLMesh()
        self._mesh_objects = _GLMesh()
        self._mesh_sky = _GLMesh()
        self._tex_splat = 0
        self._tex_sky = 0
        self._tex_grass_albedo = 0
        self._tex_grass_normal = 0

        # Активный материал
        self._active_surface_type = 1
        self._active_bundle_key = ""
        self._active_tile_size = 8.0
        self._active_sky_asset = ""

        self._mesh_dirty = True
        self._gl_ready = False
        self._gl_error: Optional[str] = None
        self._time_sec = 0.0

        self._last_pos = QPointF()
        self._mouse_btn = Qt.NoButton

    # ---- Внешний API ----

    def set_map(self, map_obj) -> None:
        self._map = map_obj
        self.mark_dirty()

    @property
    def map_data(self):
        return self._map

    @map_data.setter
    def map_data(self, value):
        self.set_map(value)

    def mark_dirty(self) -> None:
        self._mesh_dirty = True
        self.update()

    def set_camera(self, camera: CameraState) -> None:
        self._camera = camera
        self.update()

    def set_view_mode(self, mode: str) -> None:
        """Режим камеры: orbit | commander | gunner."""
        if mode not in ("orbit", "commander", "gunner"):
            mode = "orbit"
        self._view_mode = mode
        if mode == "orbit":
            if self._camera.distance < 10.0:
                self._camera.distance = 850.0
            self._camera.pitch_deg = 38.0
        else:
            self._camera.distance = 0.0
            self._camera.pitch_deg = 0.0
        self.update()

    def set_active_texture(self, surface_type: int, bundle_key: str) -> None:
        """Активный материал. Поддерживает ключи surface_fill и texture_presets."""
        from core.domain import surface_fill_presets, texture_presets

        self._active_surface_type = surface_type
        self._active_bundle_key = bundle_key

        tile = 8.0
        fill = surface_fill_presets.get_preset(bundle_key) if bundle_key else None
        if fill:
            tile = fill.tile_size_m
        else:
            bundle = texture_presets.get_bundle(surface_type, bundle_key)
            if bundle is None:
                bundle = texture_presets.first_bundle(surface_type)
            if bundle:
                tile = bundle.tile_size_m
        self._active_tile_size = tile

        if self._gl_ready:
            try:
                self.makeCurrent()
                self._build_textures()
            finally:
                self.doneCurrent()
        self.update()

    def set_active_sky(self, asset_key: str) -> None:
        """Активное небо (ключ из sky/preset.json)."""
        self._active_sky_asset = asset_key or ""
        if self._gl_ready:
            try:
                self.makeCurrent()
                self._reload_sky_texture()
            finally:
                self.doneCurrent()
        self.update()

    def shutdown(self) -> None:
        if not self._gl_ready:
            return
        try:
            self.makeCurrent()
        except Exception:
            return
        self._destroy_mesh(self._mesh_terrain)
        self._destroy_mesh(self._mesh_water)
        self._destroy_mesh(self._mesh_objects)
        self._destroy_mesh(self._mesh_sky)
        for tex_attr in ("_tex_splat", "_tex_sky",
                         "_tex_grass_albedo", "_tex_grass_normal"):
            tex = getattr(self, tex_attr, 0)
            if tex:
                try:
                    GL.glDeleteTextures([tex])
                except Exception:
                    pass
                setattr(self, tex_attr, 0)
        for prog in (self._prog_terrain, self._prog_water,
                     self._prog_object, self._prog_sky):
            if prog is not None:
                delete_program(prog)
        self._prog_terrain = self._prog_water = self._prog_object = self._prog_sky = None
        self._gl_ready = False

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)

    # ---- OpenGL lifecycle ----

    def initializeGL(self) -> None:
        try:
            GL.glEnable(GL.GL_DEPTH_TEST)
            GL.glEnable(GL.GL_BLEND)
            GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)

            self._prog_terrain = compile_program(TERRAIN_VERT, TERRAIN_FRAG, "terrain")
            self._prog_water = compile_program(WATER_VERT, WATER_FRAG, "water")
            self._prog_object = compile_program(OBJECT_VERT, OBJECT_FRAG, "object")
            self._prog_sky = compile_program(SKY_VERT, SKY_FRAG, "sky")

            self._gl_ready = True
            self._gl_error = None
            self._rebuild_meshes()
        except Exception as e:
            self._gl_error = str(e)
            print(f"[viewport3d] GL initialization failed:\n{e}", file=sys.stderr)
            self._gl_ready = False

    def paintGL(self) -> None:
        if not self._gl_ready:
            self._paint_fallback()
            return

        if self._mesh_dirty:
            try:
                self._rebuild_meshes()
            except Exception as e:
                self._gl_error = f"rebuild failed: {e}"
                print(f"[viewport3d] mesh rebuild failed:\n{e}", file=sys.stderr)
                self._paint_fallback()
                return
        self._time_sec += 0.03

        is_winter = 1 if getattr(self._map, "season", "SUMMER") == "WINTER" else 0
        if is_winter:
            GL.glClearColor(0.78, 0.83, 0.89, 1.0)
        else:
            GL.glClearColor(0.68, 0.76, 0.84, 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)

        # --- Камера ---
        ground_y = self._sample_ground_y(self._camera.target_x, -self._camera.target_z)
        target_y = max(0.0, ground_y)
        yaw_r = math.radians(self._camera.yaw_deg)
        pitch_r = math.radians(self._camera.pitch_deg)

        if self._view_mode == "orbit":
            eye_x = self._camera.target_x + self._camera.distance * math.cos(pitch_r) * math.cos(yaw_r)
            eye_y = target_y + self._camera.distance * math.sin(pitch_r)
            eye_z = self._camera.target_z + self._camera.distance * math.cos(pitch_r) * math.sin(yaw_r)
            eye = np.array([eye_x, eye_y, eye_z], dtype=np.float32)
            target = np.array([self._camera.target_x, target_y, self._camera.target_z], dtype=np.float32)
        else:
            eye_height = 2.5 if self._view_mode == "commander" else 2.3
            eye = np.array([
                self._camera.target_x,
                target_y + eye_height,
                self._camera.target_z,
            ], dtype=np.float32)
            look_dist = 100.0
            lx = self._camera.target_x + math.cos(pitch_r) * math.cos(yaw_r) * look_dist
            ly = target_y + eye_height + math.sin(pitch_r) * look_dist
            lz = self._camera.target_z - math.sin(yaw_r) * math.cos(pitch_r) * look_dist
            target = np.array([lx, ly, lz], dtype=np.float32)

        proj = perspective(55.0, self.width() / max(1.0, float(self.height())), 1.0, 6000.0)
        view = look_at(eye, target, np.array([0.0, 1.0, 0.0], dtype=np.float32))
        mvp = (proj @ view).T.astype(np.float32)

        sun_dir = np.array([0.55, 0.72, 0.42], dtype=np.float32)
        fog_density = (
            0.00075 if getattr(self._map, "default_weather", "CLEAR") == "FOG"
            else 0.00028
        )

        # --- Небо ---
        if self._prog_sky is not None and self._mesh_sky.count > 0 and self._tex_sky:
            forward = (target - eye).astype(np.float32)
            view_sky = look_at(
                np.array([0.0, 0.0, 0.0], dtype=np.float32),
                forward,
                np.array([0.0, 1.0, 0.0], dtype=np.float32),
            )
            view_proj_sky = (proj @ view_sky).T.astype(np.float32)

            GL.glDisable(GL.GL_DEPTH_TEST)
            GL.glDepthMask(GL.GL_FALSE)

            GL.glUseProgram(self._prog_sky.handle)
            GL.glUniformMatrix4fv(
                self._prog_sky.loc("uViewProj"), 1, GL.GL_FALSE, view_proj_sky
            )
            GL.glActiveTexture(GL.GL_TEXTURE0)
            GL.glBindTexture(GL.GL_TEXTURE_2D, self._tex_sky)
            GL.glUniform1i(self._prog_sky.loc("uSkyTex"), 0)
            GL.glBindVertexArray(self._mesh_sky.vao)
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, self._mesh_sky.count)
            GL.glBindVertexArray(0)

            GL.glDepthMask(GL.GL_TRUE)
            GL.glEnable(GL.GL_DEPTH_TEST)

        # --- Террейн / объекты / вода ---
        self._draw_terrain(mvp, sun_dir, eye, is_winter, fog_density)
        self._draw_objects(mvp, sun_dir, eye, is_winter, fog_density)
        self._draw_water(mvp, sun_dir, eye, is_winter, fog_density)

        GL.glBindVertexArray(0)

    def _paint_fallback(self) -> None:
        try:
            GL.glClearColor(0.15, 0.15, 0.15, 1.0)
            GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        except Exception:
            pass
        painter = QPainter(self)
        painter.setPen(Qt.white)
        painter.drawText(
            self.rect(), Qt.AlignCenter,
            f"3D недоступно: {self._gl_error or 'GL initialization failed'}"
        )
        painter.end()

    # ---- Отрисовка ----

    def _draw_terrain(self, mvp, sun_dir, eye, is_winter, fog_density):
        prog = self._prog_terrain
        if prog is None or self._mesh_terrain.count == 0:
            return
        GL.glUseProgram(prog.handle)
        GL.glUniformMatrix4fv(prog.loc("uMVP"), 1, GL.GL_FALSE, mvp)
        GL.glUniform3fv(prog.loc("uSunDir"), 1, sun_dir)
        GL.glUniform3fv(prog.loc("uCameraPos"), 1, eye)
        GL.glUniform1i(prog.loc("uIsWinter"), is_winter)
        GL.glUniform1f(prog.loc("uFogDensity"), fog_density)
        GL.glUniform1f(prog.loc("uTileSize"), float(self._active_tile_size))

        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._tex_splat)
        GL.glUniform1i(prog.loc("uSplatTex"), 0)

        GL.glActiveTexture(GL.GL_TEXTURE1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._tex_grass_albedo)
        GL.glUniform1i(prog.loc("uGrassAlbedo"), 1)

        GL.glActiveTexture(GL.GL_TEXTURE2)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._tex_grass_normal)
        GL.glUniform1i(prog.loc("uGrassNormal"), 2)

        GL.glBindVertexArray(self._mesh_terrain.vao)
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, self._mesh_terrain.count)

    def _draw_objects(self, mvp, sun_dir, eye, is_winter, fog_density):
        prog = self._prog_object
        if prog is None or self._mesh_objects.count == 0:
            return
        GL.glUseProgram(prog.handle)
        GL.glUniformMatrix4fv(prog.loc("uMVP"), 1, GL.GL_FALSE, mvp)
        GL.glUniform3fv(prog.loc("uSunDir"), 1, sun_dir)
        GL.glUniform3fv(prog.loc("uCameraPos"), 1, eye)
        GL.glUniform1i(prog.loc("uIsWinter"), is_winter)
        GL.glUniform1f(prog.loc("uFogDensity"), fog_density)
        GL.glBindVertexArray(self._mesh_objects.vao)
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, self._mesh_objects.count)

    def _draw_water(self, mvp, sun_dir, eye, is_winter, fog_density):
        prog = self._prog_water
        if prog is None or self._mesh_water.count == 0:
            return
        GL.glUseProgram(prog.handle)
        GL.glUniformMatrix4fv(prog.loc("uMVP"), 1, GL.GL_FALSE, mvp)
        GL.glUniform3fv(prog.loc("uSunDir"), 1, sun_dir)
        GL.glUniform3fv(prog.loc("uCameraPos"), 1, eye)
        GL.glUniform1i(prog.loc("uIsWinter"), is_winter)
        GL.glUniform1f(prog.loc("uTime"), self._time_sec)
        GL.glUniform1f(prog.loc("uFogDensity"), fog_density)
        GL.glBindVertexArray(self._mesh_water.vao)
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, self._mesh_water.count)

    # ---- Сборка мешей и текстуры ----

    def _rebuild_meshes(self) -> None:
        if not self._gl_ready or self._map is None:
            return

        hw = float(self._map.half_width_m)
        hh = float(self._map.half_height_m)
        step = float(self._map.height_step_m)

        terrain = build_terrain_mesh(self._map.heightmap, hw, hh, step)
        water = build_water_mesh(self._map.heightmap, hw, hh, step)
        objects = build_objects_mesh(self._map)
        sky = build_sky_mesh()

        self._upload(self._mesh_terrain, terrain)
        self._upload(self._mesh_water, water)
        self._upload(self._mesh_objects, objects)
        self._upload(self._mesh_sky, sky)

        self._build_splat_texture(1024)
        if not self._tex_grass_albedo:
            self._build_textures()

        self._mesh_dirty = False

    def _upload(self, target: _GLMesh, mesh: MeshData) -> None:
        target.destroy()
        if mesh.vertex_count == 0:
            return
        target.vao = GL.glGenVertexArrays(1)
        target.vbo = GL.glGenBuffers(1)
        GL.glBindVertexArray(target.vao)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, target.vbo)
        data = mesh.vertices.astype(np.float32, copy=False)
        GL.glBufferData(GL.GL_ARRAY_BUFFER, data.nbytes, data, GL.GL_STATIC_DRAW)
        stride = sum(c for _, c in mesh.layout) * 4
        offset = 0
        for loc, count in mesh.layout:
            GL.glEnableVertexAttribArray(loc)
            GL.glVertexAttribPointer(
                loc, count, GL.GL_FLOAT, GL.GL_FALSE, stride,
                GL.ctypes.c_void_p(offset),
            )
            offset += count * 4
        target.count = mesh.vertex_count
        GL.glBindVertexArray(0)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)

    def _build_textures(self) -> None:
        from core.domain import surface_fill_presets, texture_presets

        def _load_tex(path: str, wrap_s=GL.GL_REPEAT, wrap_t=GL.GL_REPEAT,
                      use_mipmaps=True, fallback_color=(128, 128, 128, 255)):
            if path and os.path.exists(path):
                img = QImage(path).convertToFormat(QImage.Format_RGBA8888)
            else:
                img = QImage(1, 1, QImage.Format_RGBA8888)
                img.fill(QColor(*fallback_color))
            if img.isNull():
                img = QImage(1, 1, QImage.Format_RGBA8888)
                img.fill(QColor(*fallback_color))
            w, h = img.width(), img.height()
            data = np.frombuffer(img.constBits(), dtype=np.uint8).reshape((h, w, 4))
            tex = GL.glGenTextures(1)
            GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
            if use_mipmaps:
                GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR_MIPMAP_LINEAR)
            else:
                GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, wrap_s)
            GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, wrap_t)
            GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, w, h, 0,
                            GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
            if use_mipmaps and w > 1:
                GL.glGenerateMipmap(GL.GL_TEXTURE_2D)
            return tex, data

        if not self._tex_sky:
            self._reload_sky_texture()

        albedo_path = None
        normal_path = None

        if self._active_bundle_key:
            fill = surface_fill_presets.get_preset(self._active_bundle_key)
            if fill:
                albedo_path = str(fill.bundle_path / "albedo.png")
                normal_path = str(fill.bundle_path / "normal.png")

        if albedo_path is None:
            bundle = texture_presets.get_bundle(
                self._active_surface_type, self._active_bundle_key
            )
            if bundle is None:
                bundle = texture_presets.first_bundle(self._active_surface_type)
            if bundle:
                albedo_path = str(bundle.albedo_path)
                normal_path = str(bundle.normal_path)

        if self._tex_grass_albedo:
            GL.glDeleteTextures([self._tex_grass_albedo])
        if self._tex_grass_normal:
            GL.glDeleteTextures([self._tex_grass_normal])

        if albedo_path:
            self._tex_grass_albedo, _ = _load_tex(albedo_path)
            self._tex_grass_normal, _ = _load_tex(
                normal_path or "", fallback_color=(128, 128, 255, 255)
            )
        else:
            self._tex_grass_albedo, _ = _load_tex("", fallback_color=(150, 150, 150, 255))
            self._tex_grass_normal, _ = _load_tex("", fallback_color=(128, 128, 255, 255))

    def _reload_sky_texture(self) -> None:
        from core.domain import sky_presets

        bundle = sky_presets.get_bundle(self._active_sky_asset)
        if bundle is None:
            bundle = sky_presets.first_bundle()

        if self._tex_sky:
            try:
                GL.glDeleteTextures([self._tex_sky])
            except Exception:
                pass
            self._tex_sky = 0

        if bundle is None or not bundle.panorama_path.exists():
            return

        img = QImage(str(bundle.panorama_path)).convertToFormat(QImage.Format_RGBA8888)
        if img.isNull():
            print(f"[viewport3d] sky image failed: {bundle.panorama_path}", file=sys.stderr)
            return
        w, h = img.width(), img.height()
        data = np.frombuffer(img.constBits(), dtype=np.uint8).reshape((h, w, 4))
        tex = GL.glGenTextures(1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_REPEAT)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, w, h, 0,
                        GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
        self._tex_sky = tex

    def _build_splat_texture(self, size: int = 1024) -> None:
        """RGBA splat: R=трава, G=грунт, B=асфальт, A=вода."""
        rgba = np.zeros((size, size, 4), dtype=np.uint8)
        base_surf = getattr(self._map, "base_surface_type", 1)
        channel_map = {
            1: (0, 200), 2: (2, 255), 3: (1, 200),
            7: (2, 200), 8: (1, 160), 9: (3, 128),
        }
        ch, val = channel_map.get(base_surf, (0, 200))
        rgba[:, :, ch] = val
        if base_surf == 1:
            rgba[:, :, 1] = 60

        hm = self._map.heightmap
        hm_rows, hm_cols = hm.shape
        ys_src = np.linspace(0.0, 1.0, hm_rows)
        xs_src = np.linspace(0.0, 1.0, hm_cols)
        ys_dst = np.linspace(0.0, 1.0, size)
        xs_dst = np.linspace(0.0, 1.0, size)
        interp_r = np.array([np.interp(xs_dst, xs_src, hm[r]) for r in range(hm_rows)])
        full_z = np.array([np.interp(ys_dst, ys_src, interp_r[:, c]) for c in range(size)]).T
        water = full_z < 0.0
        rgba[water, 0] = 0
        rgba[water, 1] = 0
        rgba[water, 2] = 0
        rgba[water, 3] = 255

        hw = float(self._map.half_width_m)
        scale_px = size / (2.0 * hw)
        for s in self._map.surfaces:
            if s.surface_type not in channel_map:
                continue
            c0 = int((s.min_x_m + hw) * scale_px)
            c1 = int((s.max_x_m + hw) * scale_px)
            r0 = int((s.min_y_m + hw) * scale_px)
            r1 = int((s.max_y_m + hw) * scale_px)
            c0, c1 = max(0, min(c0, c1)), min(size, max(c0, c1) + 1)
            r0, r1 = max(0, min(r0, r1)), min(size, max(r0, r1) + 1)
            if c0 < c1 and r0 < r1:
                ch_s, val_s = channel_map[s.surface_type]
                rgba[r0:r1, c0:c1, ch_s] = val_s

        tex_img = QImage(rgba.data, size, size, size * 4, QImage.Format_RGBA8888).copy()
        ptr = tex_img.constBits()
        tex_data = np.frombuffer(ptr, dtype=np.uint8).reshape((size, size, 4))

        if self._tex_splat:
            GL.glDeleteTextures([self._tex_splat])
        self._tex_splat = GL.glGenTextures(1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._tex_splat)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
        GL.glTexImage2D(
            GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, size, size, 0,
            GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, tex_data,
        )
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)

    def _destroy_mesh(self, mesh: _GLMesh) -> None:
        mesh.destroy()

    def _sample_ground_y(self, x_m: float, y_m: float) -> float:
        hm = self._map.heightmap
        rows, cols = hm.shape
        col_f = (x_m + self._map.half_width_m) / self._map.height_step_m
        row_f = (y_m + self._map.half_height_m) / self._map.height_step_m
        c0 = int(np.clip(math.floor(col_f), 0, cols - 2))
        r0 = int(np.clip(math.floor(row_f), 0, rows - 2))
        tx = float(np.clip(col_f - c0, 0.0, 1.0))
        ty = float(np.clip(row_f - r0, 0.0, 1.0))
        z00 = float(hm[r0, c0])
        z10 = float(hm[r0, c0 + 1])
        z01 = float(hm[r0 + 1, c0])
        z11 = float(hm[r0 + 1, c0 + 1])
        return (z00 * (1 - tx) + z10 * tx) * (1 - ty) + (z01 * (1 - tx) + z11 * tx) * ty

    # ---- Ввод ----

    def wheelEvent(self, event):
        factor = 0.85 if event.angleDelta().y() > 0 else 1.18
        self._camera.distance = float(np.clip(self._camera.distance * factor, 6.0, 3200.0))
        self.update()

    def mousePressEvent(self, event):
        self.setFocus()
        self._last_pos = event.position()
        self._mouse_btn = event.button()

    def mouseMoveEvent(self, event):
        dx = event.position().x() - self._last_pos.x()
        dy = event.position().y() - self._last_pos.y()
        self._last_pos = event.position()

        if self._mouse_btn == Qt.LeftButton:
            self._camera.yaw_deg = (self._camera.yaw_deg + dx * 0.35) % 360.0
            self._camera.pitch_deg = float(np.clip(self._camera.pitch_deg + dy * 0.3, -15.0, 88.0))
            self.update()
        elif self._mouse_btn == Qt.RightButton:
            yaw_r = math.radians(self._camera.yaw_deg)
            speed = max(0.3, self._camera.distance * 0.0015)
            self._camera.target_x += (-math.sin(yaw_r) * dx - math.cos(yaw_r) * dy) * speed
            self._camera.target_z += (math.cos(yaw_r) * dx - math.sin(yaw_r) * dy) * speed
            self.update()

    def keyPressEvent(self, event):
        key = event.key()
        step = 20.0
        yaw_step = 5.0
        yaw_r = math.radians(self._camera.yaw_deg)
        moved = True

        if key == Qt.Key_W:
            self._camera.target_x += math.cos(yaw_r) * step
            self._camera.target_z -= math.sin(yaw_r) * step
        elif key == Qt.Key_S:
            self._camera.target_x -= math.cos(yaw_r) * step
            self._camera.target_z += math.sin(yaw_r) * step
        elif key == Qt.Key_A:
            self._camera.target_x += math.sin(yaw_r) * step
            self._camera.target_z += math.cos(yaw_r) * step
        elif key == Qt.Key_D:
            self._camera.target_x -= math.sin(yaw_r) * step
            self._camera.target_z -= math.cos(yaw_r) * step
        elif key == Qt.Key_Left:
            self._camera.yaw_deg = (self._camera.yaw_deg - yaw_step) % 360.0
        elif key == Qt.Key_Right:
            self._camera.yaw_deg = (self._camera.yaw_deg + yaw_step) % 360.0
        elif key == Qt.Key_Up:
            self._camera.pitch_deg = float(np.clip(self._camera.pitch_deg + yaw_step, -15.0, 88.0))
        elif key == Qt.Key_Down:
            self._camera.pitch_deg = float(np.clip(self._camera.pitch_deg - yaw_step, -15.0, 88.0))
        else:
            moved = False

        if moved:
            self.update()
        else:
            super().keyPressEvent(event)
