"""Разложить splat_map.png на 4 канала. Читает через PIL — БЕЗ premultiplication."""
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import numpy as np

try:
    from PIL import Image
except ImportError:
    print("Установите pillow: pip install pillow", file=sys.stderr)
    sys.exit(1)


def main(path: str) -> int:
    img = Image.open(path).convert("RGBA")
    arr = np.array(img)
    h, w = arr.shape[:2]
    print(f"Размер: {w}x{h}")
    print(f"Суша (0, 0):         {tuple(int(v) for v in arr[0, 0])}")

    a = arr[:, :, 3]
    print(f"\nA-канал: min={a.min()}, max={a.max()}, mean={a.mean():.0f}")
    print(f"  A=0:   {(a == 0).sum()} ({(a == 0).mean() * 100:.1f}%)")
    print(f"  A=255: {(a == 255).sum()} ({(a == 255).mean() * 100:.1f}%)")

    names = {0: "R_grass", 1: "G_dirt", 2: "B_asphalt", 3: "A_water"}
    base, _ = os.path.splitext(path)
    for ch, name in names.items():
        out = np.stack([arr[:, :, ch]] * 3, axis=-1).astype(np.uint8)
        Image.fromarray(out, "RGB").save(f"{base}_{name}.png")
        pct = 100.0 * float(np.sum(arr[:, :, ch] > 128)) / (w * h)
        print(f"  {name}: {pct:5.1f}% > 128 → {base}_{name}.png")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) > 1
              else main("data/maps/River_Salient/splat_map.png"))
