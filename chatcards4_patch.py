#!/usr/bin/env python3
"""Карточки чатов v3: ровная обводка, подсветка нажатия остаётся внутри карточки,
подписанные ползунки, размер и положение фото закреплённых.
Запускать после chatcards_patch.py, chatcards2_patch.py. Всё или ничего. Из корня репозитория."""
import os
import sys

ROOT = os.getcwd()
CARDS_JAVA = 'package org.telegram.ui.Components;\n\nimport static org.telegram.messenger.AndroidUtilities.dp;\n\nimport android.content.Context;\nimport android.graphics.Bitmap;\nimport android.graphics.BitmapFactory;\nimport android.graphics.Canvas;\nimport android.graphics.LinearGradient;\nimport android.graphics.Outline;\nimport android.graphics.Paint;\nimport android.graphics.Path;\nimport android.graphics.PorterDuff;\nimport android.graphics.PorterDuffXfermode;\nimport android.graphics.Rect;\nimport android.graphics.RectF;\nimport android.graphics.Shader;\nimport android.net.Uri;\nimport android.view.View;\nimport android.view.ViewOutlineProvider;\n\nimport androidx.recyclerview.widget.RecyclerView;\n\nimport com.exteragram.messenger.ExteraConfig;\n\nimport org.telegram.messenger.AndroidUtilities;\nimport org.telegram.messenger.ApplicationLoader;\nimport org.telegram.messenger.FileLog;\nimport org.telegram.tgnet.TLRPC;\nimport org.telegram.ui.ActionBar.Theme;\nimport org.telegram.ui.Cells.DialogCell;\n\nimport java.io.File;\nimport java.io.FileOutputStream;\nimport java.io.InputStream;\nimport java.util.ArrayList;\nimport java.util.Collections;\nimport java.util.Comparator;\nimport java.util.WeakHashMap;\n\n/**\n * Две большие карточки в списке чатов (закреплённые и обычные), фон из галереи и обводка.\n */\npublic class ChatCards {\n\n    private static final String[] FILE_NAMES = {"chat_cards_bg.jpg", "chat_list_bg.jpg"};\n    private static final int MAX_SIDE = 1080;\n\n    private static final Bitmap[] bitmaps = new Bitmap[2];\n    private static final int[] blurs = {-1, -1};\n    private static final long[] stamps = new long[2];\n    private static final int[] hasState = {-1, -1};\n\n    private static final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);\n    private static final Paint bitmapPaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);\n    private static final Paint maskPaint = new Paint(Paint.ANTI_ALIAS_FLAG);\n    private static final Paint strokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);\n    private static final Path clipPath = new Path();\n    private static final RectF rect = new RectF();\n    private static final Rect src = new Rect();\n    private static final ArrayList<DialogCell> cells = new ArrayList<>();\n    private static final Comparator<DialogCell> BY_Y = (a, b) -> Float.compare(a.getY(), b.getY());\n\n    private static final WeakHashMap<View, Integer> clipState = new WeakHashMap<>();\n    private static final ViewOutlineProvider PROVIDER = new ViewOutlineProvider() {\n        @Override\n        public void getOutline(View view, Outline o) {\n            final Integer c = clipState.get(view);\n            final int w = view.getWidth();\n            final int h = view.getHeight();\n            if (c == null || c == 0) {\n                o.setRect(0, 0, w, h);\n                return;\n            }\n            final int r = c >> 3;\n            final boolean top = (c & 2) != 0;\n            final boolean bottom = (c & 4) != 0;\n            final int inset = dp(9);\n            if (!top && !bottom) {\n                o.setRect(inset, 0, w - inset, h);\n                return;\n            }\n            o.setRoundRect(inset, top ? dp(4) : -r * 2, w - inset, bottom ? h - dp(4) : h + r * 2, r);\n        }\n    };\n\n    static {\n        maskPaint.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.DST_IN));\n        strokePaint.setStyle(Paint.Style.STROKE);\n    }\n\n    // ------------------------------------------------------------- файл фона\n\n    public static File file(int slot) {\n        return new File(ApplicationLoader.applicationContext.getFilesDir(), FILE_NAMES[slot]);\n    }\n\n    public static boolean hasBg() {\n        return has(0);\n    }\n\n    public static boolean hasUnderBg() {\n        return has(1);\n    }\n\n    private static boolean has(int slot) {\n        if (hasState[slot] < 0) {\n            hasState[slot] = file(slot).exists() ? 1 : 0;\n        }\n        return hasState[slot] == 1;\n    }\n\n    public static void reset() {\n        for (int i = 0; i < 2; i++) {\n            bitmaps[i] = null;\n            blurs[i] = -1;\n            hasState[i] = -1;\n        }\n    }\n\n    public static void removeBg() {\n        try {\n            file(0).delete();\n        } catch (Throwable e) {\n            FileLog.e(e);\n        }\n        reset();\n    }\n\n    public static boolean importImage(Context context, Uri uri) {\n        return importImage(context, uri, 0);\n    }\n\n    public static boolean importImage(Context context, Uri uri, int slot) {\n        if (context == null || uri == null) {\n            return false;\n        }\n        try {\n            final BitmapFactory.Options bounds = new BitmapFactory.Options();\n            bounds.inJustDecodeBounds = true;\n            try (InputStream in = context.getContentResolver().openInputStream(uri)) {\n                BitmapFactory.decodeStream(in, null, bounds);\n            }\n            int sample = 1;\n            while (Math.max(bounds.outWidth, bounds.outHeight) / sample > MAX_SIDE * 2) {\n                sample *= 2;\n            }\n            final BitmapFactory.Options opts = new BitmapFactory.Options();\n            opts.inSampleSize = sample;\n            Bitmap bmp;\n            try (InputStream in = context.getContentResolver().openInputStream(uri)) {\n                bmp = BitmapFactory.decodeStream(in, null, opts);\n            }\n            if (bmp == null) {\n                return false;\n            }\n            final int max = Math.max(bmp.getWidth(), bmp.getHeight());\n            if (max > MAX_SIDE) {\n                final float k = (float) MAX_SIDE / max;\n                bmp = Bitmap.createScaledBitmap(bmp, Math.max(1, Math.round(bmp.getWidth() * k)), Math.max(1, Math.round(bmp.getHeight() * k)), true);\n            }\n            try (FileOutputStream out = new FileOutputStream(file(slot))) {\n                bmp.compress(Bitmap.CompressFormat.JPEG, 90, out);\n            }\n            reset();\n            return true;\n        } catch (Throwable e) {\n            FileLog.e(e);\n            return false;\n        }\n    }\n\n    private static Bitmap background(int slot) {\n        final int blur = Math.max(0, Math.min(100, ExteraConfig.getChatCardsBlur()));\n        final File f = file(slot);\n        final long stamp = f.lastModified();\n        if (bitmaps[slot] != null && blurs[slot] == blur && stamps[slot] == stamp) {\n            return bitmaps[slot];\n        }\n        try {\n            Bitmap b = BitmapFactory.decodeFile(f.getAbsolutePath());\n            if (b == null) {\n                return null;\n            }\n            if (blur > 0) {\n                b = blurred(b, blur);\n            }\n            bitmaps[slot] = b;\n            blurs[slot] = blur;\n            stamps[slot] = stamp;\n            return b;\n        } catch (Throwable e) {\n            FileLog.e(e);\n            return null;\n        }\n    }\n\n    private static Bitmap blurred(Bitmap source, int amount) {\n        final float scale = 1f + amount / 6f;\n        final int w = Math.max(24, Math.round(source.getWidth() / scale));\n        final int h = Math.max(24, Math.round(source.getHeight() / scale));\n        final Bitmap small = Bitmap.createScaledBitmap(source, w, h, true).copy(Bitmap.Config.ARGB_8888, true);\n        final int[] px = new int[w * h];\n        small.getPixels(px, 0, w, 0, 0, w, h);\n        final int r = 2;\n        boxBlur(px, w, h, r, true);\n        boxBlur(px, w, h, r, false);\n        boxBlur(px, w, h, r, true);\n        boxBlur(px, w, h, r, false);\n        small.setPixels(px, 0, w, 0, 0, w, h);\n        return small;\n    }\n\n    private static void boxBlur(int[] px, int w, int h, int r, boolean horizontal) {\n        final int lines = horizontal ? h : w;\n        final int len = horizontal ? w : h;\n        final int[] tmp = new int[len];\n        for (int line = 0; line < lines; line++) {\n            for (int i = 0; i < len; i++) {\n                int a = 0, rr = 0, g = 0, b = 0, cnt = 0;\n                for (int k = -r; k <= r; k++) {\n                    int idx = i + k;\n                    if (idx < 0) {\n                        idx = 0;\n                    } else if (idx >= len) {\n                        idx = len - 1;\n                    }\n                    final int p = horizontal ? px[line * w + idx] : px[idx * w + line];\n                    a += (p >>> 24);\n                    rr += (p >> 16) & 0xFF;\n                    g += (p >> 8) & 0xFF;\n                    b += p & 0xFF;\n                    cnt++;\n                }\n                tmp[i] = ((a / cnt) << 24) | ((rr / cnt) << 16) | ((g / cnt) << 8) | (b / cnt);\n            }\n            for (int i = 0; i < len; i++) {\n                if (horizontal) {\n                    px[line * w + i] = tmp[i];\n                } else {\n                    px[i * w + line] = tmp[i];\n                }\n            }\n        }\n    }\n\n    // --------------------------------------------------------------- рисование\n\n    public static void draw(Canvas canvas, RecyclerView list) {\n        try {\n            drawInternal(canvas, list);\n        } catch (Throwable e) {\n            FileLog.e(e);\n        }\n    }\n\n    private static void setClip(View cell, int code) {\n        final Integer old = clipState.get(cell);\n        final int o = old == null ? 0 : old;\n        if (o == code) {\n            return;\n        }\n        clipState.put(cell, code);\n        if (code == 0) {\n            cell.setClipToOutline(false);\n        } else {\n            cell.setOutlineProvider(PROVIDER);\n            cell.setClipToOutline(true);\n            cell.invalidateOutline();\n        }\n    }\n\n    private static void releaseClips(RecyclerView list) {\n        for (int i = 0; i < list.getChildCount(); i++) {\n            final View v = list.getChildAt(i);\n            if (v instanceof DialogCell) {\n                setClip(v, 0);\n            }\n        }\n    }\n\n    private static int radiusPx() {\n        return Math.round(dp(Math.max(10f, Math.min(28f, ExteraConfig.getSectionRadius()))));\n    }\n\n    private static void drawInternal(Canvas canvas, RecyclerView list) {\n        final boolean merge = ExteraConfig.getChatCardsMerge();\n        final boolean outline = ExteraConfig.getChatCardsOutline();\n        final boolean bg = hasBg();\n        if ((!merge && !outline && !bg) || AndroidUtilities.isTablet()) {\n            releaseClips(list);\n            return;\n        }\n        cells.clear();\n        for (int i = 0; i < list.getChildCount(); i++) {\n            final View v = list.getChildAt(i);\n            if (v instanceof DialogCell && v.getVisibility() == View.VISIBLE) {\n                cells.add((DialogCell) v);\n            }\n        }\n        if (cells.isEmpty()) {\n            return;\n        }\n        Collections.sort(cells, BY_Y);\n        if (merge) {\n            paintUnder(canvas, list);\n        }\n        final float left = dp(8);\n        final float right = list.getWidth() - dp(8);\n        int i = 0;\n        while (i < cells.size()) {\n            final DialogCell first = cells.get(i);\n            final boolean pinned = first.getIsPinned();\n            int j = i;\n            while (j + 1 < cells.size()) {\n                final DialogCell cur = cells.get(j);\n                final DialogCell next = cells.get(j + 1);\n                if (next.getIsPinned() != pinned || next.getY() - (cur.getY() + cur.getHeight()) > dp(2)) {\n                    break;\n                }\n                j++;\n            }\n            final DialogCell last = cells.get(j);\n            final int from = i;\n            i = j + 1;\n            if (!merge && !(pinned && (bg || outline))) {\n                for (int k = from; k <= j; k++) {\n                    setClip(cells.get(k), 0);\n                }\n                continue;\n            }\n            final boolean openTop = continues(list, first, pinned, -1);\n            final boolean openBottom = continues(list, last, pinned, 1);\n            final float top = openTop ? first.getY() - dp(80) : first.getY() + dp(4);\n            final float bottom = openBottom ? last.getY() + last.getHeight() + dp(80) : last.getY() + last.getHeight() - dp(4);\n            final int radiusCode = radiusPx() << 3;\n            for (int k = from; k <= j; k++) {\n                setClip(cells.get(k), 1 | radiusCode | (k == from && !openTop ? 2 : 0) | (k == j && !openBottom ? 4 : 0));\n            }\n            drawCard(canvas, list, left, top, right, bottom, pinned, merge, outline);\n        }\n        cells.clear();\n    }\n\n    private static int dimAlpha() {\n        final int dim = Math.max(0, Math.min(100, ExteraConfig.getChatCardsDim()));\n        return Math.min(235, Math.round(dim * 2.3f));\n    }\n\n    private static int scrimColor() {\n        final int alpha = dimAlpha();\n        return Theme.isCurrentThemeDark() ? (alpha << 24) : ((alpha << 24) | 0x00FFFFFF);\n    }\n\n    /** Фон под карточками: серый / белый / цвет / картинка. */\n    private static void paintUnder(Canvas canvas, RecyclerView list) {\n        final int mode = ExteraConfig.getChatCardsUnder();\n        if (mode == 1) {\n            canvas.drawColor(Theme.getColor(Theme.key_windowBackgroundWhite));\n        } else if (mode == 2) {\n            canvas.drawColor(ExteraConfig.getChatCardsUnderColor() | 0xFF000000);\n        } else if (mode == 3 && hasUnderBg()) {\n            final Bitmap bmp = background(1);\n            if (bmp != null) {\n                final float w = list.getWidth();\n                final float h = list.getHeight();\n                final float k = Math.max(w / bmp.getWidth(), h / bmp.getHeight());\n                final int sw = Math.max(1, Math.round(w / k));\n                final int sh = Math.max(1, Math.round(h / k));\n                src.set((bmp.getWidth() - sw) / 2, (bmp.getHeight() - sh) / 2, (bmp.getWidth() + sw) / 2, (bmp.getHeight() + sh) / 2);\n                rect.set(0, 0, w, h);\n                canvas.drawBitmap(bmp, src, rect, bitmapPaint);\n                fillPaint.setShader(null);\n                fillPaint.setStyle(Paint.Style.FILL);\n                fillPaint.setColor(scrimColor());\n                canvas.drawRect(rect, fillPaint);\n                return;\n            }\n            canvas.drawColor(Theme.getColor(Theme.key_windowBackgroundGray));\n        } else {\n            canvas.drawColor(Theme.getColor(Theme.key_windowBackgroundGray));\n        }\n    }\n\n    /** Есть ли у карточки продолжение за границей видимых строк. */\n    private static boolean continues(RecyclerView list, DialogCell cell, boolean pinned, int direction) {\n        try {\n            final int pos = list.getChildAdapterPosition(cell);\n            if (pos < 0 || !(list.getAdapter() instanceof org.telegram.ui.Adapters.DialogsAdapter)) {\n                return false;\n            }\n            final int other = pos + direction;\n            if (other < 0 || other >= list.getAdapter().getItemCount()) {\n                return false;\n            }\n            final Object item = ((org.telegram.ui.Adapters.DialogsAdapter) list.getAdapter()).getItem(other);\n            return item instanceof TLRPC.Dialog && ((TLRPC.Dialog) item).pinned == pinned;\n        } catch (Throwable e) {\n            return false;\n        }\n    }\n\n    private static void drawCard(Canvas canvas, RecyclerView list, float l, float t, float r, float b, boolean pinned, boolean merge, boolean outline) {\n        rect.set(l, t, r, b);\n        final float radius = dp(Math.max(10f, Math.min(28f, ExteraConfig.getSectionRadius())));\n        final boolean useBg = pinned && hasBg();\n        if (merge || useBg) {\n            fillPaint.setStyle(Paint.Style.FILL);\n            fillPaint.setShader(null);\n            final int cardAlpha = Math.round(Math.max(0, Math.min(100, ExteraConfig.getChatCardsAlpha())) * 2.55f);\n            fillPaint.setColor(androidx.core.graphics.ColorUtils.setAlphaComponent(Theme.getColor(Theme.key_windowBackgroundWhite), cardAlpha));\n            canvas.drawRoundRect(rect, radius, radius, fillPaint);\n        }\n        if (useBg) {\n            final Bitmap bmp = background(0);\n            if (bmp != null) {\n                final int save = canvas.save();\n                clipPath.rewind();\n                clipPath.addRoundRect(rect, radius, radius, Path.Direction.CW);\n                canvas.clipPath(clipPath);\n                final int layer = canvas.saveLayer(rect, null);\n                final float w = rect.width();\n                final float h = rect.height();\n                final float zoom = 1f + Math.max(0, Math.min(100, ExteraConfig.getChatCardsZoom())) / 50f;\n                final float px = Math.max(0, Math.min(100, ExteraConfig.getChatCardsPosX())) / 100f;\n                final float py = Math.max(0, Math.min(100, ExteraConfig.getChatCardsPosY())) / 100f;\n                final float k = Math.max(w / bmp.getWidth(), h / bmp.getHeight()) * zoom;\n                final int sw = Math.max(1, Math.min(bmp.getWidth(), Math.round(w / k)));\n                final int sh = Math.max(1, Math.min(bmp.getHeight(), Math.round(h / k)));\n                final int sx = Math.round((bmp.getWidth() - sw) * px);\n                final int sy = Math.round((bmp.getHeight() - sh) * py);\n                src.set(sx, sy, sx + sw, sy + sh);\n                canvas.drawBitmap(bmp, src, rect, bitmapPaint);\n                final float fade = Math.min(dp(44), h / 3f);\n                maskPaint.setShader(new LinearGradient(0, rect.top, 0, rect.bottom,\n                        new int[]{0x00000000, 0xFF000000, 0xFF000000, 0x00000000},\n                        new float[]{0f, fade / h, 1f - fade / h, 1f}, Shader.TileMode.CLAMP));\n                canvas.drawRect(rect, maskPaint);\n                maskPaint.setShader(null);\n                canvas.restoreToCount(layer);\n                fillPaint.setColor(scrimColor());\n                canvas.drawRect(rect, fillPaint);\n                canvas.restoreToCount(save);\n            }\n        }\n        if (outline) {\n            final boolean dark = Theme.isCurrentThemeDark();\n            final float sw = Math.max(1f, dp(1f));\n            strokePaint.setStrokeWidth(sw);\n            strokePaint.setShader(null);\n            strokePaint.setColor(dark ? 0x38FFFFFF : 0x26000000);\n            rect.inset(sw / 2f, sw / 2f);\n            canvas.drawRoundRect(rect, radius, radius, strokePaint);\n        }\n    }\n}\n'


