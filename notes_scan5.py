# Сканер 5: остатки Expandable Player (Qwen), устройство полоски, нативные кнопки плеера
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


def head(p, n):
    out.append("##### " + p)
    out.extend(rd(p).split("\n")[:n])


sec("WORKFLOWS (.github/workflows)")
wf = []
for p, f in walk():
    if ".github/workflows" in p.replace(os.sep, "/") and f.endswith((".yml", ".yaml")):
        wf.append(p)
        out.append("%s (%d lines)" % (p, rd(p).count("\n")))
for p in wf:
    if re.search(r"expand|player|integrate|fix", os.path.basename(p), re.I):
        head(p, 60)

sec("ROOT scripts mentioning player/expand/mini (names)")
for f in sorted(os.listdir(".")):
    if f.endswith((".py", ".sh", ".patch", ".diff")):
        t = rd(f)
        flag = "PLAYER" if re.search(r"expand|player|mini", t + f, re.I) else ""
        out.append("%s (%d lines) %s" % (f, t.count("\n"), flag))
n = 0
for f in sorted(os.listdir(".")):
    if f.endswith((".py", ".sh")) and re.search(r"expand|player|mini", f, re.I):
        head(f, 80)
        n += 1
        if n >= 6:
            break

sec("Expandable / qwen mentions in source (file:line)")
hits = 0
files = []
for p, f in walk():
    if f.endswith((".java", ".kt", ".xml")) and "TMessagesProj" in p:
        if re.search(r"expand.?player|ExpandablePlayer|expandable_player", f, re.I):
            files.append(p)
        t = rd(p)
        for i, l in enumerate(t.split("\n")):
            if re.search(r"ExpandablePlayer|expandablePlayer|ExpandPlayer|expandPlayer|expandable_player|qwen", l, re.I):
                out.append("%s:%d: %s" % (p, i + 1, l.strip()[:160]))
                hits += 1
                if hits >= 120:
                    break
    if hits >= 120:
        break
sec("Files named like Expandable Player (head 140 lines each, max 3)")
for p in files[:3]:
    head(p, 140)

sec("FragmentContextView: onMeasure, getStyleHeight, expand-related")
fcv = None
for p, f in walk():
    if f == "FragmentContextView.java":
        fcv = p
        break
if fcv:
    lines = rd(fcv).split("\n")
    for i, l in enumerate(lines):
        if re.search(r"protected void onMeasure|int getStyleHeight|expand|setTopPadding|topPadding =|onDraw\(|dispatchDraw", l, re.I):
            out.append("--- line %d ---" % (i + 1))
            out.extend(lines[max(0, i - 1): i + 14])

sec("MiniPlayerUiHelper: expand/swipe lines")
for p, f in walk():
    if f == "MiniPlayerUiHelper.java":
        lines = rd(p).split("\n")
        for i, l in enumerate(lines):
            if re.search(r"expand|handle|capsule|background|surface", l, re.I) and i > 430:
                out.append("%d: %s" % (i + 1, l.strip()[:150]))
        break

sec("PlayerControlsView (native buttons) head 330 lines")
for p, f in walk():
    if f == "PlayerControlsView.java":
        head(p, 330)
        break

sec("ExpressiveStateDrawable head 70 lines")
for p, f in walk():
    if f == "ExpressiveStateDrawable.java":
        head(p, 70)
        break

sec("ChatActivityTopPanelLayout head 220 lines")
for p, f in walk():
    if f == "ChatActivityTopPanelLayout.java":
        head(p, 220)
        break

sec("drawables with player in name (res)")
k = 0
for p, f in walk():
    if "/res/drawable" in p.replace(os.sep, "/") and re.search(r"player|repeat|shuffle|prev|next|pause|play", f, re.I):
        out.append(p)
        k += 1
        if k >= 90:
            break

open("notes_scan5.txt", "w", encoding="utf-8").write("\n".join(out))
print("done, lines:", len(out))
