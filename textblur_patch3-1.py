#!/usr/bin/env python3
"""Adds the "Text blur" setting (dots / mosaic / soft / lines) to the fork.
Safe to run twice: files that are already patched are skipped.
Run from the repository root."""
import os
import re
import sys

ROOT = os.getcwd()
SKIP_DIRS = {".git", "build", ".gradle", "node_modules"}


def find_files(name, parent=None):
    hits = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        if name in files:
            if parent is None or os.path.basename(d) == parent:
                hits.append(os.path.join(d, name))
    return hits


def find_one(name, parent=None, must_contain=None):
    hits = find_files(name, parent)
    if must_contain:
        hits = [h for h in hits if must_contain in h.replace(os.sep, "/")]
    if len(hits) != 1:
        sys.exit("ERROR: expected exactly one %s, found %d: %s" % (name, len(hits), hits))
    return hits[0]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def patch(path, marker, edits):
    text = read(path)
    if marker in text:
        print("skip (already patched): " + os.path.relpath(path, ROOT))
        return
    crlf = "\r\n" in text
    if crlf:
        text = text.replace("\r\n", "\n")
    for anchor, repl in edits:
        n = text.count(anchor)
        if n != 1:
            sys.exit("ERROR: anchor found %d times (need 1) in %s:\n%s" % (n, path, anchor))
        text = text.replace(anchor, repl, 1)
    if crlf:
        text = text.replace("\n", "\r\n")
    write(path, text)
    print("patched: " + os.path.relpath(path, ROOT))


def package_of(path):
    m = re.search(r"^package\s+([\w.]+)", read(path), re.M)
    if not m:
        sys.exit("ERROR: no package line in " + path)
    return m.group(1)


# ---------------------------------------------------------------- new files

