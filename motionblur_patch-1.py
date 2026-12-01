#!/usr/bin/env python3
"""Adds "Motion blur" to the fork:
  * scroll motion blur in every list (GPU RenderEffect, Android 12+)
  * background blur while screens slide over each other (open / close / swipe back)
  * settings in Settings > Chats: two switches and the strength
Needs the text blur patch (textblur_patch3.py) applied first.
Safe to run twice. Run from the repository root."""
import os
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
    import re
    m = re.search(r"^package\s+([\w.]+)", read(path), re.M)
    if not m:
        sys.exit("ERROR: no package line in " + path)
    return m.group(1)


EFFECTS_JAVA = r'''package __LIST_PKG__;

import android.graphics.RenderEffect;
import android.graphics.Shader;
import android.os.Build;
import android.view.View;

import androidx.annotation.RequiresApi;

import com.exteragram.messenger.ExteraConfig;

import org.telegram.messenger.AndroidUtilities;

import java.util.WeakHashMap;

/**
 * GPU blur effects (RenderEffect, Android 12+):
 *  - directional motion blur of a list while it scrolls
 *  - blur of the page that is being covered while screens slide over it
 * On older systems every method does nothing.
 */
public final class MotionBlurEffects {

    // {multiplier, maximum radius in px} for weak / medium / strong
    private static final float[][] SCROLL_STRENGTH = {{0.25f, 12f}, {0.45f, 24f}, {0.75f, 45f}};
    private static final float[] TRANSITION_STRENGTH = {0.5f, 1f, 1.6f};
    private static final long RESET_DELAY = 150;

    private static final WeakHashMap<View, ScrollState> scrollStates = new WeakHashMap<>();
    private static final WeakHashMap<View, Float> backdropRadius = new WeakHashMap<>();

    private MotionBlurEffects() {
    }

    private static final class ScrollState implements Runnable {
        final View view;
        float vx, vy, rx, ry;
        boolean applied;

        ScrollState(View view) {
            this.view = view;
        }

        @Override
        public void run() {
            clearScroll(view);
        }
    }

    public static boolean isSupported() {
        return Build.VERSION.SDK_INT >= Build.VERSION_CODES.S;
    }

    private static int strengthIndex() {
        final int s = ExteraConfig.getMotionBlurStrength();
        return s < 0 ? 0 : Math.min(s, 2);
    }

    /** Called from the list's scroll callback. */
    public static void onScrolled(View list, int dx, int dy) {
        if (!isSupported()) {
            return;
        }
        try {
            if (!ExteraConfig.getMotionBlurScroll()) {
                clearScroll(list);
                return;
            }
            final int min = AndroidUtilities.dp(160f);
            if (list.getWidth() < min && list.getHeight() < min) {
                return;
            }
            ScrollState s = scrollStates.get(list);
            if (s == null) {
                s = new ScrollState(list);
                scrollStates.put(list, s);
            }
            s.vx = s.vx * 0.5f + Math.abs(dx) * 0.5f;
            s.vy = s.vy * 0.5f + Math.abs(dy) * 0.5f;
            final float[] st = SCROLL_STRENGTH[strengthIndex()];
            final float rx = Math.min(s.vx * st[0], st[1]);
            final float ry = Math.min(s.vy * st[0], st[1]);
            list.removeCallbacks(s);
            if (rx < 0.5f && ry < 0.5f) {
                if (s.applied) {
                    s.applied = false;
                    Api31.clear(list);
                }
            } else {
                if (!s.applied || Math.abs(rx - s.rx) > 0.4f || Math.abs(ry - s.ry) > 0.4f) {
                    Api31.blur(list, rx, ry);
                    s.rx = rx;
                    s.ry = ry;
                    s.applied = true;
                }
                list.postDelayed(s, RESET_DELAY);
            }
        } catch (Throwable ignore) {
        }
    }

    public static void clearScroll(View list) {
        if (!isSupported()) {
            return;
        }
        try {
            final ScrollState s = scrollStates.get(list);
            if (s != null) {
                list.removeCallbacks(s);
                s.vx = 0f;
                s.vy = 0f;
                if (s.applied) {
                    s.applied = false;
                    Api31.clear(list);
                }
            }
        } catch (Throwable ignore) {
        }
    }

    /**
     * @param back   page that is being covered / uncovered
     * @param front  page that slides over it
     * @param amount 0 = back page fully visible, 1 = fully covered
     */
    public static void setBackdrop(View back, View front, float amount) {
        if (!isSupported() || back == null) {
            return;
        }
        try {
            if (!ExteraConfig.getMotionBlurTransitions() || amount <= 0.01f || amount >= 0.995f) {
                clearBackdrop(back, front);
                return;
            }
            clearIfBlurred(front);
            final float eased = amount * amount * (3f - 2f * amount);
            final float radius = AndroidUtilities.dp(14f) * TRANSITION_STRENGTH[strengthIndex()] * eased;
            if (radius < 0.5f) {
                clearIfBlurred(back);
                return;
            }
            final Float last = backdropRadius.get(back);
            if (last != null && Math.abs(last - radius) < 0.5f) {
                return;
            }
            Api31.blur(back, radius, radius);
            backdropRadius.put(back, radius);
        } catch (Throwable ignore) {
        }
    }

    public static void clearBackdrop(View a, View b) {
        clearIfBlurred(a);
        clearIfBlurred(b);
    }

    private static void clearIfBlurred(View v) {
        if (v != null && backdropRadius.remove(v) != null) {
            Api31.clear(v);
        }
    }

    @RequiresApi(Build.VERSION_CODES.S)
    private static final class Api31 {
        static void blur(View v, float rx, float ry) {
            v.setRenderEffect(RenderEffect.createBlurEffect(Math.max(rx, 0.01f), Math.max(ry, 0.01f), Shader.TileMode.CLAMP));
        }

        static void clear(View v) {
            v.setRenderEffect(null);
        }
    }
}
'''

