# Сканер 4: настройки форка и плеера -> notes_scan4.txt (проект не меняет)
import os
import re

SKIP = {".git", "build", ".gradle", "node_modules"}
out = []


def walk():
    for d, dirs, fs in os.walk("."):
        dirs[:] = [x for x in dirs if x not in SKIP]
        for f in fs:
            yield os.path.join(d, f), f


def rd(p):
    return open(p, encoding="utf-8", errors="ignore").read()


def sec(t):
    out.append("\n" + "=" * 70 + "\n" + t + "\n" + "=" * 70)


sec("FILES: com/exteragram with Player/Config/Preferences in name")
for p, f in walk():
    q = p.replace(os.sep, "/")
    if "exteragram" in q and f.endswith((".java", ".kt")) and re.search(r"player|ExteraConfig|Preferences|Config", f, re.I):
        out.append("%s (%d lines)" % (p, rd(p).count("\n")))

sec("FILES in player/ and player/mini/")
for p, f in walk():
    q = p.replace(os.sep, "/")
    if re.search(r"exteragram/messenger/player/", q) and f.endswith((".java", ".kt")):
        out.append("%s (%d lines)" % (p, rd(p).count("\n")))

sec("ExteraConfig: head and 3 sample boolean settings")
for p, f in walk():
    if f in ("ExteraConfig.java", "ExteraConfig.kt"):
        t = rd(p)
        out.append(p)
        out.extend(t.split("\n")[:120])
        lines = t.split("\n")
        n = 0
        for i, l in enumerate(lines):
            if re.search(r"textBlur|TextBlur|miniPlayer|MiniPlayer", l):
                out.extend(lines[max(0, i - 2): i + 6])
                out.append("--")
                n += 1
                if n >= 8:
                    break
        break

sec("MiniPlayerUiHelper (head 200 lines)")
for p, f in walk():
    if f in ("MiniPlayerUiHelper.java", "MiniPlayerUiHelper.kt"):
        out.append(p)
        out.extend(rd(p).split("\n")[:200])
        break

sec("Settings screens that mention player / text blur")
for p, f in walk():
    if f.endswith((".java", ".kt")) and re.search(r"Settings|Preferences", f):
        t = rd(p)
        if re.search(r"TextBlur|textBlur|MiniPlayer|miniPlayer|PlayerSettings|player", t, re.I) and "exteragram" in p.replace(os.sep, "/"):
            out.append("%s (%d lines)" % (p, t.count("\n")))

sec("Settings file for player (full, up to 600 lines)")
cands = []
for p, f in walk():
    if re.search(r"player", f, re.I) and re.search(r"Setting|Preferences", f) and f.endswith((".java", ".kt")):
        cands.append(p)
if not cands:
    for p, f in walk():
        if re.search(r"Appearance|Chats|General", f) and "exteragram" in p.replace(os.sep, "/") and f.endswith((".java", ".kt")):
            if re.search(r"TextBlur|textBlur", rd(p)):
                cands.append(p)
for p in cands[:1]:
    out.append(p)
    out.extend(rd(p).split("\n")[:600])

open("notes_scan4.txt", "w", encoding="utf-8").write("\n".join(out))
print("done, lines:", len(out))
