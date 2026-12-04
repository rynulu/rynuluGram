#!/usr/bin/env python3
"""Убирает резкие края у стиля SOFT: каждое облако не может быть шире и выше,
чем расстояние до границы текста, поэтому оно плавно гаснет до нуля у края,
а не обрезается. Запускать из корня репозитория."""
import os
import sys

ROOT = os.getcwd()
path = None
for d, dirs, files in os.walk(ROOT):
    dirs[:] = [x for x in dirs if x not in {".git", "build", ".gradle"}]
    if "TextBlurRenderer.java" in files:
        path = os.path.join(d, "TextBlurRenderer.java")
        break
if not path:
    sys.exit("ERROR: TextBlurRenderer.java не найден")

with open(path, "r", encoding="utf-8", newline="") as f:
    text = f.read()
crlf = "\r\n" in text
if crlf:
    text = text.replace("\r\n", "\n")

if "softedge-v1" in text:
    print("already patched")
    sys.exit(0)

RX = "final float rx = step * (1.8f + 0.6f * n1 + 0.15f * (float) Math.sin(t * 0.9f + n3 * TWO_PI));"
RY = "final float ry = h * (0.52f + 0.10f * n2 + 0.04f * (float) Math.sin(t * 0.7f + n1 * TWO_PI));"

for name, a in (("rx", RX), ("ry", RY)):
    n = text.count(a)
    if n != 1:
        sys.exit("ERROR, файл не изменён: строка %s найдена %d раз (нужно 1)" % (name, n))

text = text.replace(
    RX,
    "// softedge-v1: the blob never reaches past the bounds, so it fades to zero before the edge\n"
    "            final float room = Math.min(cx - b.left, b.right - cx);\n"
    "            final float roomY = Math.min(cyy - b.top, b.bottom - cyy);\n"
    "            final float rx = Math.min(step * (1.8f + 0.6f * n1 + 0.15f * (float) Math.sin(t * 0.9f + n3 * TWO_PI)),\n"
    "                    Math.max(room, AndroidUtilities.dpf2(1f)));",
    1,
)
text = text.replace(
    RY,
    "final float ry = Math.min(h * (0.52f + 0.10f * n2 + 0.04f * (float) Math.sin(t * 0.7f + n1 * TWO_PI)),\n"
    "                    Math.max(roomY, AndroidUtilities.dpf2(1f)));",
    1,
)

if crlf:
    text = text.replace("\n", "\r\n")
with open(path, "w", encoding="utf-8", newline="") as f:
    f.write(text)
print("patched:", os.path.relpath(path, ROOT))
