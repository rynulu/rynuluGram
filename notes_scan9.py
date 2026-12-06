# Сканер 9: экраны настроек форка (куда добавить пункт) и сигнатуры для карточек чатов. Ничего не меняет.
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
def dump(name, a=1, b=100000):
    p = find(name)
    if not p:
        out.append("NOT FOUND " + name); return
    L = rd(p)
    out.append("\n##### %s [%d-%d of %d]" % (p, a, min(b, len(L)), len(L)))
    for i in range(a - 1, min(b, len(L))):
        out.append("%d: %s" % (i + 1, L[i].rstrip()[:200]))
def grep(name, pat, maxn=30):
    p = find(name)
    if not p:
        out.append("NOT FOUND " + name); return
    out.append("\n##### grep %s in %s" % (pat, name))
    n = 0
    for i, l in enumerate(rd(p)):
        if re.search(pat, l):
            out.append("%d: %s" % (i + 1, l.strip()[:200])); n += 1
            if n >= maxn: break

dump("AppearancePreferencesActivity.kt")
dump("MainPreferencesActivity.kt", 1, 227)
grep("BasePreferencesActivity.kt", r"onActivityResult|fun onItemClick|abstract|open fun|PreferenceItem|createPreferences|getPreferences|class ", 50)
grep("DialogCell.java", r"getIsPinned|public boolean isPinned|boolean getIsPinned|public long getDialogId", 6)
grep("DialogsAdapter.java", r"getItem\(int|public .* getItem", 6)
grep("RecyclerListView.java", r"getSingleSectionRadius|protected .*drawSectionBackground", 6)
grep("BaseFragment.java", r"onActivityResultFragment|public boolean presentFragment|public void finishFragment\(\)|getParentActivity\(\)", 10)
open("notes_scan9.txt", "w", encoding="utf-8").write("\n".join(out))
print("done, lines:", len(out))