def find(name):
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in {".git", "build", ".gradle"}]
        if name in files:
            return os.path.join(d, name)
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


problems = []


def apply(t, label, steps):
    for marker, anchor, new, mode in steps:
        if marker in t:
            continue
        n = t.count(anchor)
        if n != 1:
            problems.append("%s: якорь найден %d раз (нужно 1): %s" % (label, n, anchor.strip()[:70]))
            continue
        if mode == "before":
            t = t.replace(anchor, new + anchor, 1)
        elif mode == "after":
            t = t.replace(anchor, anchor + new, 1)
        else:
            t = t.replace(anchor, new, 1)
    return t


p_cfg = find("ExteraConfig.kt")
p_kt = find("AppearancePreferencesActivity.kt")
p_cc = find("ChatCards.java")
if not (p_cfg and p_kt and p_cc):
    sys.exit("ERROR: не найдены файлы (сначала chatcards_patch.py и chatcards2_patch.py)")

cfg, cfg_crlf = load(p_cfg)
if "chatCardsAlpha" not in cfg:
    sys.exit("ERROR: сначала примените chatcards2_patch.py")
cfg = apply(cfg, "ExteraConfig.kt", [
    ("chatCardsZoom", "var chatCardsAlpha by IntegerPref(100)",
     "\nvar chatCardsZoom by IntegerPref(0)\nvar chatCardsPosX by IntegerPref(50)\nvar chatCardsPosY by IntegerPref(50)", "after"),
])

