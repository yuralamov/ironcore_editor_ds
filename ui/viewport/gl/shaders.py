"""Компиляция шейдеров с кэшем юниформов и обработкой ошибок.

Ключевые отличия от старого проекта:
  * glGetUniformLocation вызывается ОДИН раз после линковки, кэшируется;
  * ошибки компиляции/линковки ловятся и превращаются в RuntimeError
    с текстом лога GLSL — а не в «чёрный экран»;
  * никаких glGetUniformLocation в горячем пути paintGL.
"""
from dataclasses import dataclass, field
from typing import Dict

from OpenGL import GL
from OpenGL.GL import shaders


@dataclass
class CompiledProgram:
    """Программа + кэш локаций юниформов.

    locations: dict {имя: int}. Отсутствующие имена (не активные в шейдере)
    не попадают в кэш — glUniform* для них пропускается без ошибки.
    """
    handle: int
    vertex_src: str
    fragment_src: str
    locations: Dict[str, int] = field(default_factory=dict)

    def loc(self, name: str) -> int:
        if name not in self.locations:
            self.locations[name] = GL.glGetUniformLocation(self.handle, name)
        return self.locations[name]


def _compile_stage(source: str, stage_type: int, label: str) -> int:
    try:
        return shaders.compileShader(source, stage_type)
    except Exception as e:
        raise RuntimeError(
            f"Shader compile failed ({label}):\n{e}\n--- Source ---\n{source}"
        ) from e


def compile_program(vertex_src: str, fragment_src: str, label: str = "program") -> CompiledProgram:
    """Компилирует и линкует программу. Бросает RuntimeError с логом GLSL.

    PyOpenGL 3.1.7 (deprecated API) не валидирует shader-источник на этапе
    compileShader — все ошибки GLSL всплывают на link. Поэтому обе ветки
    содержат и label, и оба исходника.
    """
    try:
        vert = _compile_stage(vertex_src, GL.GL_VERTEX_SHADER, f"{label}.vert")
        frag = _compile_stage(fragment_src, GL.GL_FRAGMENT_SHADER, f"{label}.frag")
    except Exception as e:
        raise RuntimeError(
            f"Shader compile failed ({label}):\n{e}\n"
            f"--- Vertex ---\n{vertex_src}\n"
            f"--- Fragment ---\n{fragment_src}"
        ) from e

    try:
        handle = shaders.compileProgram(vert, frag)
    except Exception as e:
        raise RuntimeError(
            f"Program link failed ({label}):\n{e}\n"
            f"--- Vertex ---\n{vertex_src}\n"
            f"--- Fragment ---\n{fragment_src}"
        ) from e

    return CompiledProgram(
        handle=handle, vertex_src=vertex_src, fragment_src=fragment_src,
    )


def delete_program(program: CompiledProgram) -> None:
    if program.handle:
        try:
            GL.glDeleteProgram(program.handle)
        except Exception:
            pass
        program.handle = 0
        program.locations.clear()
