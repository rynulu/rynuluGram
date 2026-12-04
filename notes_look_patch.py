#!/usr/bin/env python3
"""Оформление заметки: 7 видов фона (в т.ч. узор из ваших эмодзи), выбор цвета,
случайный стиль. Нужны уже применённые notes_types_patch.py и notes_pretty_patch.py.
Запускать из корня репозитория."""
import os
import re
import sys

ROOT = os.getcwd()

NOTE_LOOK = r'''package org.telegram.ui.Components.notes;

import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.text.InputType;
import android.widget.EditText;

import org.telegram.messenger.AndroidUtilities;

import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/** Оформление заметки: фон, цвет и эмодзи (рисуются шрифтом вашего устройства). */
public final class NoteLook {

    public enum Style {
        PLATE("Плашка"),
        EMOJI("Эмодзи-фон"),
        STICKY("Стикер"),
        NOTEBOOK("Блокнот"),
        GRADIENT("Градиент"),
        NEON("Неон"),
        GLASS("Стекло");

        public final String title;

        Style(String title) {
            this.title = title;
        }
    }

    public static final int[] COLORS = {
            0xFFE91E63, 0xFFFF7043, 0xFFFFB300, 0xFF66BB6A,
            0xFF26C6DA, 0xFF42A5F5, 0xFF9C6CFF, 0xFFEC407A
    };
    public static final String[] COLOR_NAMES = {
            "💗 Розовый", "🧡 Коралловый", "💛 Янтарный", "💚 Зелёный",
            "💠 Бирюзовый", "💙 Синий", "💜 Фиолетовый", "❤️ Малиновый"
    };
    public static final String[] EMOJI_PRESETS = {
            "💖", "🌸", "⭐", "🐻", "🎀", "🔥", "✨", "🌙", "🍓", "🐱", "🦋", "☁️"
    };
    private static final int MAX_EMOJI = 6;

    private NoteLook() {
    }

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("exteragram_note_look", Context.MODE_PRIVATE);
    }

    public static Style getStyle(Context c, long userId) {
        try {
            return Style.valueOf(prefs(c).getString("style_" + userId, Style.PLATE.name()));
        } catch (Exception e) {
            return Style.PLATE;
        }
    }

    private static void setStyle(Context c, long userId, Style s) {
        prefs(c).edit().putString("style_" + userId, s.name()).apply();
    }

    private static int getColorIndex(Context c, long userId) {
        return prefs(c).getInt("color_" + userId, -1);
    }

    private static void setColorIndex(Context c, long userId, int i) {
        prefs(c).edit().putInt("color_" + userId, i).apply();
    }

    private static String getEmoji(Context c, long userId) {
        return prefs(c).getString("emoji_" + userId, "💖");
    }

    private static void setEmoji(Context c, long userId, String s) {
        prefs(c).edit().putString("emoji_" + userId, s).apply();
    }

    /** Цвет текста для светлых «бумажных» фонов; 0 = цвет темы. */
    public static int textColor(Context c, long userId) {
        final Style s = getStyle(c, userId);
        return (s == Style.STICKY || s == Style.NOTEBOOK) ? 0xFF3E2723 : 0;
    }

    public static Drawable background(Context c, long userId, int typeAccent) {
        final int ci = getColorIndex(c, userId);
        final int accent = ci >= 0 && ci < COLORS.length ? COLORS[ci] : typeAccent;
        return new LookDrawable(getStyle(c, userId), accent, parseEmojis(getEmoji(c, userId)));
    }

    private static List<String> parseEmojis(String s) {
        final List<String> out = new ArrayList<>();
        if (s != null && !s.isEmpty()) {
            final BreakIterator it = BreakIterator.getCharacterInstance();
            it.setText(s);
            int start = it.first();
            for (int end = it.next(); end != BreakIterator.DONE; start = end, end = it.next()) {
                final String g = s.substring(start, end);
                if (!g.trim().isEmpty()) out.add(g);
                if (out.size() >= MAX_EMOJI) break;
            }
        }
        if (out.isEmpty()) out.add("💖");
        return out;
    }

    private static void run(Runnable r) {
        if (r != null) r.run();
    }

    // ------------------------------------------------------------------ меню

    public static void showMenu(final Context ctx, final long userId, final Runnable refresh) {
        final Style[] all = Style.values();
        final String[] items = new String[all.length + 2];
        for (int i = 0; i < all.length; i++) items[i] = all[i].title;
        items[all.length] = "🎨 Цвет";
        items[all.length + 1] = "🎲 Случайно";
        new AlertDialog.Builder(ctx)
                .setTitle("Оформление заметки")
                .setItems(items, (d, which) -> {
                    if (which < all.length) {
                        setStyle(ctx, userId, all[which]);
                        if (all[which] == Style.EMOJI) {
                            showEmojiPicker(ctx, userId, refresh);
                        } else {
                            run(refresh);
                        }
                    } else if (which == all.length) {
                        showColorPicker(ctx, userId, refresh);
                    } else {
                        randomize(ctx, userId);
                        run(refresh);
                    }
                })
                .setNegativeButton("Отмена", null)
                .show();
    }

    private static void randomize(Context ctx, long userId) {
        final Random r = new Random();
        final Style[] all = Style.values();
        setStyle(ctx, userId, all[r.nextInt(all.length)]);
        setColorIndex(ctx, userId, r.nextInt(COLORS.length));
        final StringBuilder sb = new StringBuilder();
        final int n = 2 + r.nextInt(2);
        for (int i = 0; i < n; i++) sb.append(EMOJI_PRESETS[r.nextInt(EMOJI_PRESETS.length)]);
        setEmoji(ctx, userId, sb.toString());
    }

    private static void showColorPicker(final Context ctx, final long userId, final Runnable refresh) {
        final String[] items = new String[COLOR_NAMES.length + 1];
        items[0] = "По виду заметки";
        System.arraycopy(COLOR_NAMES, 0, items, 1, COLOR_NAMES.length);
        new AlertDialog.Builder(ctx)
                .setTitle("Цвет")
                .setItems(items, (d, which) -> {
                    setColorIndex(ctx, userId, which - 1);
                    run(refresh);
                })
                .setNegativeButton("Отмена", null)
                .show();
    }

    private static void showEmojiPicker(final Context ctx, final long userId, final Runnable refresh) {
        final String[] items = new String[EMOJI_PRESETS.length + 1];
        System.arraycopy(EMOJI_PRESETS, 0, items, 0, EMOJI_PRESETS.length);
        items[EMOJI_PRESETS.length] = "✏️ Свои эмодзи…";
        new AlertDialog.Builder(ctx)
                .setTitle("Эмодзи на фоне")
                .setItems(items, (d, which) -> {
                    if (which < EMOJI_PRESETS.length) {
                        setEmoji(ctx, userId, EMOJI_PRESETS[which]);
                        run(refresh);
                    } else {
                        showEmojiInput(ctx, userId, refresh);
                    }
                })
                .setNegativeButton("Отмена", null)
                .show();
    }

    private static void showEmojiInput(final Context ctx, final long userId, final Runnable refresh) {
        final EditText input = new EditText(ctx);
        input.setInputType(InputType.TYPE_CLASS_TEXT);
        input.setHint("💖🌸✨ (до " + MAX_EMOJI + " штук)");
        input.setText(getEmoji(ctx, userId));
        input.setPadding(AndroidUtilities.dp(20), AndroidUtilities.dp(14), AndroidUtilities.dp(20), AndroidUtilities.dp(14));
        new AlertDialog.Builder(ctx)
                .setTitle("Свои эмодзи")
                .setView(input)
                .setPositiveButton("Готово", (d, w) -> {
                    final List<String> list = parseEmojis(input.getText().toString().trim());
                    final StringBuilder sb = new StringBuilder();
                    for (String g : list) sb.append(g);
                    setEmoji(ctx, userId, sb.toString());
                    run(refresh);
                })
                .setNegativeButton("Отмена", null)
                .show();
    }

    // ---------------------------------------------------------------- рисунок

    private static int withAlpha(int color, int alpha) {
        return (color & 0x00FFFFFF) | (alpha << 24);
    }

    private static int shiftHue(int color, float delta) {
        final float[] hsv = new float[3];
        Color.colorToHSV(color, hsv);
        hsv[0] = (hsv[0] + delta) % 360f;
        return Color.HSVToColor(hsv);
    }

    private static final class LookDrawable extends Drawable {
        private final Style style;
        private final int accent;
        private final List<String> emojis;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path clip = new Path();
        private final Path tmp = new Path();
        private final RectF rect = new RectF();
        private final float radius = AndroidUtilities.dp(16);
        private int alpha = 255;

        LookDrawable(Style style, int accent, List<String> emojis) {
            this.style = style;
            this.accent = accent;
            this.emojis = emojis;
        }

        @Override
        public void draw(Canvas canvas) {
            final Rect b = getBounds();
            if (b.isEmpty()) return;
            rect.set(b);
            clip.reset();
            clip.addRoundRect(rect, radius, radius, Path.Direction.CW);
            final int save = canvas.save();
            canvas.clipPath(clip);
            paint.setShader(null);
            paint.setStyle(Paint.Style.FILL);
            switch (style) {
                case EMOJI:
                    fill(canvas, withAlpha(accent, 0x1F));
                    drawEmojiPattern(canvas, b);
                    break;
                case STICKY:
                    drawSticky(canvas, b);
                    break;
                case NOTEBOOK:
                    drawNotebook(canvas, b);
                    break;
                case GRADIENT:
                    paint.setShader(new LinearGradient(b.left, b.top, b.right, b.bottom,
                            withAlpha(accent, 0x78), withAlpha(shiftHue(accent, 45f), 0x30), Shader.TileMode.CLAMP));
                    canvas.drawRect(rect, paint);
                    paint.setShader(null);
                    break;
                case NEON:
                    drawNeon(canvas);
                    break;
                case GLASS:
                    drawGlass(canvas, b);
                    break;
                default:
                    fill(canvas, withAlpha(accent, 0x26));
                    break;
            }
            canvas.restoreToCount(save);
        }

        private void fill(Canvas canvas, int color) {
            paint.setColor(color);
            canvas.drawRect(rect, paint);
        }

        private void drawEmojiPattern(Canvas canvas, Rect b) {
            final float size = AndroidUtilities.dp(17);
            final float step = AndroidUtilities.dp(30);
            paint.setColor(Color.BLACK);
            paint.setAlpha(100);
            paint.setTextSize(size);
            paint.setTextAlign(Paint.Align.CENTER);
            final int rows = (int) Math.ceil(b.height() / step) + 1;
            final int cols = (int) Math.ceil(b.width() / step) + 1;
            int idx = 0;
            for (int r = 0; r < rows; r++) {
                for (int c = 0; c < cols; c++) {
                    final float x = b.left + c * step + ((r & 1) == 0 ? 0f : step / 2f);
                    final float y = b.top + r * step + step / 2f;
                    final float rot = ((r * 31 + c * 17) % 41) - 20;
                    canvas.save();
                    canvas.rotate(rot, x, y);
                    canvas.drawText(emojis.get(idx % emojis.size()), x, y + size * 0.35f, paint);
                    canvas.restore();
                    idx++;
                }
            }
            paint.setAlpha(255);
        }

        private void drawSticky(Canvas canvas, Rect b) {
            fill(canvas, 0xFFFFF59D);
            final float fold = AndroidUtilities.dp(22);
            tmp.reset();
            tmp.moveTo(b.right - fold, b.bottom);
            tmp.lineTo(b.right, b.bottom - fold);
            tmp.lineTo(b.right, b.bottom);
            tmp.close();
            paint.setColor(0xFFE6D96F);
            canvas.drawPath(tmp, paint);
            paint.setColor(withAlpha(accent, 0xB0));
            final float tw = AndroidUtilities.dp(46);
            final float th = AndroidUtilities.dp(10);
            canvas.drawRect(b.centerX() - tw / 2f, b.top, b.centerX() + tw / 2f, b.top + th, paint);
        }

        private void drawNotebook(Canvas canvas, Rect b) {
            fill(canvas, 0xFFFBF8EF);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(AndroidUtilities.dpf2(1f));
            paint.setColor(0x4442A5F5);
            final float gap = AndroidUtilities.dp(24);
            for (float y = b.top + gap; y < b.bottom; y += gap) {
                canvas.drawLine(b.left, y, b.right, y, paint);
            }
            paint.setStrokeWidth(AndroidUtilities.dpf2(1.5f));
            paint.setColor(0x88E57373);
            final float mx = b.left + AndroidUtilities.dp(8);
            canvas.drawLine(mx, b.top, mx, b.bottom, paint);
            paint.setStyle(Paint.Style.FILL);
        }

        private void drawNeon(Canvas canvas) {
            fill(canvas, withAlpha(accent, 0x14));
            paint.setStyle(Paint.Style.STROKE);
            final float[] widths = {AndroidUtilities.dp(7), AndroidUtilities.dp(4), AndroidUtilities.dp(2)};
            final int[] alphas = {0x22, 0x55, 0xFF};
            final float inset = AndroidUtilities.dpf2(1f);
            final RectF r = new RectF(rect.left + inset, rect.top + inset, rect.right - inset, rect.bottom - inset);
            for (int i = 0; i < widths.length; i++) {
                paint.setStrokeWidth(widths[i]);
                paint.setColor(withAlpha(accent, alphas[i]));
                canvas.drawRoundRect(r, radius, radius, paint);
            }
            paint.setStyle(Paint.Style.FILL);
        }

        private void drawGlass(Canvas canvas, Rect b) {
            fill(canvas, 0x30FFFFFF);
            paint.setShader(new LinearGradient(0f, b.top, 0f, b.top + b.height() * 0.55f,
                    0x55FFFFFF, 0x00FFFFFF, Shader.TileMode.CLAMP));
            canvas.drawRect(rect, paint);
            paint.setShader(null);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(AndroidUtilities.dpf2(1f));
            paint.setColor(0x70FFFFFF);
            final float inset = AndroidUtilities.dpf2(0.5f);
            final RectF r = new RectF(rect.left + inset, rect.top + inset, rect.right - inset, rect.bottom - inset);
            canvas.drawRoundRect(r, radius, radius, paint);
            paint.setStyle(Paint.Style.FILL);
        }

        @Override
        public void setAlpha(int a) {
            alpha = a;
        }

        @Override
        public void setColorFilter(ColorFilter f) {
        }

        @Override
        public int getOpacity() {
            return PixelFormat.TRANSLUCENT;
        }
    }
}
'''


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
    return t.replace("\r\n", "\n"), "\r\n" in t