RENDERER_JAVA = r'''package __SPOILER_PKG__;

import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.Rect;
import android.graphics.Shader;

import com.exteragram.messenger.ExteraConfig;

import org.telegram.messenger.AndroidUtilities;

/**
 * Alternative looks for hidden (spoiler) text, all of them animated and with feathered edges.
 * DOTS is the stock particle effect, drawn by SpoilerEffect itself.
 */
public final class TextBlurRenderer {

    public static final int STYLE_DOTS = 0;
    public static final int STYLE_MOSAIC = 1;
    public static final int STYLE_SOFT = 2;
    public static final int STYLE_LINES = 3;

    private static final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final float[] SOFT_POSITIONS = {0f, 0.3f, 0.55f, 0.8f, 1f};
    private static final float TWO_PI = (float) (Math.PI * 2.0);
    private static RadialGradient softShader;
    private static int softShaderRgb;

    private TextBlurRenderer() {
    }

    public static int getStyle() {
        try {
            return ExteraConfig.getTextBlurStyle().ordinal();
        } catch (Throwable ignore) {
            return STYLE_DOTS;
        }
    }

    public static void draw(Canvas canvas, Rect bounds, int color, int alpha, int style, long uptimeMillis) {
        if (bounds.isEmpty() || Color.alpha(color) == 0) {
            return;
        }
        final int baseAlpha = Math.round(Color.alpha(color) * (alpha / 255f));
        final int rgb = color & 0x00FFFFFF;
        final float t = (uptimeMillis % 3600000L) / 1000f;
        final int save = canvas.save();
        paint.setStyle(Paint.Style.FILL);
        paint.setShader(null);
        switch (style) {
            case STYLE_MOSAIC:
                final int pad = AndroidUtilities.dp(8f);
                canvas.clipRect(bounds.left - pad, bounds.top, bounds.right + pad, bounds.bottom);
                drawMosaic(canvas, bounds, rgb, baseAlpha, t);
                break;
            case STYLE_SOFT:
                // no clipping: the fog fades out by itself and spills a little past the text
                drawSoft(canvas, bounds, rgb, baseAlpha, t);
                break;
            case STYLE_LINES:
                canvas.clipRect(bounds);
                drawLines(canvas, bounds, rgb, baseAlpha, t);
                break;
            default:
                break;
        }
        paint.setShader(null);
        canvas.restoreToCount(save);
    }

    private static float noise(int x, int y, int seed) {
        int h = x * 374761393 + y * 668265263 + seed * 1274126177;
        h = (h ^ (h >>> 13)) * 1274126177;
        h ^= (h >>> 16);
        return (h & 0xFFFF) / 65535f;
    }

    private static float smooth(float x) {
        if (x < 0f) {
            x = 0f;
        } else if (x > 1f) {
            x = 1f;
        }
        return x * x * (3f - 2f * x);
    }

    /** Pixels that flicker softly; the outer cells fade out so the edges are fuzzy. */
    private static void drawMosaic(Canvas canvas, Rect b, int rgb, int baseAlpha, float t) {
        final float target = AndroidUtilities.dpf2(3.6f);
        final int cols = Math.max(1, Math.round(b.width() / target));
        final int rows = Math.max(1, Math.round(b.height() / target));
        final float cw = b.width() / (float) cols;
        final float ch = b.height() / (float) rows;
        final float gap = Math.min(1f, Math.min(cw, ch) * 0.12f);
        final int seed = b.left * 31 + b.top * 17;
        final float phase = t * 7f;
        final int f0 = (int) Math.floor(phase);
        final float mix = smooth(phase - f0);
        for (int r = 0; r < rows; r++) {
            final float ey = smooth(Math.min(r + 0.5f, rows - r - 0.5f) / 1.6f);
            for (int c = -1; c <= cols; c++) {
                final float dx = Math.min(c + 0.5f, cols - c - 0.5f);
                final float fade = smooth((dx + 1.5f) / 5f) * (0.25f + 0.75f * ey);
                if (fade <= 0.01f) {
                    continue;
                }
                final float n = noise(c, r, seed + f0) * (1f - mix) + noise(c, r, seed + f0 + 1) * mix;
                if (n < 0.12f) {
                    continue;
                }
                final float a = (0.25f + 0.75f * ((n - 0.12f) / 0.88f)) * fade;
                paint.setColor(rgb | (Math.round(baseAlpha * a) << 24));
                final float l = b.left + c * cw;
                final float tp = b.top + r * ch;
                canvas.drawRect(l, tp, l + cw - gap, tp + ch - gap, paint);
            }
        }
    }

    /** Drifting fog made of overlapping soft blobs. */
    private static void drawSoft(Canvas canvas, Rect b, int rgb, int baseAlpha, float t) {
        if (softShader == null || softShaderRgb != rgb) {
            softShader = new RadialGradient(0f, 0f, 1f,
                    new int[]{rgb | 0xFF000000, rgb | 0xB0000000, rgb | 0x55000000, rgb | 0x14000000, rgb},
                    SOFT_POSITIONS, Shader.TileMode.CLAMP);
            softShaderRgb = rgb;
        }
        paint.setShader(softShader);
        final float h = b.height();
        final float w = b.width();
        final float step = Math.max(AndroidUtilities.dpf2(3f), h * 0.26f);
        final int count = Math.max(2, (int) Math.ceil(w / step) + 1);
        final float spacing = w / (count - 1);
        final float cy = b.centerY();
        final int seed = b.left * 13 + b.top * 7;
        for (int i = 0; i < count; i++) {
            final float n1 = noise(i, 1, seed);
            final float n2 = noise(i, 2, seed);
            final float n3 = noise(i, 5, seed);
            final float cx = b.left + i * spacing
                    + (float) Math.sin(t * (0.5f + 0.5f * n1) + n2 * TWO_PI) * step * 0.9f;
            final float cyy = cy + (float) Math.sin(t * (0.4f + 0.5f * n2) + n3 * TWO_PI) * h * 0.12f;
            final float rx = step * (2.4f + 0.9f * n1 + 0.25f * (float) Math.sin(t * 0.9f + n3 * TWO_PI));
            final float ry = h * (0.62f + 0.22f * n2 + 0.08f * (float) Math.sin(t * 0.7f + n1 * TWO_PI));
            float a = (0.34f + 0.22f * n2) * (0.8f + 0.2f * (float) Math.sin(t * 0.8f + n3 * TWO_PI));
            if (i == 0 || i == count - 1) {
                a *= 0.8f;
            }
            paint.setAlpha(Math.round(baseAlpha * a));
            canvas.save();
            canvas.translate(cx, cyy);
            canvas.scale(rx, ry);
            canvas.drawCircle(0f, 0f, 1f, paint);
            canvas.restore();
        }
        paint.setShader(null);
    }

    /** Thin lines with a brightness wave running along them; the ends fade out. */
    private static void drawLines(Canvas canvas, Rect b, int rgb, int baseAlpha, float t) {
        final float pitch = AndroidUtilities.dpf2(3.4f);
        final float thick = AndroidUtilities.dpf2(1.5f);
        final int rows = Math.max(1, (int) (b.height() / pitch));
        final float offset = (b.height() - rows * pitch) / 2f + (pitch - thick) / 2f;
        final float seg = AndroidUtilities.dpf2(3f);
        final int segs = Math.max(1, (int) Math.ceil(b.width() / seg));
        for (int r = 0; r < rows; r++) {
            final float y = b.top + offset + r * pitch;
            final float rowPhase = r * 1.7f;
            for (int i = 0; i < segs; i++) {
                final float dx = Math.min(i + 0.5f, segs - i - 0.5f);
                final float fade = smooth(dx / 5f);
                final float wave = 0.5f + 0.5f * (float) Math.sin(i * 0.33f - t * 2.4f + rowPhase);
                final float a = (0.15f + 0.80f * wave) * fade;
                if (a <= 0.01f) {
                    continue;
                }
                paint.setColor(rgb | (Math.round(baseAlpha * a) << 24));
                final float l = b.left + i * seg;
                final float rt = (i == segs - 1) ? b.right : l + seg;
                canvas.drawRect(l, y, rt, y + thick, paint);
            }
        }
    }
}
'''