kt, kt_crlf = load(p_kt)
FUNS = """    private fun formatCardsZoom(value: Int): CharSequence = "${100 + value * 2}%"

    private fun formatCardsPos(value: Int): CharSequence = if (value == 50) "по центру" else "$value%"

    private fun createCardsZoomItem(): UItem {
        val item = UItem.asIntSlideView(1, 0, chatCardsZoom.coerceIn(0, 100), 100, this::formatCardsZoom) { value ->
            chatCardsZoom = value
        }
        item.id = AppearanceItem.CHAT_CARDS_ZOOM.id
        item.text = "Размер фото"
        return item
    }

    private fun createCardsPosXItem(): UItem {
        val item = UItem.asIntSlideView(1, 0, chatCardsPosX.coerceIn(0, 100), 100, this::formatCardsPos) { value ->
            chatCardsPosX = value
        }
        item.id = AppearanceItem.CHAT_CARDS_POSX.id
        item.text = "Сдвиг влево / вправо"
        return item
    }

    private fun createCardsPosYItem(): UItem {
        val item = UItem.asIntSlideView(1, 0, chatCardsPosY.coerceIn(0, 100), 100, this::formatCardsPos) { value ->
            chatCardsPosY = value
        }
        item.id = AppearanceItem.CHAT_CARDS_POSY.id
        item.text = "Сдвиг вверх / вниз"
        return item
    }

"""
kt = apply(kt, "AppearancePreferencesActivity.kt", [
    ("CHAT_CARDS_ZOOM,", "        CHAT_CARDS_ALPHA;\n",
     "        CHAT_CARDS_ALPHA,\n        CHAT_CARDS_ZOOM,\n        CHAT_CARDS_POSX,\n        CHAT_CARDS_POSY;\n", "replace"),
    ("Фото закреплённых: затемнение", "        items.add(createCardsDimItem())\n",
     "        items.add(UItem.asHeader(\"Фото закреплённых: затемнение\"))\n", "before"),
    ("Фото закреплённых: размытие", "        items.add(createCardsBlurItem())\n",
     "        items.add(UItem.asHeader(\"Фото закреплённых: размытие\"))\n", "before"),
    ("createCardsZoomItem())", "        items.add(createCardsBlurItem())\n",
     "        items.add(UItem.asHeader(\"Фото закреплённых: размер\"))\n"
     "        items.add(createCardsZoomItem())\n"
     "        items.add(UItem.asHeader(\"Фото закреплённых: сдвиг влево / вправо\"))\n"
     "        items.add(createCardsPosXItem())\n"
     "        items.add(UItem.asHeader(\"Фото закреплённых: сдвиг вверх / вниз\"))\n"
     "        items.add(createCardsPosYItem())\n", "after"),
    ("Карточки: непрозрачность", "        items.add(createCardsAlphaItem())\n",
     "        items.add(UItem.asHeader(\"Карточки: непрозрачность\"))\n", "before"),
    ("private fun createCardsZoomItem", "    private fun pickUnderColor() {\n", FUNS, "before"),
])

if problems:
    sys.exit("ERROR, ничего не изменено:\n" + "\n".join(problems))

save(p_cfg, cfg, cfg_crlf)
save(p_kt, kt, kt_crlf)
with open(p_cc, "w", encoding="utf-8", newline="") as f:
    f.write(CARDS_JAVA)
print("patched: ExteraConfig.kt, AppearancePreferencesActivity.kt; written: ChatCards.java")
