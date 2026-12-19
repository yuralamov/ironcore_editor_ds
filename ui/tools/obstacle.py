"""ObstaclePlaceTool: клик → укрытие с yaw=0, автоматически выделяется."""
from core.domain.layers import ObstacleBox
from core.domain.presets import OBSTACLE_PRESETS
from core.undo.commands import AddObjectCommand
from ui.tools.base import BaseTool, Modifiers, WorldXY


class ObstaclePlaceTool(BaseTool):
    name = "obstacle_place"
    display_name = "Здание / укрытие (клик)"
    tooltip = "ЛКМ: поставить | Shift+Wheel: поворот (через SelectTool)"

    def on_press(self, ctx, world: WorldXY, mods: Modifiers) -> None:
        cx = ctx.snap(world[0])
        cy = ctx.snap(world[1])
        asset = ctx.active_obstacle_asset
        preset = OBSTACLE_PRESETS.get(asset, (14.0, 22.0, 8.0, 180, 1))
        w, l, h, armor, destr = preset
        obs = ObstacleBox(asset, cx, cy, w, l, h, 0.0, armor, destr)
        ctx.undo_stack.push(AddObjectCommand(ctx.map_data, "obstacles", obs))
        ctx.set_selection(obs)
        ctx.request_repaint()