def save(p, t, crlf):
    if crlf:
        t = t.replace("\n", "\r\n")
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(t)


ns = find("NoteStyle.java", "Components/notes")
pa = find("ProfileActivity.java")
if not ns or not pa:
    sys.exit("ERROR: сначала запустите notes_types_patch.py и notes_pretty_patch.py")

ns_t, ns_crlf = load(ns)
pa_t, pa_crlf = load(pa)

if "NoteLook." in ns_t:
    print("already patched")
    sys.exit(0)

SIG_OLD = "public static void decorate(TextDetailCell cell, Type type) {"
SIG_NEW = "public static void decorate(TextDetailCell cell, Type type, long userId) {"
BG_RE = re.compile(
    r"final GradientDrawable bg = new GradientDrawable\(\);\s*"
    r"bg\.setColor\(\(accent\(type\) & 0x00FFFFFF\) \| 0x26000000\);\s*"
    r"bg\.setCornerRadius\(AndroidUtilities\.dp\(16\)\);\s*"
    r"cell\.textView\.setBackground\(bg\);"
)
BG_NEW = ("cell.textView.setBackground(NoteLook.background(cell.getContext(), userId, accent(type)));\n"
          "        final int tc = NoteLook.textColor(cell.getContext(), userId);\n"
          "        if (tc != 0) {\n"
          "            cell.textView.setTextColor(tc);\n"
          "        } else {\n"
          "            cell.updateColors();\n"
          "        }")
