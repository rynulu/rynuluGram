#!/usr/bin/env python3
"""Сканер форка: ищет в коде нижнюю панель, настройки, открытие ссылок и т.д.
Запуск: python3 scan_code.py   (из корня репозитория)
"""
import os
import re

MAX_HITS = 15

PATTERNS = {
    "НИЖНЯЯ ПАНЕЛЬ / ВКЛАДКИ": r"(?i)bottom(tabs|bar|nav|panel)|filledtabs|maintabs|tabsview",
    "ОТКРЫТИЕ ССЫЛОК (Browser)": r"static\s+void\s+openUrl|Browser\.openUrl",
    "ХРАНЕНИЕ НАСТРОЕК": r"getSharedPreferences\(",
    "СТРОКИ В НАСТРОЙКАХ (SettingsActivity)": r"Row\s*=\s*rowCount\+\+",
    "МИНИ-ПРИЛОЖЕНИЯ / ИГРЫ": r"(?i)webapp|miniapp|BotWebView|openGame",
    "НАЗВАНИЕ ФОРКА": r"(?i)рейнул|raynul|reynul",
}

KEY_FILES = ["DialogsActivity", "SettingsActivity", "LaunchActivity", "Browser", "QuickLink"]
SKIP_DIRS = {".git", "build", ".gradle", "node_modules"}


def source_files():
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith((".java", ".kt")):
                yield os.path.join(root, name)


def main():
    files = list(source_files())
    print(f"Найдено файлов кода: {len(files)}\n")

    print("=== КЛЮЧЕВЫЕ ФАЙЛЫ ===")
    for key in KEY_FILES:
        found = [f for f in files if os.path.basename(f).split(".")[0] == key]
        if not found:
            print(f"{key}: НЕ НАЙДЕН")
        for f in found:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                lines = sum(1 for _ in fh)
            print(f"{key}: {f} ({lines} строк)")

    compiled = {title: re.compile(rx) for title, rx in PATTERNS.items()}
    hits = {title: [] for title in PATTERNS}
    totals = {title: 0 for title in PATTERNS}

    for path in files:
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                for num, line in enumerate(fh, 1):
                    for title, rx in compiled.items():
                        if rx.search(line):
                            totals[title] += 1
                            if len(hits[title]) < MAX_HITS:
                                hits[title].append(f"{path}:{num}: {line.strip()[:110]}")
        except OSError:
            pass

    for title in PATTERNS:
        print(f"\n=== {title} (всего совпадений: {totals[title]}) ===")
        for h in hits[title]:
            print(h)
        if not hits[title]:
            print("ничего не найдено")

    print("\n=== ИКОНКИ ДЛЯ КНОПКИ ===")
    icons = []
    for root, _, names in os.walk("."):
        for n in names:
            if n.startswith(("msg_link", "msg_openin", "msg_language")) and n.endswith(".png"):
                icons.append(os.path.join(root, n))
    for i in icons[:10]:
        print(i)
    if not icons:
        print("подходящие иконки не найдены")


if __name__ == "__main__":
    main()
