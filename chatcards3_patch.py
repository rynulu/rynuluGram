#!/usr/bin/env python3
"""Фон закреплённых и фон под чатами можно менять сразу: повторное нажатие на уже выбранный пункт теперь работает.
Запускать после chatcards_patch.py и chatcards2_patch.py. Из корня репозитория."""
import os
import sys

ROOT = os.getcwd()


def find(name):
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in {".git", "build", ".gradle"}]
        if name in files:
            return os.path.join(d, name)
    return None


p = find("AppearancePreferencesActivity.kt")
if not p:
    sys.exit("ERROR: нет AppearancePreferencesActivity.kt")
with open(p, "r", encoding="utf-8", newline="") as f:
    raw = f.read()
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n")

EDITS = [
    ('"Фон закреплённых", if (org.telegram.ui.Components.ChatCards.hasBg()) 0 else 1) { i ->',
     '"Фон закреплённых", -1) { i ->'),
    ('"Фон под чатами", chatCardsUnder.coerceIn(0, 3)) { i ->',
     '"Фон под чатами", -1) { i ->'),
]
changed = 0
problems = []
for old, new in EDITS:
    if new in t:
        continue
    if t.count(old) != 1:
        problems.append("якорь найден %d раз: %s" % (t.count(old), old))
        continue
    t = t.replace(old, new, 1)
    changed += 1
if problems:
    sys.exit("ERROR, ничего не изменено:\n" + "\n".join(problems) + "\n(сначала chatcards_patch.py и chatcards2_patch.py)")
if changed:
    if crlf:
        t = t.replace("\n", "\r\n")
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(t)
    print("patched: AppearancePreferencesActivity.kt (%d)" % changed)
else:
    print("уже применено")
