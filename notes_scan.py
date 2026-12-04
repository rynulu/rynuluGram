# Сканер: находит код заметок/дня рождения в профиле и собирает в notes_scan.txt
import os, re, glob

ROOT = "TMessagesProj/src/main/java"
out = []

def add(title):
    out.append("\n" + "=" * 70 + "\n" + title + "\n" + "=" * 70)

# 1. файлы с Note в имени
add("FILES with 'Note' in name")
for dp, _, fs in os.walk(ROOT):
    for f in fs:
        if f.endswith(".java") and "note" in f.lower():
            out.append(os.path.join(dp, f))

# 2. фрагменты ProfileActivity
pa = None
for dp, _, fs in os.walk(ROOT):
    if "ProfileActivity.java" in fs:
        pa = os.path.join(dp, "ProfileActivity.java")
        break

add("ProfileActivity: " + str(pa))
if pa:
    lines = open(pa, encoding="utf-8", errors="ignore").read().split("\n")
    pat = re.compile(r"birthday|personal.?note|userNote|noteRow|NoteCell|contactNote", re.I)
    hits = [i for i, l in enumerate(lines) if pat.search(l)]
    shown = set()
    for i in hits[:80]:
        for j in range(max(0, i - 6), min(len(lines), i + 7)):
            if j not in shown:
                shown.add(j)
    prev = -2
    for j in sorted(shown):
        if j != prev + 1:
            out.append("--- line %d ---" % (j + 1))
        out.append(lines[j])
        prev = j

# 3. текущие патчи размытия
for p in sorted(glob.glob("textblur_patch*.py")):
    add("PATCH " + p)
    out.append(open(p, encoding="utf-8", errors="ignore").read()[:12000])

# 4. файлы, где есть blur-код про текст
add("Files mentioning textblur / RenderEffect.createBlurEffect")
for dp, _, fs in os.walk(ROOT):
    for f in fs:
        if f.endswith(".java"):
            p = os.path.join(dp, f)
            t = open(p, encoding="utf-8", errors="ignore").read()
            if re.search(r"textblur|TextBlur|createBlurEffect|BlurMaskFilter", t):
                out.append(p)

open("notes_scan.txt", "w", encoding="utf-8").write("\n".join(out))
print("done, lines:", len(out))
