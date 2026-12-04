#!/usr/bin/env python3
"""Мягкое размытие заметки: ближе к тексту и без выхода за границы.
Правит TextBlurRenderer.java (стиль SOFT). Запускать из корня репозитория.
Безопасно: каждая правка применяется только если место найдено ровно один раз."""
import os
import sys

ROOT = os.getcwd()
target = None
for d, dirs, files in os.walk(ROOT):
    dirs[:] = [x for x in dirs if x not in {".git", "build", ".gradle"}]
    if "TextBlurRenderer.java" in files:
        target = os.path.join(d, "TextBlurRenderer.java")
        break
if not target:
    sys.exit("ERROR: TextBlurRenderer.java не найден")

with open(target, "r", encoding="utf-8", newline="") as f:
    text = f.read()
crlf = "\r\n" in text
if crlf:
    text = text.replace("\r\n", "\n")

MARK = "// softblur-v2"
if MARK in text:
    sys.exit("already patched")

EDITS = [
    # 1. обрезка по границам текста (не выходит за края)
    ("                // no clipping: the fog fades out by itself and spills a little past the text\n"
     "                drawSoft(canvas, bounds, rgb, baseAlpha, t);",
     "                " + MARK + ": fog stays inside the text bounds\n"
     "                canvas.clipRect(bounds.left, bounds.top, bounds.right, bounds.bottom);\n"
     "                drawSoft(canvas, bounds, rgb, baseAlpha, t);"),
    # 2. меньше и ближе к тексту
    ("step * (2.4f + 0.9f * n1 + 0.25f", "step * (1.5f + 0.6f * n1 + 0.2f"),
    ("h * (0.62f + 0.22f * n2 + 0.08f", "h * (0.5f + 0.15f * n2 + 0.06f"),
    # 3. меньше дрейф облаков в стороны
    ("* step * 0.9f;", "* step * 0.5f;"),
]

done = 0
for anchor, repl in EDITS:
    n = text.count(anchor)
    if n == 1:
        text = text.replace(anchor, repl, 1)
        done += 1
        print("ok:", anchor.strip().split("\n")[0][:60])
    else:
        print("SKIP (found %d times):" % n, anchor.strip().split("\n")[0][:60])

if done == 0:
    sys.exit("ERROR: ни одна правка не применилась, файл отличается от ожидаемого")

if crlf:
    text = text.replace("\n", "\r\n")
with open(target, "w", encoding="utf-8", newline="") as f:
    f.write(text)
print("patched %d/%d in %s" % (done, len(EDITS), os.path.relpath(target, ROOT)))
