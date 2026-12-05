#!/usr/bin/env python3
"""Полное удаление «Выдвижного плеера»: убирает подключение в FragmentContextView,
раздел в настройках плеера, настройки из ExteraConfig и файл SlidePlayer.java.
Безопасно: если что-то не найдено — пропускает и сообщает. Запускать из корня репозитория."""
import os, re, sys

ROOT = os.getcwd()


def find(name):
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in {".git", "build", ".gradle"}]
        if name in files:
            return os.path.join(d, name)
    return None


def load(p):
    t = open(p, encoding="utf-8", newline="").read()
    return t.replace("\r\n", "\n"), "\r\n" in t


def save(p, t, crlf):
    if crlf:
        t = t.replace("\n", "\r\n")
    open(p, "w", encoding="utf-8", newline="").write(t)


report = []

# 1. FragmentContextView
p = find("FragmentContextView.java")
if p:
    t, crlf = load(p)
    o = t
    t = re.sub(r"[ \t]*private SlidePlayer slidePlayer;\n", "", t)
    t = re.sub(r"[ \t]*if \(slidePlayer == null\) \{\n[ \t]*slidePlayer = new SlidePlayer\([^\n]*\);\n[ \t]*\}\n", "", t)
    t = re.sub(r"[ \t]*slidePlayer\.onStyle\([^\n]*\);\n", "", t)
    if "slidePlayer" in t or "SlidePlayer" in t:
        report.append("ВНИМАНИЕ: в FragmentContextView остались упоминания SlidePlayer — не сохраняю")
        t = o
    elif t != o:
        save(p, t, crlf)
        report.append("FragmentContextView: подключение убрано")
    else:
        report.append("FragmentContextView: уже чисто")
else:
    report.append("FragmentContextView.java не найден")

# 2. PlayerSettingsSheet
sheet_clean = False
p = find("PlayerSettingsSheet.java")
if p:
    t, crlf = load(p)
    o = t
    t = re.sub(r"[ \t]*private static final int ID_SLIDE_\w+ = \d+;\n", "", t)
    i = t.find('        items.add(UItem.asHeader("Выдвижной плеер"));\n')
    if i >= 0:
        m = re.compile(r"\n        \}\n        items\.add\(UItem\.asShadow\(null\)\);\n").search(t, i)
        if m:
            t = t[:i] + t[m.end():]
    i = t.find("            case ID_SLIDE_ENABLED:")
    j = t.find("            case ID_LYRICS_ONLINE:")
    if i >= 0 and j > i:
        t = t[:i] + t[j:]
    if "SLIDE" in t or "SlidePlayer" in t:
        report.append("ВНИМАНИЕ: в PlayerSettingsSheet остались упоминания слайд-плеера — не сохраняю")
    else:
        if t != o:
            save(p, t, crlf)
            report.append("PlayerSettingsSheet: раздел убран")
        else:
            report.append("PlayerSettingsSheet: уже чисто")
        sheet_clean = True
else:
    report.append("PlayerSettingsSheet.java не найден")

# 3. ExteraConfig (только если настройки уже никто не использует)
p = find("ExteraConfig.kt")
if p and sheet_clean:
    t, crlf = load(p)
    n = re.sub(r"var slidePlayer\w+ by \w+\([^\n]*\)\n?", "", t)
    if n != t:
        save(p, n, crlf)
        report.append("ExteraConfig: настройки убраны")
    else:
        report.append("ExteraConfig: уже чисто")
elif p:
    report.append("ExteraConfig: оставил как есть (в настройках плеера что-то осталось)")

# 4. файл
p = find("SlidePlayer.java")
if p and sheet_clean:
    os.remove(p)
    report.append("SlidePlayer.java удалён")
elif p:
    report.append("SlidePlayer.java оставлен")

print("\n".join(report))
