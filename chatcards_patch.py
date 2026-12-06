#!/usr/bin/env python3
"""Карточки чатов (закреплённые + обычные), фон закреплённых из галереи, обводка,
ползунки затемнения/размытия + проверка обновлений из GitHub Releases.
Меняет: ExteraConfig.kt, DialogsActivity.java, AppearancePreferencesActivity.kt, LaunchActivity.java;
создаёт ChatCards.java и RynuluUpdater.java. Всё или ничего. Из корня репозитория."""
import os
import sys

ROOT = os.getcwd()
CARDS_JAVA = 'package org.telegram.ui.Components;\n\nimport static org.telegram.messenger.AndroidUtilities.dp;\n\nimport android.content.Context;\nimport android.graphics.Bitmap;\nimport android.graphics.BitmapFactory;\nimport android.graphics.Canvas;\nimport android.graphics.LinearGradient;\nimport android.graphics.Paint;\nimport android.graphics.Path;\nimport android.graphics.PorterDuff;\nimport android.graphics.PorterDuffXfermode;\nimport android.graphics.Rect;\nimport android.graphics.RectF;\nimport android.graphics.Shader;\nimport android.net.Uri;\nimport android.view.View;\n\nimport androidx.recyclerview.widget.RecyclerView;\n\nimport com.exteragram.messenger.ExteraConfig;\n\nimport org.telegram.messenger.AndroidUtilities;\nimport org.telegram.messenger.ApplicationLoader;\nimport org.telegram.messenger.FileLog;\nimport org.telegram.tgnet.TLRPC;\nimport org.telegram.ui.ActionBar.Theme;\nimport org.telegram.ui.Cells.DialogCell;\n\nimport java.io.File;\nimport java.io.FileOutputStream;\nimport java.io.InputStream;\nimport java.util.ArrayList;\nimport java.util.Collections;\nimport java.util.Comparator;\n\n/**\n * Две большие карточки в списке чатов (закреплённые и обычные), фон из галереи и обводка.\n */\npublic class ChatCards {\n\n    private static final String FILE_NAME = "chat_cards_bg.jpg";\n    private static final int MAX_SIDE = 1080;\n\n    private static Bitmap bgBitmap;\n    private static int bgBlur = -1;\n    private static long bgStamp;\n    private static int hasBgState = -1;\n\n    private static final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);\n    private static final Paint bitmapPaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);\n    private static final Paint maskPaint = new Paint(Paint.ANTI_ALIAS_FLAG);\n    private static final Paint strokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);\n    private static final Path clipPath = new Path();\n    private static final RectF rect = new RectF();\n    private static final Rect src = new Rect();\n    private static final ArrayList<DialogCell> cells = new ArrayList<>();\n    private static final Comparator<DialogCell> BY_Y = (a, b) -> Float.compare(a.getY(), b.getY());\n\n    static {\n        maskPaint.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.DST_IN));\n        strokePaint.setStyle(Paint.Style.STROKE);\n    }\n\n    // ------------------------------------------------------------- файл фона\n\n    public static File file() {\n        return new File(ApplicationLoader.applicationContext.getFilesDir(), FILE_NAME);\n    }\n\n    public static boolean hasBg() {\n        if (hasBgState < 0) {\n            hasBgState = file().exists() ? 1 : 0;\n        }\n        return hasBgState == 1;\n    }\n\n    public static void reset() {\n        bgBitmap = null;\n        bgBlur = -1;\n        hasBgState = -1;\n    }\n\n    public static void removeBg() {\n        try {\n            file().delete();\n        } catch (Throwable e) {\n            FileLog.e(e);\n        }\n        reset();\n    }\n\n    public static boolean importImage(Context context, Uri uri) {\n        if (context == null || uri == null) {\n            return false;\n        }\n        try {\n            final BitmapFactory.Options bounds = new BitmapFactory.Options();\n            bounds.inJustDecodeBounds = true;\n            try (InputStream in = context.getContentResolver().openInputStream(uri)) {\n                BitmapFactory.decodeStream(in, null, bounds);\n            }\n            int sample = 1;\n            while (Math.max(bounds.outWidth, bounds.outHeight) / sample > MAX_SIDE * 2) {\n                sample *= 2;\n            }\n            final BitmapFactory.Options opts = new BitmapFactory.Options();\n            opts.inSampleSize = sample;\n            Bitmap bmp;\n            try (InputStream in = context.getContentResolver().openInputStream(uri)) {\n                bmp = BitmapFactory.decodeStream(in, null, opts);\n            }\n            if (bmp == null) {\n                return false;\n            }\n            final int max = Math.max(bmp.getWidth(), bmp.getHeight());\n            if (max > MAX_SIDE) {\n                final float k = (float) MAX_SIDE / max;\n                bmp = Bitmap.createScaledBitmap(bmp, Math.max(1, Math.round(bmp.getWidth() * k)), Math.max(1, Math.round(bmp.getHeight() * k)), true);\n            }\n            try (FileOutputStream out = new FileOutputStream(file())) {\n                bmp.compress(Bitmap.CompressFormat.JPEG, 90, out);\n            }\n            reset();\n            return true;\n        } catch (Throwable e) {\n            FileLog.e(e);\n            return false;\n        }\n    }\n\n    private static Bitmap background() {\n        final int blur = Math.max(0, Math.min(100, ExteraConfig.getChatCardsBlur()));\n        final File f = file();\n        final long stamp = f.lastModified();\n        if (bgBitmap != null && bgBlur == blur && bgStamp == stamp) {\n            return bgBitmap;\n        }\n        try {\n            Bitmap b = BitmapFactory.decodeFile(f.getAbsolutePath());\n            if (b == null) {\n                return null;\n            }\n            if (blur > 0) {\n                b = blurred(b, blur);\n            }\n            bgBitmap = b;\n            bgBlur = blur;\n            bgStamp = stamp;\n            return b;\n        } catch (Throwable e) {\n            FileLog.e(e);\n            return null;\n        }\n    }\n\n    private static Bitmap blurred(Bitmap source, int amount) {\n        final float scale = 1f + amount / 6f;\n        final int w = Math.max(24, Math.round(source.getWidth() / scale));\n        final int h = Math.max(24, Math.round(source.getHeight() / scale));\n        final Bitmap small = Bitmap.createScaledBitmap(source, w, h, true).copy(Bitmap.Config.ARGB_8888, true);\n        final int[] px = new int[w * h];\n        small.getPixels(px, 0, w, 0, 0, w, h);\n        final int r = 2;\n        boxBlur(px, w, h, r, true);\n        boxBlur(px, w, h, r, false);\n        boxBlur(px, w, h, r, true);\n        boxBlur(px, w, h, r, false);\n        small.setPixels(px, 0, w, 0, 0, w, h);\n        return small;\n    }\n\n    private static void boxBlur(int[] px, int w, int h, int r, boolean horizontal) {\n        final int lines = horizontal ? h : w;\n        final int len = horizontal ? w : h;\n        final int[] tmp = new int[len];\n        for (int line = 0; line < lines; line++) {\n            for (int i = 0; i < len; i++) {\n                int a = 0, rr = 0, g = 0, b = 0, cnt = 0;\n                for (int k = -r; k <= r; k++) {\n                    int idx = i + k;\n                    if (idx < 0) {\n                        idx = 0;\n                    } else if (idx >= len) {\n                        idx = len - 1;\n                    }\n                    final int p = horizontal ? px[line * w + idx] : px[idx * w + line];\n                    a += (p >>> 24);\n                    rr += (p >> 16) & 0xFF;\n                    g += (p >> 8) & 0xFF;\n                    b += p & 0xFF;\n                    cnt++;\n                }\n                tmp[i] = ((a / cnt) << 24) | ((rr / cnt) << 16) | ((g / cnt) << 8) | (b / cnt);\n            }\n            for (int i = 0; i < len; i++) {\n                if (horizontal) {\n                    px[line * w + i] = tmp[i];\n                } else {\n                    px[i * w + line] = tmp[i];\n                }\n            }\n        }\n    }\n\n    // --------------------------------------------------------------- рисование\n\n    public static void draw(Canvas canvas, RecyclerView list) {\n        try {\n            drawInternal(canvas, list);\n        } catch (Throwable e) {\n            FileLog.e(e);\n        }\n    }\n\n    private static void drawInternal(Canvas canvas, RecyclerView list) {\n        final boolean merge = ExteraConfig.getChatCardsMerge();\n        final boolean outline = ExteraConfig.getChatCardsOutline();\n        final boolean bg = hasBg();\n        if ((!merge && !outline && !bg) || AndroidUtilities.isTablet()) {\n            return;\n        }\n        cells.clear();\n        for (int i = 0; i < list.getChildCount(); i++) {\n            final View v = list.getChildAt(i);\n            if (v instanceof DialogCell && v.getVisibility() == View.VISIBLE) {\n                cells.add((DialogCell) v);\n            }\n        }\n        if (cells.isEmpty()) {\n            return;\n        }\n        Collections.sort(cells, BY_Y);\n        if (merge) {\n            canvas.drawColor(Theme.getColor(Theme.key_windowBackgroundGray));\n        }\n        final float left = dp(8);\n        final float right = list.getWidth() - dp(8);\n        int i = 0;\n        while (i < cells.size()) {\n            final DialogCell first = cells.get(i);\n            final boolean pinned = first.getIsPinned();\n            int j = i;\n            while (j + 1 < cells.size()) {\n                final DialogCell cur = cells.get(j);\n                final DialogCell next = cells.get(j + 1);\n                if (next.getIsPinned() != pinned || next.getY() - (cur.getY() + cur.getHeight()) > dp(2)) {\n                    break;\n                }\n                j++;\n            }\n            final DialogCell last = cells.get(j);\n            i = j + 1;\n            if (!merge && !(pinned && (bg || outline))) {\n                continue;\n            }\n            float top = first.getY() + dp(4);\n            float bottom = last.getY() + last.getHeight() - dp(4);\n            if (continues(list, first, pinned, -1)) {\n                top = first.getY() - dp(80);\n            }\n            if (continues(list, last, pinned, 1)) {\n                bottom = last.getY() + last.getHeight() + dp(80);\n            }\n            drawCard(canvas, list, left, top, right, bottom, pinned, merge, outline);\n        }\n        cells.clear();\n    }\n\n    /** Есть ли у карточки продолжение за границей видимых строк. */\n    private static boolean continues(RecyclerView list, DialogCell cell, boolean pinned, int direction) {\n        try {\n            final int pos = list.getChildAdapterPosition(cell);\n            if (pos < 0 || !(list.getAdapter() instanceof org.telegram.ui.Adapters.DialogsAdapter)) {\n                return false;\n            }\n            final int other = pos + direction;\n            if (other < 0 || other >= list.getAdapter().getItemCount()) {\n                return false;\n            }\n            final Object item = ((org.telegram.ui.Adapters.DialogsAdapter) list.getAdapter()).getItem(other);\n            return item instanceof TLRPC.Dialog && ((TLRPC.Dialog) item).pinned == pinned;\n        } catch (Throwable e) {\n            return false;\n        }\n    }\n\n    private static void drawCard(Canvas canvas, RecyclerView list, float l, float t, float r, float b, boolean pinned, boolean merge, boolean outline) {\n        rect.set(l, t, r, b);\n        final float radius = dp(Math.max(10f, Math.min(28f, ExteraConfig.getSectionRadius())));\n        final boolean useBg = pinned && hasBg();\n        if (merge || useBg) {\n            fillPaint.setStyle(Paint.Style.FILL);\n            fillPaint.setShader(null);\n            fillPaint.setColor(Theme.getColor(Theme.key_windowBackgroundWhite));\n            canvas.drawRoundRect(rect, radius, radius, fillPaint);\n        }\n        if (useBg) {\n            final Bitmap bmp = background();\n            if (bmp != null) {\n                final int save = canvas.save();\n                clipPath.rewind();\n                clipPath.addRoundRect(rect, radius, radius, Path.Direction.CW);\n                canvas.clipPath(clipPath);\n                final int layer = canvas.saveLayer(rect, null);\n                final float w = rect.width();\n                final float h = rect.height();\n                final float k = Math.max(w / bmp.getWidth(), h / bmp.getHeight());\n                final int sw = Math.max(1, Math.round(w / k));\n                final int sh = Math.max(1, Math.round(h / k));\n                src.set((bmp.getWidth() - sw) / 2, (bmp.getHeight() - sh) / 2, (bmp.getWidth() + sw) / 2, (bmp.getHeight() + sh) / 2);\n                canvas.drawBitmap(bmp, src, rect, bitmapPaint);\n                final float fade = Math.min(dp(44), h / 3f);\n                maskPaint.setShader(new LinearGradient(0, rect.top, 0, rect.bottom,\n                        new int[]{0x00000000, 0xFF000000, 0xFF000000, 0x00000000},\n                        new float[]{0f, fade / h, 1f - fade / h, 1f}, Shader.TileMode.CLAMP));\n                canvas.drawRect(rect, maskPaint);\n                maskPaint.setShader(null);\n                canvas.restoreToCount(layer);\n                final int dim = Math.max(0, Math.min(100, ExteraConfig.getChatCardsDim()));\n                final int alpha = Math.round(dim * 2.2f);\n                fillPaint.setColor(Theme.isCurrentThemeDark() ? (Math.min(alpha, 220) << 24) : ((Math.min(alpha, 220) << 24) | 0x00FFFFFF));\n                canvas.drawRect(rect, fillPaint);\n                canvas.restoreToCount(save);\n            }\n        }\n        if (outline) {\n            strokePaint.setStrokeWidth(Math.max(1f, dp(1)));\n            strokePaint.setColor(Theme.isCurrentThemeDark() ? 0x66FFFFFF : 0x33000000);\n            final float inset = strokePaint.getStrokeWidth() / 2f;\n            rect.inset(inset, inset);\n            canvas.drawRoundRect(rect, radius, radius, strokePaint);\n        }\n    }\n}\n'
UPDATER_JAVA = 'package com.exteragram.messenger.updater;\n\nimport android.app.Activity;\nimport android.content.Intent;\nimport android.net.Uri;\nimport android.os.Build;\nimport android.provider.Settings;\nimport android.widget.Toast;\n\nimport androidx.core.content.FileProvider;\n\nimport com.exteragram.messenger.ExteraConfig;\n\nimport org.json.JSONArray;\nimport org.json.JSONObject;\nimport org.telegram.messenger.AndroidUtilities;\nimport org.telegram.messenger.BuildVars;\nimport org.telegram.messenger.FileLog;\nimport org.telegram.ui.ActionBar.AlertDialog;\n\nimport java.io.ByteArrayOutputStream;\nimport java.io.File;\nimport java.io.FileOutputStream;\nimport java.io.InputStream;\nimport java.net.HttpURLConnection;\nimport java.net.URL;\n\n/**\n * Проверка и установка обновлений из GitHub Releases (rynulu/rynuluGram).\n */\npublic class RynuluUpdater {\n\n    private static final String API = "https://api.github.com/repos/rynulu/rynuluGram/releases/latest";\n    private static final long DAY_MS = 24L * 60L * 60L * 1000L;\n    private static boolean running;\n\n    private static long intervalDays() {\n        final int idx = ExteraConfig.getRgUpdateDays();\n        return idx == 1 ? 4 : idx == 2 ? 7 : 2;\n    }\n\n    public static void check(final Activity activity, final boolean force) {\n        if (activity == null || running) {\n            return;\n        }\n        if (!force) {\n            if (!ExteraConfig.getRgUpdateAuto()) {\n                return;\n            }\n            if (System.currentTimeMillis() - ExteraConfig.getRgUpdateLast() < intervalDays() * DAY_MS) {\n                return;\n            }\n        }\n        running = true;\n        if (force) {\n            Toast.makeText(activity, "Проверяю обновления…", Toast.LENGTH_SHORT).show();\n        }\n        new Thread(() -> {\n            long remote = 0;\n            String tag = null;\n            String apk = null;\n            String body = null;\n            boolean ok = false;\n            try {\n                final HttpURLConnection c = (HttpURLConnection) new URL(API).openConnection();\n                c.setConnectTimeout(10000);\n                c.setReadTimeout(15000);\n                c.setRequestProperty("Accept", "application/vnd.github+json");\n                c.setRequestProperty("User-Agent", "rynuluGram");\n                if (c.getResponseCode() == 200) {\n                    final String json = readAll(c.getInputStream());\n                    final JSONObject o = new JSONObject(json);\n                    tag = o.optString("tag_name", "");\n                    body = o.optString("body", "");\n                    final JSONArray assets = o.optJSONArray("assets");\n                    if (assets != null) {\n                        for (int i = 0; i < assets.length(); i++) {\n                            final JSONObject a = assets.getJSONObject(i);\n                            if (a.optString("name", "").endsWith(".apk")) {\n                                apk = a.optString("browser_download_url", null);\n                                break;\n                            }\n                        }\n                    }\n                    final String digits = tag.replaceAll("[^0-9]", "");\n                    remote = digits.isEmpty() ? 0 : Long.parseLong(digits);\n                    ok = true;\n                }\n                c.disconnect();\n            } catch (Throwable e) {\n                FileLog.e(e);\n            }\n            final boolean fOk = ok;\n            final long fRemote = remote;\n            final String fApk = apk;\n            final String fBody = body;\n            AndroidUtilities.runOnUIThread(() -> {\n                running = false;\n                if (!fOk) {\n                    if (force) {\n                        Toast.makeText(activity, "Не удалось проверить обновления", Toast.LENGTH_LONG).show();\n                    }\n                    return;\n                }\n                ExteraConfig.setRgUpdateLast(System.currentTimeMillis());\n                if (fRemote > BuildVars.BUILD_VERSION && fApk != null) {\n                    showDialog(activity, fRemote, fBody, fApk);\n                } else if (force) {\n                    Toast.makeText(activity, "Установлена последняя версия", Toast.LENGTH_SHORT).show();\n                }\n            });\n        }).start();\n    }\n\n    private static void showDialog(final Activity activity, long version, String body, final String apkUrl) {\n        try {\n            String text = "Доступна новая версия: " + version;\n            if (body != null && !body.trim().isEmpty()) {\n                final String b = body.trim();\n                text += "\\n\\n" + (b.length() > 600 ? b.substring(0, 600) + "…" : b);\n            }\n            final AlertDialog.Builder builder = new AlertDialog.Builder(activity);\n            builder.setTitle("Обновление rynuluGram");\n            builder.setMessage(text);\n            builder.setPositiveButton("Скачать и обновить", (d, w) -> download(activity, apkUrl));\n            builder.setNegativeButton("Позже", null);\n            builder.show();\n        } catch (Throwable e) {\n            FileLog.e(e);\n        }\n    }\n\n    private static void download(final Activity activity, final String url) {\n        Toast.makeText(activity, "Скачиваю обновление…", Toast.LENGTH_LONG).show();\n        new Thread(() -> {\n            File out = null;\n            try {\n                out = new File(activity.getCacheDir(), "rynulu_update.apk");\n                final HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();\n                c.setInstanceFollowRedirects(true);\n                c.setConnectTimeout(15000);\n                c.setReadTimeout(30000);\n                c.setRequestProperty("User-Agent", "rynuluGram");\n                if (c.getResponseCode() / 100 != 2) {\n                    throw new RuntimeException("HTTP " + c.getResponseCode());\n                }\n                try (InputStream in = c.getInputStream(); FileOutputStream fo = new FileOutputStream(out)) {\n                    final byte[] buf = new byte[64 * 1024];\n                    int n;\n                    while ((n = in.read(buf)) > 0) {\n                        fo.write(buf, 0, n);\n                    }\n                }\n                c.disconnect();\n                final File done = out;\n                AndroidUtilities.runOnUIThread(() -> install(activity, done));\n            } catch (Throwable e) {\n                FileLog.e(e);\n                AndroidUtilities.runOnUIThread(() -> Toast.makeText(activity, "Не удалось скачать обновление", Toast.LENGTH_LONG).show());\n            }\n        }).start();\n    }\n\n    private static void install(Activity activity, File apk) {\n        try {\n            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.getPackageManager().canRequestPackageInstalls()) {\n                Toast.makeText(activity, "Разрешите установку из этого приложения и нажмите «Проверить сейчас» ещё раз", Toast.LENGTH_LONG).show();\n                final Intent s = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + activity.getPackageName()));\n                activity.startActivity(s);\n                return;\n            }\n            final Uri uri = FileProvider.getUriForFile(activity, activity.getPackageName() + ".provider", apk);\n            final Intent i = new Intent(Intent.ACTION_VIEW);\n            i.setDataAndType(uri, "application/vnd.android.package-archive");\n            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);\n            activity.startActivity(i);\n        } catch (Throwable e) {\n            FileLog.e(e);\n            Toast.makeText(activity, "Не удалось запустить установку", Toast.LENGTH_LONG).show();\n        }\n    }\n\n    private static String readAll(InputStream in) throws Exception {\n        final ByteArrayOutputStream bo = new ByteArrayOutputStream();\n        final byte[] buf = new byte[8192];\n        int n;\n        while ((n = in.read(buf)) > 0) {\n            bo.write(buf, 0, n);\n        }\n        in.close();\n        return bo.toString("UTF-8");\n    }\n}\n'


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
plan = []


