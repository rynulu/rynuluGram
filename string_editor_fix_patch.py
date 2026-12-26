#!/usr/bin/env python3
"""rynuluGram: перезапуск после изменения строки в редакторе."""
import io, sys

LC = "TMessagesProj/src/main/java/org/telegram/messenger/LocaleController.java"
SE = "TMessagesProj/src/main/java/org/telegram/ui/StringEditorActivity.java"

def read(p): return io.open(p, encoding="utf-8").read()

def replace(src, old, new, path):
    if src.count(old) != 1:
        sys.exit("Не найдено место вставки в %s: %r" % (path, old))
    return src.replace(old, new)

lc, se = read(LC), read(SE)
if "askRestart" in se:
    sys.exit("Патч уже применён")

# commit вместо apply: запись должна успеть на диск до перезапуска
lc = replace(lc, "        editor.apply();\n    }\n\n    private String getStringV2(",
    "        editor.commit();\n    }\n\n    private String getStringV2(", LC)

se = replace(se, "        if (parentLayout != null) parentLayout.rebuildAllFragmentViews(false, false);\n    }\n",
'''        if (parentLayout != null) parentLayout.rebuildAllFragmentViews(false, false);
        askRestart();
    }

    private void askRestart() {
        Context context = getParentActivity();
        if (context == null) return;
        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle("Сохранено");
        builder.setMessage("Чтобы текст обновился на всех экранах, перезапусти приложение.");
        builder.setPositiveButton("Перезапустить", (d, w) -> {
            android.content.Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
            if (launch == null) return;
            context.startActivity(android.content.Intent.makeRestartActivityTask(launch.getComponent()));
            Runtime.getRuntime().exit(0);
        });
        builder.setNegativeButton("Позже", null);
        org.telegram.messenger.AndroidUtilities.runOnUIThread(() -> showDialog(builder.create()), 200);
    }
''', SE)

for path, text in ((LC, lc), (SE, se)):
    io.open(path, "w", encoding="utf-8").write(text)
print("Готово")