SHEET_KT = r'''package __CHATS_PKG__

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import com.exteragram.messenger.TextBlurStyle
import org.telegram.messenger.AndroidUtilities
import org.telegram.messenger.LocaleController.getString
import org.telegram.messenger.R
import org.telegram.ui.ActionBar.Theme
import __SPOILER_PKG__.SpoilerEffect

private fun dpi(value: Float): Int = AndroidUtilities.dp(value)

/** Card for the bottom sheet: title, live preview and four style buttons. */
class TextBlurSheetView(
    context: Context,
    private val currentStyle: () -> TextBlurStyle,
    private val onSelected: (TextBlurStyle) -> Unit
) : LinearLayout(context) {

    private val preview = PreviewView(context)
    private val chips = ArrayList<Pair<TextBlurStyle, TextView>>()

    init {
        orientation = LinearLayout.VERTICAL
        setPadding(dpi(20f), dpi(16f), dpi(20f), dpi(24f))

        val title = TextView(context)
        title.text = getString(R.string.TextBlurTitle)
        title.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText))
        title.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 18f)
        title.typeface = Typeface.DEFAULT_BOLD
        addView(title, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))

        val previewParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dpi(110f))
        previewParams.topMargin = dpi(14f)
        addView(preview, previewParams)

        val row = LinearLayout(context)
        row.orientation = LinearLayout.HORIZONTAL
        val options = listOf(
            TextBlurStyle.DOTS to getString(R.string.TextBlurDots),
            TextBlurStyle.MOSAIC to getString(R.string.TextBlurMosaic),
            TextBlurStyle.SOFT to getString(R.string.TextBlurSoft),
            TextBlurStyle.LINES to getString(R.string.TextBlurLines)
        )
        options.forEachIndexed { index, option ->
            val style = option.first
            val chip = TextView(context)
            chip.text = option.second
            chip.gravity = Gravity.CENTER
            chip.maxLines = 1
            chip.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13f)
            chip.typeface = Typeface.DEFAULT_BOLD
            chip.setPadding(dpi(2f), dpi(10f), dpi(2f), dpi(10f))
            chip.setOnClickListener { select(style) }
            val lp = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
            if (index > 0) lp.leftMargin = dpi(6f)
            row.addView(chip, lp)
            chips.add(Pair(style, chip))
        }
        val rowParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        rowParams.topMargin = dpi(16f)
        addView(row, rowParams)

        updateChips()
    }

    private fun select(style: TextBlurStyle) {
        if (style == currentStyle()) return
        onSelected(style)
        updateChips()
        preview.invalidate()
    }

    private fun updateChips() {
        val accent = Theme.getColor(Theme.key_featuredStickers_addButton)
        val onAccent = Theme.getColor(Theme.key_featuredStickers_buttonText)
        val selected = currentStyle()
        for (entry in chips) {
            val chip = entry.second
            val bg = GradientDrawable()
            bg.cornerRadius = dpi(22f).toFloat()
            if (entry.first == selected) {
                bg.setColor(accent)
                chip.setTextColor(onAccent)
            } else {
                bg.setColor(Color.TRANSPARENT)
                bg.setStroke(dpi(1.5f), accent)
                chip.setTextColor(accent)
            }
            chip.background = bg
        }
    }

    private class PreviewView(context: Context) : View(context) {
        private val effect = SpoilerEffect()
        private val bgPaint = Paint(Paint.ANTI_ALIAS_FLAG)
        private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG)
        private val rect = RectF()

        init {
            textPaint.typeface = Typeface.DEFAULT_BOLD
            effect.setParentView(this)
        }

        override fun onDraw(canvas: Canvas) {
            val w = width.toFloat()
            val h = height.toFloat()
            bgPaint.color = Theme.getColor(Theme.key_windowBackgroundGray)
            rect.set(0f, 0f, w, h)
            val radius = dpi(16f).toFloat()
            canvas.drawRoundRect(rect, radius, radius, bgPaint)

            val textColor = Theme.getColor(Theme.key_windowBackgroundWhiteBlackText)
            textPaint.color = textColor
            textPaint.textSize = dpi(18f).toFloat()
            val pad = dpi(16f)
            canvas.drawText("tgk", pad.toFloat(), h * 0.40f, textPaint)

            val top = (h * 0.52f).toInt()
            effect.setBounds(pad, top, width - pad, top + dpi(34f))
            effect.setColor(textColor)
            effect.draw(canvas)
        }
    }
}
'''

