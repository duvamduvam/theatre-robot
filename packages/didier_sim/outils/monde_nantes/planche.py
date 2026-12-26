"""Planche contact des vues de photos.py."""
import sys
from pathlib import Path

from PIL import Image

d = Path(sys.argv[1]).expanduser()
vues = sys.argv[2:]
s = Image.new("RGB", (3 * 640, -(-len(vues) // 3) * 360))
for k, x in enumerate(vues):
    if (d / f"{x}.png").exists():
        s.paste(Image.open(d / f"{x}.png").convert("RGB").resize((640, 360)), ((k % 3) * 640, (k // 3) * 360))
s.save(d / "planche.jpg", quality=88)
