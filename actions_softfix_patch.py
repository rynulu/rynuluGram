#!/usr/bin/env python3
"""1) Double tap on "Chats": choose ANY action (first unread, top, archive, Saved Messages,
   Focus, a chosen chat, energy saving).
2) "Soft" text blur: the fog stays inside the bounds of the word (no squares in the corners
   while a hidden word is being revealed), edges fade out.
Needs gestures_focus_patch.py and textblur_patch3.py applied before.
Run from the repository root. Safe to run twice.
"""
import os
import re
import sys

ROOT = os.getcwd()
SKIP_DIRS = {".git", "build", ".gradle", "node_modules"}


def find_files(name, parent=None):
    hits = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        if name in files and (parent is None or os.path.basename(d) == parent):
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


def set_strings(path, values):
    """Replace the strings that exist, add the missing ones before </resources>."""
    text = read(path)
    changed = False
    missing = []
    for name, value in values:
        pattern = re.compile(r'(<string name="%s">)(.*?)(</string>)' % re.escape(name), re.S)
        if pattern.search(text):
            new = pattern.sub(lambda m: m.group(1) + value + m.group(3), text, count=1)
            if new != text:
                text = new
                changed = True
        else:
            missing.append((name, value))
    if missing:
        add = "".join('    <string name="%s">%s</string>\n' % (n, v) for n, v in missing)
        text = text.replace("</resources>", add + "</resources>", 1)
        changed = True
    if changed:
        write(path, text)
        print("strings updated: " + os.path.relpath(path, ROOT))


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
                // everything stays inside the bounds: the cell repaints only that area, anything outside would stick
                canvas.clipRect(bounds);
                drawMosaic(canvas, bounds, rgb, baseAlpha, t);
                break;
            case STYLE_SOFT:
                canvas.clipRect(bounds);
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

    /** Drifting fog made of overlapping soft blobs. It fades out inside the bounds, so no edges are visible. */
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
        // the outer blobs sit inside, so that their fade ends at the edge of the bounds
        final float inset = Math.min(w / 2f, step * 2.0f * 0.8f);
        final float span = w - 2f * inset;
        final int count = Math.max(2, (int) Math.ceil(span / step) + 1);
        final float spacing = span / (count - 1);
        final float cy = b.centerY();
        final int seed = b.left * 13 + b.top * 7;
        for (int i = 0; i < count; i++) {
            final float n1 = noise(i, 1, seed);
            final float n2 = noise(i, 2, seed);
            final float n3 = noise(i, 5, seed);
            final float cx = b.left + inset + i * spacing
                    + (float) Math.sin(t * (0.5f + 0.5f * n1) + n2 * TWO_PI) * step * 0.6f;
            final float cyy = cy + (float) Math.sin(t * (0.4f + 0.5f * n2) + n3 * TWO_PI) * h * 0.06f;
            final float rx = step * (1.8f + 0.6f * n1 + 0.15f * (float) Math.sin(t * 0.9f + n3 * TWO_PI));
            final float ry = h * (0.52f + 0.10f * n2 + 0.04f * (float) Math.sin(t * 0.7f + n1 * TWO_PI));
            final float a = (0.42f + 0.24f * n2) * (0.8f + 0.2f * (float) Math.sin(t * 0.8f + n3 * TWO_PI));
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

STRINGS_EN = [
    ("TabsDoubleTapAction", "Double tap action"),
    ("TabsDoubleTapActionShort", "Action"),
    ("TabsDoubleTapUnread", "Unread"),
    ("TabsDoubleTapTop", "To top"),
    ("TabsDoubleTapArchive", "Archive"),
    ("TabsDoubleTapSaved", "Saved"),
    ("TabsDoubleTapFocus", "Focus"),
    ("TabsDoubleTapChosen", "Chosen chat"),
    ("TabsDoubleTapEnergy", "Energy"),
    ("TabsDoubleTapChat", "Chat to open"),
    ("TabsDoubleTapNoChat", "Not chosen"),
]

STRINGS_RU = [
    ("TabsDoubleTapAction", "Действие двойного тапа"),
    ("TabsDoubleTapActionShort", "Действие"),
    ("TabsDoubleTapUnread", "Непрочитанные"),
    ("TabsDoubleTapTop", "Наверх"),
    ("TabsDoubleTapArchive", "Архив"),
    ("TabsDoubleTapSaved", "Избранное"),
    ("TabsDoubleTapFocus", "Фокус"),
    ("TabsDoubleTapChosen", "Выбранный чат"),
    ("TabsDoubleTapEnergy", "Экономия"),
    ("TabsDoubleTapChat", "Какой чат открывать"),
    ("TabsDoubleTapNoChat", "Не выбран"),
]


def main():
    config = find_one("ExteraConfig.kt")
    chats = find_one("ChatsPreferencesActivity.kt")
    tabs = find_one("MainTabsActivity.java")
    spoiler = find_one("SpoilerEffect.java")
    xml_en = find_one("extera.xml", parent="values", must_contain="src/main/res/")
    xml_ru = find_one("extera.xml", parent="values-ru", must_contain="src/main/res/")

    if "tabsDoubleTapAction" not in read(config) or "handleChatsDoubleTap" not in read(tabs):
        sys.exit("ERROR: apply gestures_focus_patch.py first")

    # ---- 2) soft blur stays inside the bounds
    renderer_path = os.path.join(os.path.dirname(spoiler), "TextBlurRenderer.java")
    write(renderer_path, RENDERER_JAVA.replace("__SPOILER_PKG__", package_of(spoiler)))
    print("written: " + os.path.relpath(renderer_path, ROOT))

    # ---- 1) the chosen chat is stored in the config
    patch(config, "var tabsDoubleTapChat by", [
        ("var tabsDoubleTapAction by IntegerPref(0)",
         "var tabsDoubleTapAction by IntegerPref(0)\nvar tabsDoubleTapChat by LongPref(0L)"),
    ])

    # ---- the actions themselves
    patch(tabs, "runTabAction", [
        ("        final DialogsActivity dialogs = getDialogsActivity();\n"
         "        if (dialogs == null || viewPager.getCurrentPosition() != indexToPosition(INDEX_CHATS)) {\n"
         "            return false;\n"
         "        }\n"
         "        if (ExteraConfig.getTabsDoubleTapAction() == 1) {\n"
         "            dialogs.scrollToTop(true, true);\n"
         "        } else {\n"
         "            dialogs.scrollToFirstUnread(true);\n"
         "        }\n"
         "        return true;",
         "        if (viewPager.getCurrentPosition() != indexToPosition(INDEX_CHATS)) {\n"
         "            return false;\n"
         "        }\n"
         "        runTabAction(ExteraConfig.getTabsDoubleTapAction(), getDialogsActivity());\n"
         "        return true;"),
        ("    private void toggleFocusMode() {",
         "    /** The actions that can be given to a tab bar gesture. */\n"
         "    private void runTabAction(int action, DialogsActivity dialogs) {\n"
         "        switch (action) {\n"
         "            case 1:\n"
         "                if (dialogs != null) {\n"
         "                    dialogs.scrollToTop(true, true);\n"
         "                }\n"
         "                break;\n"
         "            case 2: {\n"
         "                final android.os.Bundle args = new android.os.Bundle();\n"
         "                args.putInt(\"folderId\", 1);\n"
         "                presentFragment(new DialogsActivity(args));\n"
         "                break;\n"
         "            }\n"
         "            case 3: {\n"
         "                final android.os.Bundle args = new android.os.Bundle();\n"
         "                args.putLong(\"user_id\", getUserConfig().getClientUserId());\n"
         "                presentFragment(new ChatActivity(args));\n"
         "                break;\n"
         "            }\n"
         "            case 4:\n"
         "                if (FocusMode.isFeatureEnabled()) {\n"
         "                    toggleFocusMode();\n"
         "                }\n"
         "                break;\n"
         "            case 5: {\n"
         "                final long id = ExteraConfig.getTabsDoubleTapChat();\n"
         "                final android.os.Bundle args = new android.os.Bundle();\n"
         "                if (org.telegram.messenger.DialogObject.isUserDialog(id)) {\n"
         "                    args.putLong(\"user_id\", id);\n"
         "                } else if (org.telegram.messenger.DialogObject.isChatDialog(id)) {\n"
         "                    args.putLong(\"chat_id\", -id);\n"
         "                } else {\n"
         "                    break;\n"
         "                }\n"
         "                presentFragment(new ChatActivity(args));\n"
         "                break;\n"
         "            }\n"
         "            case 6:\n"
         "                presentFragment(new LiteModeSettingsActivity());\n"
         "                break;\n"
         "            default:\n"
         "                if (dialogs != null) {\n"
         "                    dialogs.scrollToFirstUnread(true);\n"
         "                }\n"
         "                break;\n"
         "        }\n"
         "    }\n\n"
         "    private void toggleFocusMode() {"),
    ])

    # ---- settings: list of actions + the chat picker
    edits = [
        ("FOCUS_SCHEDULE_END;", "FOCUS_SCHEDULE_END,\n        TABS_DOUBLE_TAP_CHAT;"),
        ("tabsActionOptions = arrayOf(\n"
         "            getString(R.string.TabsDoubleTapUnread),\n"
         "            getString(R.string.TabsDoubleTapTop)\n"
         "        )",
         "tabsActionOptions = arrayOf(\n"
         "            getString(R.string.TabsDoubleTapUnread),\n"
         "            getString(R.string.TabsDoubleTapTop),\n"
         "            getString(R.string.TabsDoubleTapArchive),\n"
         "            getString(R.string.TabsDoubleTapSaved),\n"
         "            getString(R.string.TabsDoubleTapFocus),\n"
         "            getString(R.string.TabsDoubleTapChosen),\n"
         "            getString(R.string.TabsDoubleTapEnergy)\n"
         "        )"),
        ('        items.add(uButton(ChatsItem.TABS_DOUBLE_TAP_ACTION, getString(R.string.TabsDoubleTapAction), '
         'value = tabsActionOptions[tabsDoubleTapAction.coerceIn(0, 1)], linkAlias = "tabsDoubleTapAction"))',
         '        items.add(uButton(ChatsItem.TABS_DOUBLE_TAP_ACTION, getString(R.string.TabsDoubleTapActionShort), '
         'value = tabsActionOptions[tabsDoubleTapAction.coerceIn(0, 6)], linkAlias = "tabsDoubleTapAction"))\n'
         '        if (tabsDoubleTapAction == 5) {\n'
         '            items.add(uButton(ChatsItem.TABS_DOUBLE_TAP_CHAT, getString(R.string.TabsDoubleTapChat), '
         'value = doubleTapChatName(), linkAlias = "tabsDoubleTapChat"))\n'
         '        }'),
        ("            ChatsItem.TABS_DOUBLE_TAP_ACTION ->\n"
         "                showListDialog(item, tabsActionOptions, getString(R.string.TabsDoubleTapAction), tabsDoubleTapAction.coerceIn(0, 1)) { i ->\n"
         "                    tabsDoubleTapAction = i\n"
         "                }",
         "            ChatsItem.TABS_DOUBLE_TAP_ACTION ->\n"
         "                showListDialog(item, tabsActionOptions, getString(R.string.TabsDoubleTapAction), tabsDoubleTapAction.coerceIn(0, 6)) { i ->\n"
         "                    tabsDoubleTapAction = i\n"
         "                    if (i == 5 && tabsDoubleTapChat == 0L) {\n"
         "                        pickDoubleTapChat()\n"
         "                    }\n"
         "                    listView.adapter.update(true)\n"
         "                }\n"
         "            ChatsItem.TABS_DOUBLE_TAP_CHAT -> pickDoubleTapChat()"),
        ("    private fun formatFocusTime(total: Int): CharSequence",
         "    private fun doubleTapChatName(): CharSequence {\n"
         "        val id = tabsDoubleTapChat\n"
         "        if (id == 0L) return getString(R.string.TabsDoubleTapNoChat)\n"
         "        val controller = messagesController\n"
         "        return if (org.telegram.messenger.DialogObject.isUserDialog(id)) {\n"
         "            controller.getUser(id)?.let { org.telegram.messenger.UserObject.getUserName(it) } ?: \"\"\n"
         "        } else {\n"
         "            controller.getChat(-id)?.title ?: \"\"\n"
         "        }\n"
         "    }\n\n"
         "    private fun pickDoubleTapChat() {\n"
         "        val args = android.os.Bundle()\n"
         "        args.putBoolean(\"onlySelect\", true)\n"
         "        args.putBoolean(\"checkCanWrite\", false)\n"
         "        val picker = org.telegram.ui.DialogsActivity(args)\n"
         "        picker.setDelegate(org.telegram.ui.DialogsActivity.DialogsActivityDelegate { fragment, dids, _, _, _, _, _, _ ->\n"
         "            if (dids.isNotEmpty()) {\n"
         "                tabsDoubleTapChat = dids[0].dialogId\n"
         "            }\n"
         "            fragment.finishFragment()\n"
         "            listView.adapter.update(true)\n"
         "            true\n"
         "        })\n"
         "        presentFragment(picker)\n"
         "    }\n\n"
         "    private fun formatFocusTime(total: Int): CharSequence"),
    ]
    patch(chats, "TABS_DOUBLE_TAP_CHAT", edits)

    set_strings(xml_en, STRINGS_EN)
    set_strings(xml_ru, STRINGS_RU)
    print("done")


if __name__ == "__main__":
    main()