def edit(path_name, label, steps):
    p = find(path_name)
    if not p:
        problems.append("не найден файл " + path_name)
        return
    t, crlf = load(p)
    changed = False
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
        changed = True
    if changed:
        plan.append((p, t, crlf, label))
    else:
        print("уже применено:", label)


# ---- ExteraConfig.kt
edit("ExteraConfig.kt", "ExteraConfig.kt", [
    ("chatCardsMerge", "var textBlurStyle by EnumPref(TextBlurStyle.DOTS)",
     "\nvar chatCardsMerge by BooleanPref(false)\nvar chatCardsOutline by BooleanPref(false)\nvar chatCardsDim by IntegerPref(40)\nvar chatCardsBlur by IntegerPref(30)\nvar rgUpdateAuto by BooleanPref(true)\nvar rgUpdateDays by IntegerPref(0)\nvar rgUpdateLast by LongPref(0L)",
     "after"),
])

# ---- DialogsActivity.java
edit("DialogsActivity.java", "DialogsActivity.java", [
    ("ChatCards.draw(", "            if (animationSupportListView == null) {\n                super.dispatchDraw(canvas);\n            }",
     "            org.telegram.ui.Components.ChatCards.draw(canvas, this);\n", "before"),
])

# ---- LaunchActivity.java
edit("LaunchActivity.java", "LaunchActivity.java", [
    ("RynuluUpdater.check(", "    public void checkAppUpdate(boolean force, Browser.Progress progress) {\n",
     "        com.exteragram.messenger.updater.RynuluUpdater.check(this, force);\n        if (true) {\n            return;\n        }\n", "after"),
])

