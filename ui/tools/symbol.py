"""SymbolPlaceTool: клик → тактический знак."""
from core.domain.presets import SYMBOL_PRESETS
from core.domain.tactical_symbol import TacticalSymbol
from core.undo.commands import AddObjectCommand
from ui.tools.base import BaseTool, Modifiers, WorldXY


class SymbolPlaceTool(BaseTool):
    name = "symbol_place"
    display_name = "Тактический знак"
    tooltip = "ЛКМ: поставить | команда — в инспекторе"

    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        cx = ctx.snap(world[0])
        cy = ctx.snap(world[1])
        symbol_id = ctx.active_symbol_id
        preset = SYMBOL_PRESETS.get(symbol_id)
        if preset is None:
            return
        radius = preset["radius_m"] if preset["is_area"] else 0.0
        sym = TacticalSymbol(symbol_id, cx, cy, radius, 0.0, "")
        ctx.undo_stack.push(AddObjectCommand(ctx.map_data, "tactical_symbols", sym))
        ctx.set_selection(sym)
        ctx.request_repaint()