STRINGS_EN = '''    <string name="TextBlurTitle">Text blur</string>
    <string name="TextBlurDots">Dots</string>
    <string name="TextBlurMosaic">Mosaic</string>
    <string name="TextBlurSoft">Soft</string>
    <string name="TextBlurLines">Lines</string>
'''

STRINGS_RU = '''    <string name="TextBlurTitle">Размытие текста</string>
    <string name="TextBlurDots">Точки</string>
    <string name="TextBlurMosaic">Мозаика</string>
    <string name="TextBlurSoft">Мягкое</string>
    <string name="TextBlurLines">Строки</string>
'''


def main():
    config = find_one("ExteraConfig.kt")
    chats = find_one("ChatsPreferencesActivity.kt")
    spoiler = find_one("SpoilerEffect.java")
    xml_en = find_one("extera.xml", parent="values", must_contain="src/main/res/")
    xml_ru = find_one("extera.xml", parent="values-ru", must_contain="src/main/res/")

    spoiler_pkg = package_of(spoiler)
    chats_pkg = package_of(chats)

    # 1. new source files
    renderer_path = os.path.join(os.path.dirname(spoiler), "TextBlurRenderer.java")
    write(renderer_path, RENDERER_JAVA.replace("__SPOILER_PKG__", spoiler_pkg))
    print("written: " + os.path.relpath(renderer_path, ROOT))
    sheet_path = os.path.join(os.path.dirname(chats), "TextBlurSheetView.kt")
    write(sheet_path, SHEET_KT.replace("__CHATS_PKG__", chats_pkg).replace("__SPOILER_PKG__", spoiler_pkg))
    print("written: " + os.path.relpath(sheet_path, ROOT))

    # 2. the setting itself
    patch(config, "TextBlurStyle", [
        ("enum class VideoMessagesCamera(override val prefId: Int) : PrefEnum {",
         "enum class TextBlurStyle(override val prefId: Int) : PrefEnum {\n"
         "    DOTS(0),\n    MOSAIC(1),\n    SOFT(2),\n    LINES(3)\n}\n\n"
         "enum class VideoMessagesCamera(override val prefId: Int) : PrefEnum {"),
        ("var stickerTimeMode by EnumPref(StickerTimeMode.DEFAULT)",
         "var stickerTimeMode by EnumPref(StickerTimeMode.DEFAULT)\n"
         "var textBlurStyle by EnumPref(TextBlurStyle.DOTS)"),
    ])

    # 3. settings screen: row + card
    patch(chats, "TEXT_BLUR", [
        ("import org.telegram.ui.ActionBar.ActionBarMenuItem",
         "import org.telegram.ui.ActionBar.ActionBarMenuItem\nimport org.telegram.ui.ActionBar.BottomSheet"),
        ("SHOW_FORWARDS_COUNT;",
         "SHOW_FORWARDS_COUNT,\n        TEXT_BLUR;"),
        ("private lateinit var recognitionLanguageOptions: Array<CharSequence>",
         "private lateinit var recognitionLanguageOptions: Array<CharSequence>\n"
         "    private lateinit var textBlurOptions: Array<CharSequence>"),
        ("recognitionLanguageOptions = languageCodes.map {",
         "textBlurOptions = arrayOf(\n"
         "            getString(R.string.TextBlurDots),\n"
         "            getString(R.string.TextBlurMosaic),\n"
         "            getString(R.string.TextBlurSoft),\n"
         "            getString(R.string.TextBlurLines)\n"
         "        )\n"
         "        recognitionLanguageOptions = languageCodes.map {"),
        ("items.add(UItem.asCustom(ChatsItem.MESSAGES_PREVIEW.id, messagesPreviewCell))",
         "items.add(UItem.asCustom(ChatsItem.MESSAGES_PREVIEW.id, messagesPreviewCell))\n"
         "        items.add(uButton(ChatsItem.TEXT_BLUR, getString(R.string.TextBlurTitle), "
         "value = textBlurOptions[textBlurStyle.ordinal], linkAlias = \"textBlur\"))"),
        ("ChatsItem.SPEECH_RECOGNITION_LANGUAGE -> handleSpeechRecognitionLanguageClick(item)",
         "ChatsItem.TEXT_BLUR -> showTextBlurSheet()\n"
         "            ChatsItem.SPEECH_RECOGNITION_LANGUAGE -> handleSpeechRecognitionLanguageClick(item)"),
        ("private fun updateReplySettings() {",
         "private fun showTextBlurSheet() {\n"
         "        val before = textBlurStyle\n"
         "        val card = TextBlurSheetView(context, { textBlurStyle }, { textBlurStyle = it })\n"
         "        val sheet = BottomSheet.Builder(context).setCustomView(card).show()\n"
         "        sheet.setOnDismissListener(Runnable {\n"
         "            if (textBlurStyle != before) parentLayout.rebuildFragments(0)\n"
         "            listView.adapter.update(true)\n"
         "        })\n"
         "    }\n\n"
         "    private fun updateReplySettings() {"),
    ])

    # 3b. repair for repos patched by the first version of this script:
    # BottomSheet has two setOnDismissListener overloads, a bare lambda is ambiguous
    text = read(chats)
    bad = "        sheet.setOnDismissListener {\n"
    if bad in text:
        text = text.replace(bad, "        sheet.setOnDismissListener(Runnable {\n", 1)
        marker = "            listView.adapter.update(true)\n        }\n    }\n\n    private fun updateReplySettings"
        if marker not in text:
            sys.exit("ERROR: cannot repair showTextBlurSheet, send me the file")
        text = text.replace(marker, "            listView.adapter.update(true)\n        })\n    }\n\n    private fun updateReplySettings", 1)
        write(chats, text)
        print("repaired: setOnDismissListener in " + os.path.relpath(chats, ROOT))

    # 4. rendering: use the chosen style when drawing spoilers
    patch(spoiler, "TextBlurRenderer", [
        ("final Paint shaderPaint = SpoilerEffectBitmapFactory.getInstance().getPaint();",
         "final int textBlurStyle = TextBlurRenderer.getStyle();\n"
         "        if (textBlurStyle != TextBlurRenderer.STYLE_DOTS) {\n"
         "            TextBlurRenderer.draw(canvas, bounds, lastColor, mAlpha, textBlurStyle, android.os.SystemClock.uptimeMillis());\n"
         "            if (LiteMode.isEnabled(LiteMode.FLAG_CHAT_SPOILER)) {\n"
         "                Choreographer60FpsContent.getInstance().postInvalidateDrawable(this);\n"
         "            }\n"
         "            return;\n"
         "        }\n\n"
         "        final Paint shaderPaint = SpoilerEffectBitmapFactory.getInstance().getPaint();"),
    ])

    # 4b. repair: first version drew without animation
    text = read(spoiler)
    old_call = ("            TextBlurRenderer.draw(canvas, bounds, lastColor, mAlpha, textBlurStyle);\n"
                "            return;\n")
    if old_call in text:
        new_call = ("            TextBlurRenderer.draw(canvas, bounds, lastColor, mAlpha, textBlurStyle, android.os.SystemClock.uptimeMillis());\n"
                    "            if (LiteMode.isEnabled(LiteMode.FLAG_CHAT_SPOILER)) {\n"
                    "                Choreographer60FpsContent.getInstance().postInvalidateDrawable(this);\n"
                    "            }\n"
                    "            return;\n")
        write(spoiler, text.replace(old_call, new_call, 1))
        print("repaired: animation in " + os.path.relpath(spoiler, ROOT))

    # 5. strings
    patch(xml_en, "TextBlurTitle", [("</resources>", STRINGS_EN + "</resources>")])
    patch(xml_ru, "TextBlurTitle", [("</resources>", STRINGS_RU + "</resources>")])
    print("done")


if __name__ == "__main__":
    main()
