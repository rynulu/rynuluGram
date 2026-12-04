#!/usr/bin/env python3
"""Красивый вид заметки: скруглённая цветная плашка + значок, свой цвет для каждого вида.
Нужен уже применённый notes_types_patch.py. Запускать из корня репозитория."""
import os
import sys

ROOT = os.getcwd()


def find(name, must=None):
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in {".git", "build", ".gradle"}]
        if name in files:
            p = os.path.join(d, name)
            if must is None or must in p.replace(os.sep, "/"):
                return p
    return None


def load(p):
    with open(p, "r", encoding="utf-8", newline="") as f:
        t = f.read()
    crlf = "\r\n" in t
    return t.replace("\r\n", "\n"), crlf


def save(p, t, crlf):
    if crlf:
        t = t.replace("\n", "\r\n")
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(t)


ns = find("NoteStyle.java", "Components/notes")
pa = find("ProfileActivity.java")
if not ns or not pa:
    sys.exit("ERROR: сначала запустите notes_types_patch.py (нет NoteStyle.java)")

ns_text, ns_crlf = load(ns)
pa_text, pa_crlf = load(pa)

if "decorate(" in ns_text:
    print("already patched")
    sys.exit(0)

IMPORT_A = "import android.content.SharedPreferences;"
FORMAT_A = "public static CharSequence format("
SETTEXT_A = "getString(R.string.ProfileNotesInfo),"

problems = []
if ns_text.count(IMPORT_A) != 1:
    problems.append("NoteStyle: import не найден")
if ns_text.count(FORMAT_A) != 1:
    problems.append("NoteStyle: format не найден")
import re
SET_RE = re.compile(r"getString\(R\.string\.ProfileNotesInfo\),\s*needsDivider\s*\);")
if len(SET_RE.findall(pa_text)) != 1:
    problems.append("ProfileActivity: вызов setTextAndValue заметки найден %d раз (нужно 1)" % len(SET_RE.findall(pa_text)))
if problems:
    sys.exit("ERROR, ничего не изменено:\n" + "\n".join(problems))

NEW_IMPORTS = IMPORT_A + """
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import org.telegram.ui.Cells.TextDetailCell;"""

DECOR = '''private static int accent(Type type) {
        switch (type) {
            case CHECKLIST:
                return 0xFF4CAF50;
            case LINK:
                return 0xFF29B6F6;
            case REMINDER:
                return 0xFFFFA726;
            case PRIVATE:
                return 0xFF9C6CFF;
            default:
                return 0xFF8E9AAF;
        }
    }

    private static String emoji(Type type) {
        switch (type) {
            case CHECKLIST:
                return "\\u2705";
            case LINK:
                return "\\uD83D\\uDD17";
            case REMINDER:
                return "\\u23F0";
            case PRIVATE:
                return "\\uD83D\\uDE48";
            default:
                return "\\uD83D\\uDCCE";
        }
    }

    /** Скруглённая цветная плашка вокруг текста заметки и значок справа. */
    public static void decorate(TextDetailCell cell, Type type) {
        final GradientDrawable bg = new GradientDrawable();
        bg.setColor((accent(type) & 0x00FFFFFF) | 0x26000000);
        bg.setCornerRadius(AndroidUtilities.dp(16));
        cell.textView.setBackground(bg);
        cell.textView.setPadding(AndroidUtilities.dp(14), AndroidUtilities.dp(10), AndroidUtilities.dp(14), AndroidUtilities.dp(10));
        final ViewGroup.LayoutParams lp = cell.textView.getLayoutParams();
        if (lp instanceof FrameLayout.LayoutParams) {
            lp.width = ViewGroup.LayoutParams.MATCH_PARENT;
            cell.textView.setLayoutParams(lp);
        }
        cell.setImage(new EmojiDrawable(emoji(type)), type.title);
    }

    private static final class EmojiDrawable extends Drawable {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final String e;

        EmojiDrawable(String e) {
            this.e = e;
            p.setTextSize(AndroidUtilities.dp(22));
            p.setTextAlign(Paint.Align.CENTER);
        }

        @Override
        public void draw(Canvas c) {
            final Rect b = getBounds();
            final float y = b.centerY() - (p.descent() + p.ascent()) / 2f;
            c.drawText(e, b.centerX(), y, p);
        }

        @Override
        public void setAlpha(int a) {
            p.setAlpha(a);
        }

        @Override
        public void setColorFilter(ColorFilter f) {
        }

        @Override
        public int getOpacity() {
            return PixelFormat.TRANSLUCENT;
        }

        @Override
        public int getIntrinsicWidth() {
            return AndroidUtilities.dp(28);
        }

        @Override
        public int getIntrinsicHeight() {
            return AndroidUtilities.dp(28);
        }
    }

    '''

ns_text = ns_text.replace(IMPORT_A, NEW_IMPORTS, 1)
ns_text = ns_text.replace(FORMAT_A, DECOR + FORMAT_A, 1)
pa_text = SET_RE.sub(
    lambda m: m.group(0) + "\n                        NoteStyle.decorate(detailCell, NoteStyle.getType(getContext(), userId));",
    pa_text, count=1)

save(ns, ns_text, ns_crlf)
save(pa, pa_text, pa_crlf)
print("patched:", os.path.relpath(ns, ROOT))
print("patched:", os.path.relpath(pa, ROOT))
