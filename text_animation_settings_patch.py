#!/usr/bin/env python3
"""rynuluGram: настройка анимаций текста. Ставится после text_animation_patch.py."""
import io, os, sys

U = "TMessagesProj/src/main/java/org/telegram/ui/"
FX = U + "Components/TextFx.java"
SA = U + "SettingsActivity.java"

def read(p): return io.open(p, encoding="utf-8").read()

def replace(src, old, new, path, times=1):
    if src.count(old) != times:
        sys.exit("Не найдено место вставки в %s: %r" % (path, old))
    return src.replace(old, new)

if not os.path.exists(FX):
    sys.exit("Сначала примени text_animation_patch.py")
fx, sa = read(FX), read(SA)
if "speedName" in fx:
    sys.exit("Патч уже применён")

fx = replace(fx, "    private final EditText view;\n", '''    public static final String[] NAMES = {"Выключены", "Быстрые", "Обычные", "Медленные"};
    private static final float[] SCALE = {0f, 0.6f, 1f, 1.8f};

    private static android.content.SharedPreferences prefs() {
        return org.telegram.messenger.ApplicationLoader.applicationContext
                .getSharedPreferences("text_fx", android.content.Context.MODE_PRIVATE);
    }

    private static int speed() {
        return prefs().getInt("speed", 2);
    }

    public static String speedName() {
        return NAMES[speed()];
    }

    public static void setSpeed(int speed) {
        prefs().edit().putInt("speed", speed).apply();
    }

    private final EditText view;
''', FX)
fx = replace(fx, "a.setDuration(duration);", "a.setDuration((long) (duration * SCALE[speed()]));", FX)
# при выключенных анимациях не запускаем ничего
fx = replace(fx, "if (layout == null || ", "if (speed() == 0 || layout == null || ", FX)
fx = replace(fx, "if (!(s instanceof Editable) || ", "if (speed() == 0 || !(s instanceof Editable) || ", FX)
fx = replace(fx, "if (selected) {\n", "if (selected && speed() != 0) {\n", FX)
fx = replace(fx, "if (selection != null) selection.cancel();\n",
    "if (selection != null) selection.cancel();\n            view.setHighlightColor(highlight);\n", FX)

lang = "        items.add(SettingCell.Factory.of(10, "
start = sa.find(lang)
if start < 0:
    sys.exit("Не найдена строка языка в настройках")
end = sa.index("\n", start) + 1
sa = sa[:end] + ('        items.add(SettingCell.Factory.of(102, IconBackgroundColors.CYAN.top, IconBackgroundColors.CYAN.bottom, '
    'R.drawable.msg_edit, "Анимации текста", null, org.telegram.ui.Components.TextFx.speedName()));\n') + sa[end:]
sa = replace(sa, "            case 10:\n                presentSettingFragment(new LanguageSelectActivity());\n",
    '''            case 102:
                showDialog(new org.telegram.ui.ActionBar.AlertDialog.Builder(getParentActivity())
                        .setTitle("Анимации текста")
                        .setItems(org.telegram.ui.Components.TextFx.NAMES, (d, which) -> {
                            org.telegram.ui.Components.TextFx.setSpeed(which);
                            listView.adapter.update(true);
                        })
                        .create());
                break;
            case 10:
                presentSettingFragment(new LanguageSelectActivity());
''', SA)

for path, text in ((FX, fx), (SA, sa)):
    io.open(path, "w", encoding="utf-8").write(text)
print("Готово")
