"""CompiledProgram: кэш локаций, ошибки компиляции. С мок-OpenGL."""
from unittest.mock import patch

import pytest

from ui.viewport.gl.shaders import CompiledProgram, compile_program, delete_program


def test_compiled_program_caches_locations():
    prog = CompiledProgram(handle=42, vertex_src="", fragment_src="")
    calls = []

    def fake_get(handle, name):
        calls.append((handle, name))
        return 100 + hash(name) % 1000

    with patch("OpenGL.GL.glGetUniformLocation", side_effect=fake_get):
        loc1 = prog.loc("uMVP")
        loc2 = prog.loc("uMVP")
        loc3 = prog.loc("uSunDir")
        loc4 = prog.loc("uMVP")

    assert loc1 == loc2 == loc4
    assert loc1 != loc3
    assert len(calls) == 2


def test_compile_program_error_contains_source():
    bad_src = "this is not GLSL"
    with pytest.raises(
        RuntimeError, match=r"(Shader compile failed|Program link failed)"
    ):
        compile_program(bad_src, "void main(){}", label="test")


def test_compile_program_error_includes_source_and_label():
    try:
        compile_program("bad_vert_source_marker", "bad_frag_source_marker", label="mytest")
    except RuntimeError as e:
        msg = str(e)
        assert "mytest" in msg
        assert "bad_vert_source_marker" in msg
        assert "bad_frag_source_marker" in msg
        return
    pytest.fail("compile_program не бросил RuntimeError на битом GLSL")


def test_compiled_program_starts_with_empty_locations():
    prog = CompiledProgram(handle=99, vertex_src="", fragment_src="")
    assert prog.locations == {}
    assert prog.handle == 99


def test_delete_program_safe_on_zero_handle():
    prog = CompiledProgram(handle=0, vertex_src="", fragment_src="")
    delete_program(prog)
    assert prog.handle == 0
