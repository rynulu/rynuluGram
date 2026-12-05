# Сканер 3: собирает код мини-плеера в notes_scan3.txt (проект не меняет)
import os
import re

ROOT = "TMessagesProj/src/main/java"
out = []
SKIP = {".git", "build", ".gradle"}


def find_all(name):
    hits = []
    for d, dirs, fs in os.walk("."):
        dirs[:] = [x for x in dirs if x not in SKIP]
        if name in fs:
            hits.append(os.path.join(d, name))
    return hits


def rd(p):
    return open(p, encoding="utf-8", errors="ignore").read()


def section(t):
    out.append("\n" + "=" * 70 + "\n" + t + "\n" + "=" * 70)


# 1. файлы, где живёт мини-плеер
section("FILES")
for n in ["FragmentContextView.java", "AudioPlayerAlert.java", "AudioPlayerCell.java",
          "SeekBarView.java", "PlayPauseDrawable.java", "ExteraConfig.java"]:
    for p in find_all(n):
        out.append("%s  (%d lines)" % (p, rd(p).count("\n")))

# 2. FragmentContextView: объявление, поля и ключевые методы
fcv = (find_all("FragmentContextView.java") or [None])[0]
if fcv:
    t = rd(fcv)
    lines = t.split("\n")
    section("FragmentContextView: class/fields (first 260 lines)")
    out.extend(lines[:260])
    pat = re.compile(r"playButton|titleTextView|subtitleTextView|closeButton|avatars|"
                     r"isMusic|MessageObject audio|getCurrentAudio|onMeasure|"
                     r"setVisibility|checkPlayer|updateStyle|FragmentContextView\(|"
                     r"onTouchEvent|AudioPlayerAlert|setTranslationY|getHeight\(", re.I)
    hits = [i for i, l in enumerate(lines) if pat.search(l) and i >= 260]
    shown = set()
    for i in hits[:140]:
        for j in range(max(0, i - 2), min(len(lines), i + 3)):
            shown.add(j)
    section("FragmentContextView: key lines")
    prev = -2
    for j in sorted(shown):
        if j != prev + 1:
            out.append("--- line %d ---" % (j + 1))
        out.append(lines[j])
        prev = j

# 3. Где мини-плеер вставляют в чат под закреплённым сообщением
section("Usages of FragmentContextView in ChatActivity")
for p in find_all("ChatActivity.java"):
    lines = rd(p).split("\n")
    for i, l in enumerate(lines):
        if "fragmentContextView" in l or "FragmentContextView" in l:
            out.append("%d: %s" % (i + 1, l.strip()))

# 4. Как в форке устроены настройки (для переключателя «Выдвижной плеер»)
section("ExteraConfig: how booleans are declared (sample)")
for p in find_all("ExteraConfig.java"):
    t = rd(p)
    lines = t.split("\n")
    for i, l in enumerate(lines):
        if re.search(r"getTextBlurStyle|textBlurStyle|public static boolean\s+\w+;|SharedPreferences|preferences\s*=", l):
            out.extend(lines[max(0, i - 1): i + 3])
            out.append("--")
    break

section("Where the text blur setting is shown in settings UI")
for d, dirs, fs in os.walk("."):
    dirs[:] = [x for x in dirs if x not in SKIP]
    for f in fs:
        if f.endswith((".java", ".kt")) and "Settings" in f:
            p = os.path.join(d, f)
            if re.search(r"TextBlur|textBlur", rd(p)):
                out.append(p)

open("notes_scan3.txt", "w", encoding="utf-8").write("\n".join(out))
print("done, lines:", len(out))
