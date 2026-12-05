# Сканер 7: плитки чатов (DialogCell/DialogsActivity) и места для проверки обновлений. Ничего не меняет.
import os, re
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
def find(name):
    for p, f in walk():
        if f == name:
            return p
def lines(p, a, b):
    L = rd(p).split("\n")
    out.append("##### %s [%d-%d]" % (p, a, b))
    for i in range(a - 1, min(b, len(L))):
        out.append("%d: %s" % (i + 1, L[i].rstrip()[:200]))
def grep(pat, files, maxn=60):
    n = 0
    for p, f in walk():
        if f in files:
            L = rd(p).split("\n")
            for i, l in enumerate(L):
                if re.search(pat, l):
                    out.append("%s:%d: %s" % (p, i + 1, l.strip()[:200]))
                    n += 1
                    if n >= maxn:
                        return

dc = find("DialogCell.java")
sec("DialogCell: фон строки (4190-4380)")
if dc:
    lines(dc, 4190, 4380)
sec("DialogCell: cornersRadius / drawPinBackground / tile")
grep(r"(?i)cornersRadius|drawPinBackground|roundTop|roundBottom|isFirst|isLast|setIsFirst|setIsLast|inGroup|rounded", {"DialogCell.java"}, 60)

sec("DialogsActivity: список, скругления, секции")
grep(r"(?i)cornersRadius|dialogs.*(Round|Tile|Card)|ItemDecoration|drawSection|pinnedSection|isFirst|isLast|setIsFirst|setIsLast|DialogsRecyclerView|class DialogsRecycler|dispatchDraw|drawBackground", {"DialogsActivity.java", "DialogsAdapter.java"}, 90)
sec("DialogsAdapter: pinned / getItemViewType / onBindViewHolder")
grep(r"(?i)pinned|getItemViewType|onBindViewHolder|setDialog\(|setIsFirst|setIsLast|isFirst|isLast", {"DialogsAdapter.java"}, 60)
sec("Файлы Dialogs*/exteragram dialogs")
for p, f in walk():
    if re.search(r"(?i)^Dialogs.*\.(java|kt)$", f) or ("exteragram" in p and re.search(r"(?i)dialog|chatlist|tile", f) and f.endswith((".java", ".kt"))):
        out.append("%s (%d lines)" % (p, rd(p).count("\n")))
sec("ExteraConfig/Appearance: настройки про список чатов / плитки / обводку / размытие")
grep(r"(?i)var \w*(tile|card|glass|outline|blur|round|radius|section|dialog)\w* by", {"ExteraConfig.kt"}, 60)

sec("LaunchActivity: onResume / checkAppUpdate / onCreate")
la = find("LaunchActivity.java")
grep(r"(?i)protected void onResume|void checkAppUpdate|public void onCreate|protected void onCreate|checkAppUpdate\(", {"LaunchActivity.java"}, 20)
sec("provider_paths.xml")
for p, f in walk():
    if f == "provider_paths.xml":
        out.append("##### " + p)
        out.extend(rd(p).split("\n")[:40])
sec("DialogsActivity: onResume / createView (номера строк)")
grep(r"(?i)public View createView|public void onResume|public boolean onFragmentCreate", {"DialogsActivity.java"}, 10)
open("notes_scan7.txt", "w", encoding="utf-8").write("\n".join(out))
print("done, lines:", len(out))