CALL_OLD = "NoteStyle.decorate(detailCell, NoteStyle.getType(getContext(), userId));"
CALL_NEW = "NoteStyle.decorate(detailCell, NoteStyle.getType(getContext(), userId), userId);"
MENU_OLD = 'o.add(R.drawable.msg_edit, "Вид заметки", () -> showNoteTypeDialog(position));'
MENU_NEW = (MENU_OLD + "\n        o.add(R.drawable.msg_edit, \"Оформление\", () -> "
            "NoteLook.showMenu(getContext(), userId, () -> listAdapter.notifyItemChanged(position)));")
IMP_OLD = "import org.telegram.ui.Components.notes.NoteStyle;"
IMP_NEW = IMP_OLD + "\nimport org.telegram.ui.Components.notes.NoteLook;"

problems = []
for label, n in [
    ("NoteStyle: сигнатура decorate", ns_t.count(SIG_OLD)),
    ("NoteStyle: блок фона", len(BG_RE.findall(ns_t))),
    ("ProfileActivity: вызов decorate", pa_t.count(CALL_OLD)),
    ("ProfileActivity: пункт меню", pa_t.count(MENU_OLD)),
    ("ProfileActivity: import NoteStyle", pa_t.count(IMP_OLD)),
]:
    if n != 1:
        problems.append("%s: найдено %d раз (нужно 1)" % (label, n))
if problems:
    sys.exit("ERROR, ничего не изменено:\n" + "\n".join(problems))

ns_t = ns_t.replace(SIG_OLD, SIG_NEW, 1)
ns_t = BG_RE.sub(lambda m: BG_NEW, ns_t, count=1)
pa_t = pa_t.replace(CALL_OLD, CALL_NEW, 1)
pa_t = pa_t.replace(MENU_OLD, MENU_NEW, 1)
pa_t = pa_t.replace(IMP_OLD, IMP_NEW, 1)

folder = os.path.dirname(ns)
with open(os.path.join(folder, "NoteLook.java"), "w", encoding="utf-8", newline="") as f:
    f.write(NOTE_LOOK)
save(ns, ns_t, ns_crlf)
save(pa, pa_t, pa_crlf)
print("written: NoteLook.java")
print("patched: NoteStyle.java, ProfileActivity.java")