# ---- AppearancePreferencesActivity.kt
KT_ITEMS = """        items.add(UItem.asHeader("Карточки чатов"))
        items.add(uCheck(AppearanceItem.CHAT_CARDS_MERGE, "Объединять чаты в карточки", chatCardsMerge, subtext = "Закреплённые и обычные чаты — два больших блока"))
        items.add(uButton(AppearanceItem.CHAT_CARDS_BG, "Фон закреплённых", value = if (org.telegram.ui.Components.ChatCards.hasBg()) "Выбран" else "Без фона"))
        items.add(uCheck(AppearanceItem.CHAT_CARDS_OUTLINE, "Обводка карточек", chatCardsOutline, subtext = "Тонкая светлая линия по контуру"))
        items.add(createCardsDimItem())
        items.add(createCardsBlurItem())
        items.add(UItem.asShadow())

        items.add(UItem.asHeader("Обновления rynuluGram"))
        items.add(uCheck(AppearanceItem.RG_UPDATE_AUTO, "Автопроверка обновлений", rgUpdateAuto, subtext = "Из GitHub Releases"))
        items.add(uButton(AppearanceItem.RG_UPDATE_DAYS, "Как часто проверять", value = rgIntervalNames[rgUpdateDays.coerceIn(0, 2)]))
        items.add(uButton(AppearanceItem.RG_UPDATE_NOW, "Проверить сейчас"))
        items.add(UItem.asShadow())

"""
KT_CLICKS = """            AppearanceItem.CHAT_CARDS_MERGE -> {
                toggleBooleanSettingAndRefresh(item) { chatCardsMerge = it }
                parentLayout.rebuildFragments(0)
            }
            AppearanceItem.CHAT_CARDS_OUTLINE -> {
                toggleBooleanSettingAndRefresh(item) { chatCardsOutline = it }
                parentLayout.rebuildFragments(0)
            }
            AppearanceItem.CHAT_CARDS_BG ->
                showListDialog(item, arrayOf<CharSequence>("Выбрать из галереи", "Убрать фон"), "Фон закреплённых", if (org.telegram.ui.Components.ChatCards.hasBg()) 0 else 1) { i ->
                    if (i == 0) {
                        pickChatCardsBg()
                    } else {
                        org.telegram.ui.Components.ChatCards.removeBg()
                        listView.adapter?.update(true)
                    }
                }
            AppearanceItem.RG_UPDATE_AUTO -> toggleBooleanSettingAndRefresh(item) { rgUpdateAuto = it }
            AppearanceItem.RG_UPDATE_DAYS ->
                showListDialog(item, rgIntervalNames, "Как часто проверять", rgUpdateDays.coerceIn(0, 2)) { i ->
                    rgUpdateDays = i
                }
            AppearanceItem.RG_UPDATE_NOW -> com.exteragram.messenger.updater.RynuluUpdater.check(parentActivity, true)
"""
KT_FUNS = """    private fun createCardsDimItem(): UItem {
        val item = UItem.asIntSlideView(1, 0, chatCardsDim.coerceIn(0, 100), 100, this::formatGlassPercent) { value ->
            chatCardsDim = value
            org.telegram.ui.Components.ChatCards.reset()
        }
        item.id = AppearanceItem.CHAT_CARDS_DIM.id
        item.text = "Затемнение карточки"
        return item
    }

    private fun createCardsBlurItem(): UItem {
        val item = UItem.asIntSlideView(1, 0, chatCardsBlur.coerceIn(0, 100), 100, this::formatGlassPercent) { value ->
            chatCardsBlur = value
            org.telegram.ui.Components.ChatCards.reset()
        }
        item.id = AppearanceItem.CHAT_CARDS_BLUR.id
        item.text = "Размытие фона"
        return item
    }

    private fun pickChatCardsBg() {
        val a = parentActivity ?: return
        val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
            type = "image/*"
            addCategory(Intent.CATEGORY_OPENABLE)
        }
        a.startActivityForResult(Intent.createChooser(intent, "Фон закреплённых"), 7731)
    }

    override fun onActivityResultFragment(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode == 7731) {
            if (resultCode == Activity.RESULT_OK && org.telegram.ui.Components.ChatCards.importImage(parentActivity, data?.data)) {
                listView.adapter?.update(true)
            }
            return
        }
        super.onActivityResultFragment(requestCode, resultCode, data)
    }

"""
edit("AppearancePreferencesActivity.kt", "AppearancePreferencesActivity.kt", [
    ("import android.app.Activity", "import android.content.Context\n", "import android.app.Activity\nimport android.content.Intent\n", "after"),
    ("CHAT_CARDS_MERGE,", "        GLASS_SHEEN_WIDTH;\n",
     "        GLASS_SHEEN_WIDTH,\n        CHAT_CARDS_MERGE,\n        CHAT_CARDS_BG,\n        CHAT_CARDS_OUTLINE,\n        CHAT_CARDS_DIM,\n        CHAT_CARDS_BLUR,\n        RG_UPDATE_AUTO,\n        RG_UPDATE_DAYS,\n        RG_UPDATE_NOW;\n", "replace"),
    ("rgIntervalNames: Array", "    private lateinit var titles: Array<CharSequence>\n",
     "    private val rgIntervalNames: Array<CharSequence> = arrayOf(\"Раз в 2 дня\", \"Раз в 4 дня\", \"Раз в 7 дней\")\n", "after"),
    ("createCardsDimItem()", "        items.add(UItem.asHeader(getString(R.string.BlurOptions)))\n", KT_ITEMS, "before"),
    ("AppearanceItem.CHAT_CARDS_MERGE ->", "            else -> {}\n", KT_CLICKS, "before"),
    ("private fun createCardsDimItem", "    private fun createGlassSheenWidthItem(): UItem {\n", KT_FUNS, "before"),
])

if problems:
    sys.exit("ERROR, ничего не изменено:\n" + "\n".join(problems))

# ---- новые Java-файлы (расположение берём от соседних файлов)
rl = find("RecyclerListView.java")
up = find("UpdaterUtils.java")
if not rl or not up:
    sys.exit("ERROR: не найден RecyclerListView.java или UpdaterUtils.java")

for p, t, crlf, label in plan:
    save(p, t, crlf)
    print("patched:", label)

for d, name, src in ((os.path.dirname(rl), "ChatCards.java", CARDS_JAVA), (os.path.dirname(up), "RynuluUpdater.java", UPDATER_JAVA)):
    with open(os.path.join(d, name), "w", encoding="utf-8", newline="") as f:
        f.write(src)
    print("written:", os.path.relpath(os.path.join(d, name), ROOT))
