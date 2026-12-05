# Сканер 8: код рисования списка чатов (DialogsRecyclerView) и места для хука обновлений. Ничего не меняет.
import os, re
SKIP = {".git", "build", ".gradle", "node_modules"}
out = []
def find(name):
    for d, dirs, fs in os.walk("."):
        dirs[:] = [x for x in dirs if x not in SKIP]
        if name in fs:
            return os.path.join(d, name)
def rd(p):
    return open(p, encoding="utf-8", errors="ignore").read().split("\n")
def lines(name, a, b):
    p = find(name)
    if not p:
        out.append("NOT FOUND " + name); return
    L = rd(p)
    out.append("\n##### %s [%d-%d]" % (p, a, b))
    for i in range(a - 1, min(b, len(L))):
        out.append("%d: %s" % (i + 1, L[i].rstrip()[:220]))
def grep(name, pat, maxn=40):
    p = find(name)
    if not p:
        return
    n = 0
    out.append("\n##### grep %s in %s" % (pat, name))
    for i, l in enumerate(rd(p)):
        if re.search(pat, l):
            out.append("%d: %s" % (i + 1, l.strip()[:200])); n += 1
            if n >= maxn: break

lines("DialogsActivity.java", 1771, 1880)
lines("DialogsActivity.java", 1875, 2060)
lines("DialogsActivity.java", 995, 1140)
grep("DialogsActivity.java", r"(?i)sectionRadius|getSectionRadius|SectionRadius|singleCornerRadius|drawSection|glassOutline|BlurredBackground", 40)
lines("DialogsActivity.java", 4262, 4330)
lines("DialogsAdapter.java", 636, 700)
lines("DialogsAdapter.java", 925, 945)
lines("DialogsAdapter.java", 1028, 1065)
lines("DialogsAdapter.java", 1245, 1260)
lines("LaunchActivity.java", 6321, 6345)
grep("RecyclerListView.java", r"(?i)sectionRadius|SectionRadius|singleCornerRadius|drawSection|class SectionsAdapter|setSections", 20)
open("notes_scan8.txt", "w", encoding="utf-8").write("\n".join(out))
print("done, lines:", len(out))
