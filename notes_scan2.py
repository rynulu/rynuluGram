# Сканер 2: собирает код заметки в notes_scan2.txt (ничего не меняет в проекте)
import os, re

ROOT = "TMessagesProj/src/main/java"
out = []

def find(name):
    for d, _, fs in os.walk(ROOT):
        if name in fs:
            return os.path.join(d, name)

def method_block(text, start_idx):
    # от начала строки с методом до закрывающей скобки по балансу
    i = text.find("{", start_idx)
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[text.rfind("\n", 0, start_idx) + 1: j + 1]
    return text[start_idx:start_idx + 4000]

pa = find("ProfileActivity.java")
t = open(pa, encoding="utf-8", errors="ignore").read()

out.append("##### editNotes method")
m = re.search(r"\n[^\n]*\beditNotes\s*\([^)]*\)\s*\{", t)
out.append(method_block(t, m.start() + 1) if m else "not found")

out.append("\n##### noteRow binding in onBindViewHolder")
m = re.search(r"\} else if \(position == noteRow\) \{\n\s+final TLRPC\.UserFull userInfo", t)
if m:
    out.append(t[m.start(): m.start() + 3500])
else:
    out.append("not found")

for name in ["TextDetailCell.java", "TextBlurRenderer.java"]:
    p = find(name)
    out.append("\n##### " + name + " (" + str(p) + ")")
    out.append(open(p, encoding="utf-8", errors="ignore").read()[:30000] if p else "not found")

open("notes_scan2.txt", "w", encoding="utf-8").write("\n".join(out))
print("done")
