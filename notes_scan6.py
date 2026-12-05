# Сканер 6: закреплённые чаты (общая карточка) + обновления из приложения. Ничего не меняет.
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
def grep(pat, exts, maxn=60, ctx=0, files=None):
    n = 0
    for p, f in walk():
        if not f.endswith(exts):
            continue
        if files and not any(x in p for x in files):
            continue
        L = rd(p).split("\n")
        for i, l in enumerate(L):
            if re.search(pat, l):
                out.append("%s:%d: %s" % (p, i + 1, l.strip()[:200]))
                for j in range(1, ctx + 1):
                    if i + j < len(L):
                        out.append("      " + L[i + j].rstrip()[:200])
                n += 1
                if n >= maxn:
                    return
def head(p, n):
    out.append("##### " + p)
    out.extend(rd(p).split("\n")[:n])

sec("Pinned / закреп: файлы и упоминания")
grep(r"(?i)pinnedBackground|pinnedBg|pinnedCard|pinnedOutline|pinnedBorder|pinned.*(image|wallpaper|stroke)|PinnedDialogs?(Background|Card|Block)", (".java", ".kt"), 60)
sec("Рисование строк диалогов (DialogsActivity/DialogCell/DialogsAdapter): pinned + rounded + section")
grep(r"(?i)(isPinned|pinned).*(round|radius|clip|draw|background)|(round|radius|clip|drawRoundRect).*(pinned)", (".java", ".kt"), 80, 0, ["DialogsActivity", "DialogCell", "DialogsAdapter", "DialogsRecycler", "DialogsList", "pinned", "Pinned"])
sec("Файлы с Pinned в имени")
for p, f in walk():
    if re.search(r"(?i)pinned|dialogsection|dialogcard", f) and f.endswith((".java", ".kt")):
        out.append("%s (%d lines)" % (p, rd(p).count("\n")))
sec("exteragram preferences: settings про dialogs/pinned")
grep(r"(?i)pinned", (".kt",), 40, 0, ["exteragram/"])

sec("ОБНОВЛЕНИЯ: версия и подпись (build.gradle, gradle.properties)")
for p, f in walk():
    if f in ("build.gradle", "build.gradle.kts", "gradle.properties", "defaults.gradle") and "TMessagesProj" in p or f == "gradle.properties":
        for i, l in enumerate(rd(p).split("\n")):
            if re.search(r"(?i)versionCode|versionName|signingConfig|storeFile|keyAlias|applicationId|BuildVars|APP_VERSION|release|debug", l):
                out.append("%s:%d: %s" % (p, i + 1, l.strip()[:160]))
sec("BuildVars version lines")
grep(r"(?i)(BUILD_VERSION|APP_VERSION|BUILD_VERSION_STRING)\s*=", (".java",), 10)
sec("Существующая проверка обновлений в форке")
grep(r"(?i)(UpdaterUtils|UpdateChecker|checkForUpdates|checkUpdate|AppUpdate|releases/latest|api\.github\.com|githubusercontent)", (".java", ".kt"), 50)
sec("Файлы Updater/Update")
for p, f in walk():
    if re.search(r"(?i)updat", f) and f.endswith((".java", ".kt")) and "exteragram" in p.lower():
        out.append("%s (%d lines)" % (p, rd(p).count("\n")))
sec("Манифест: REQUEST_INSTALL_PACKAGES, FileProvider")
grep(r"(?i)REQUEST_INSTALL_PACKAGES|FileProvider|provider_paths|android:authorities", (".xml",), 12, 0, ["AndroidManifest"])

sec("WORKFLOW build5.yml (полностью)")
for p, f in walk():
    if f == "build5.yml":
        out.extend(rd(p).split("\n"))
sec("Другие build*.yml: имена и шаги upload/release/sign")
for p, f in walk():
    if f.startswith("build") and f.endswith(".yml"):
        out.append("## " + p)
        for l in rd(p).split("\n"):
            if re.search(r"(?i)(upload|release|sign|keystore|apk|secrets\.)", l):
                out.append("   " + l.rstrip()[:160])
open("notes_scan6.txt", "w", encoding="utf-8").write("\n".join(out))
print("done, lines:", len(out))