STRINGS_EN = '''    <string name="MotionBlurScroll">Scroll motion blur</string>
    <string name="MotionBlurTransitions">Blur during transitions</string>
    <string name="MotionBlurInfo">GPU effects, require Android 12 or newer.</string>
    <string name="MotionBlurStrength">Blur strength</string>
    <string name="MotionBlurWeak">Weak</string>
    <string name="MotionBlurMedium">Medium</string>
    <string name="MotionBlurStrong">Strong</string>
'''

STRINGS_RU = '''    <string name="MotionBlurScroll">Motion blur при прокрутке</string>
    <string name="MotionBlurTransitions">Размытие при переходах</string>
    <string name="MotionBlurInfo">Эффекты на GPU, нужен Android 12 или новее.</string>
    <string name="MotionBlurStrength">Сила размытия</string>
    <string name="MotionBlurWeak">Слабая</string>
    <string name="MotionBlurMedium">Средняя</string>
    <string name="MotionBlurStrong">Сильная</string>
'''


def main():
    config = find_one("ExteraConfig.kt")
    chats = find_one("ChatsPreferencesActivity.kt")
    lists = find_one("RecyclerListView.java")
    layout = find_one("ActionBarLayout.java")
    xml_en = find_one("extera.xml", parent="values", must_contain="src/main/res/")
    xml_ru = find_one("extera.xml", parent="values-ru", must_contain="src/main/res/")

    if "TextBlurStyle" not in read(config) or "TEXT_BLUR" not in read(chats):
        sys.exit("ERROR: apply textblur_patch3.py first (Text blur is not in the repo yet)")

    list_pkg = package_of(lists)

    effects_path = os.path.join(os.path.dirname(lists), "MotionBlurEffects.java")
    write(effects_path, EFFECTS_JAVA.replace("__LIST_PKG__", list_pkg))
    print("written: " + os.path.relpath(effects_path, ROOT))

    patch(config, "motionBlurScroll", [
        ("var textBlurStyle by EnumPref(TextBlurStyle.DOTS)",
         "var textBlurStyle by EnumPref(TextBlurStyle.DOTS)\n"
         "var motionBlurScroll by BooleanPref(true)\n"
         "var motionBlurTransitions by BooleanPref(true)\n"
         "var motionBlurStrength by IntegerPref(1)"),
    ])

    patch(chats, "MOTION_BLUR_SCROLL", [
        ("TEXT_BLUR;",
         "TEXT_BLUR,\n        MOTION_BLUR_SCROLL,\n        MOTION_BLUR_TRANSITIONS,\n        MOTION_BLUR_STRENGTH;"),
        ("private lateinit var textBlurOptions: Array<CharSequence>",
         "private lateinit var textBlurOptions: Array<CharSequence>\n"
         "    private lateinit var motionBlurOptions: Array<CharSequence>"),
        ("            getString(R.string.TextBlurLines)\n        )\n",
         "            getString(R.string.TextBlurLines)\n        )\n"
         "        motionBlurOptions = arrayOf(\n"
         "            getString(R.string.MotionBlurWeak),\n"
         "            getString(R.string.MotionBlurMedium),\n"
         "            getString(R.string.MotionBlurStrong)\n"
         "        )\n"),
        ('value = textBlurOptions[textBlurStyle.ordinal], linkAlias = "textBlur"))',
         'value = textBlurOptions[textBlurStyle.ordinal], linkAlias = "textBlur"))\n'
         '        items.add(uCheck(ChatsItem.MOTION_BLUR_SCROLL, getString(R.string.MotionBlurScroll), motionBlurScroll, linkAlias = "motionBlurScroll"))\n'
         '        items.add(uCheck(ChatsItem.MOTION_BLUR_TRANSITIONS, getString(R.string.MotionBlurTransitions), motionBlurTransitions, getString(R.string.MotionBlurInfo), linkAlias = "motionBlurTransitions"))\n'
         '        items.add(uButton(ChatsItem.MOTION_BLUR_STRENGTH, getString(R.string.MotionBlurStrength), value = motionBlurOptions[motionBlurStrength.coerceIn(0, 2)], linkAlias = "motionBlurStrength"))'),
        ("ChatsItem.TEXT_BLUR -> showTextBlurSheet()",
         "ChatsItem.TEXT_BLUR -> showTextBlurSheet()\n"
         "            ChatsItem.MOTION_BLUR_SCROLL -> toggleBooleanSettingAndRefresh(item) { motionBlurScroll = it }\n"
         "            ChatsItem.MOTION_BLUR_TRANSITIONS -> toggleBooleanSettingAndRefresh(item) { motionBlurTransitions = it }\n"
         "            ChatsItem.MOTION_BLUR_STRENGTH ->\n"
         "                showListDialog(item, motionBlurOptions, getString(R.string.MotionBlurStrength), motionBlurStrength.coerceIn(0, 2)) { i ->\n"
         "                    motionBlurStrength = i\n"
         "                }"),
    ])

    patch(lists, "MotionBlurEffects", [
        ("checkStopHeavyOperations(newState);",
         "checkStopHeavyOperations(newState);\n"
         "                if (newState == SCROLL_STATE_IDLE) {\n"
         "                    MotionBlurEffects.clearScroll(RecyclerListView.this);\n"
         "                }"),
        ("            public void onScrolled(RecyclerView recyclerView, int dx, int dy) {\n"
         "                if (onScrollListener != null) {\n"
         "                    onScrollListener.onScrolled(recyclerView, dx, dy);",
         "            public void onScrolled(RecyclerView recyclerView, int dx, int dy) {\n"
         "                MotionBlurEffects.onScrolled(RecyclerListView.this, dx, dy);\n"
         "                if (onScrollListener != null) {\n"
         "                    onScrollListener.onScrolled(recyclerView, dx, dy);"),
        ("        super.onDetachedFromWindow();\n        selectorPosition = NO_POSITION;",
         "        super.onDetachedFromWindow();\n        MotionBlurEffects.clearScroll(this);\n        selectorPosition = NO_POSITION;"),
    ])

    patch(layout, "MotionBlurEffects", [
        ("import com.exteragram.messenger.ExteraConfig;",
         "import com.exteragram.messenger.ExteraConfig;\nimport " + list_pkg + ".MotionBlurEffects;"),
        ("prevFragment.onSlideProgress(false, progress);",
         "prevFragment.onSlideProgress(false, progress);\n"
         "            MotionBlurEffects.setBackdrop(getBackgroundView(), getForegroundView(), 1f - progress);"),
    ])

    patch(xml_en, "MotionBlurScroll", [("</resources>", STRINGS_EN + "</resources>")])
    patch(xml_ru, "MotionBlurScroll", [("</resources>", STRINGS_RU + "</resources>")])
    print("done")


if __name__ == "__main__":
    main()
