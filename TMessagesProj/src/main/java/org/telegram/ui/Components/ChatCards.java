package org.telegram.ui.Components;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Outline;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffXfermode;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Shader;
import android.net.Uri;
import android.view.View;
import android.view.ViewOutlineProvider;

import androidx.recyclerview.widget.RecyclerView;

import com.exteragram.messenger.ExteraConfig;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLog;
import org.telegram.tgnet.TLRPC;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.DialogCell;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.WeakHashMap;

/**
 * Две большие карточки в списке чатов (закреплённые и обычные), фон из галереи и обводка.
 */
public class ChatCards {

    private static final String[] FILE_NAMES = {"chat_cards_bg.jpg", "chat_list_bg.jpg"};
    private static final int MAX_SIDE = 1080;

    private static final Bitmap[] bitmaps = new Bitmap[2];
    private static final int[] blurs = {-1, -1};
    private static final long[] stamps = new long[2];
    private static final int[] hasState = {-1, -1};

    private static final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final Paint bitmapPaint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private static final Paint maskPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final Paint strokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final Path clipPath = new Path();
    private static final RectF rect = new RectF();
    private static final Rect src = new Rect();
    private static final ArrayList<DialogCell> cells = new ArrayList<>();
    private static final Comparator<DialogCell> BY_Y = (a, b) -> Float.compare(a.getY(), b.getY());

    private static final WeakHashMap<View, Integer> clipState = new WeakHashMap<>();
    private static final ViewOutlineProvider PROVIDER = new ViewOutlineProvider() {
        @Override
        public void getOutline(View view, Outline o) {
            final Integer c = clipState.get(view);
            final int w = view.getWidth();
            final int h = view.getHeight();
            if (c == null || c == 0) {
                o.setRect(0, 0, w, h);
                return;
            }
            final int r = c >> 3;
            final boolean top = (c & 2) != 0;
            final boolean bottom = (c & 4) != 0;
            final int inset = dp(9);
            if (!top && !bottom) {
                o.setRect(inset, 0, w - inset, h);
                return;
            }
            o.setRoundRect(inset, top ? dp(4) : -r * 2, w - inset, bottom ? h - dp(4) : h + r * 2, r);
        }
    };

    static {
        maskPaint.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.DST_IN));
        strokePaint.setStyle(Paint.Style.STROKE);
    }

    // ------------------------------------------------------------- файл фона

    public static File file(int slot) {
        return new File(ApplicationLoader.applicationContext.getFilesDir(), FILE_NAMES[slot]);
    }

    public static boolean hasBg() {
        return has(0);
    }

    public static boolean hasUnderBg() {
        return has(1);
    }

    private static boolean has(int slot) {
        if (hasState[slot] < 0) {
            hasState[slot] = file(slot).exists() ? 1 : 0;
        }
        return hasState[slot] == 1;
    }

    public static void reset() {
        for (int i = 0; i < 2; i++) {
            bitmaps[i] = null;
            blurs[i] = -1;
            hasState[i] = -1;
        }
    }

    public static void removeBg() {
        try {
            file(0).delete();
        } catch (Throwable e) {
            FileLog.e(e);
        }
        reset();
    }

    public static boolean importImage(Context context, Uri uri) {
        return importImage(context, uri, 0);
    }

    public static boolean importImage(Context context, Uri uri, int slot) {
        if (context == null || uri == null) {
            return false;
        }
        try {
            final BitmapFactory.Options bounds = new BitmapFactory.Options();
            bounds.inJustDecodeBounds = true;
            try (InputStream in = context.getContentResolver().openInputStream(uri)) {
                BitmapFactory.decodeStream(in, null, bounds);
            }
            int sample = 1;
            while (Math.max(bounds.outWidth, bounds.outHeight) / sample > MAX_SIDE * 2) {
                sample *= 2;
            }
            final BitmapFactory.Options opts = new BitmapFactory.Options();
            opts.inSampleSize = sample;
            Bitmap bmp;
            try (InputStream in = context.getContentResolver().openInputStream(uri)) {
                bmp = BitmapFactory.decodeStream(in, null, opts);
            }
            if (bmp == null) {
                return false;
            }
            final int max = Math.max(bmp.getWidth(), bmp.getHeight());
            if (max > MAX_SIDE) {
                final float k = (float) MAX_SIDE / max;
                bmp = Bitmap.createScaledBitmap(bmp, Math.max(1, Math.round(bmp.getWidth() * k)), Math.max(1, Math.round(bmp.getHeight() * k)), true);
            }
            try (FileOutputStream out = new FileOutputStream(file(slot))) {
                bmp.compress(Bitmap.CompressFormat.JPEG, 90, out);
            }
            reset();
            return true;
        } catch (Throwable e) {
            FileLog.e(e);
            return false;
        }
    }

    private static Bitmap background(int slot) {
        final int blur = Math.max(0, Math.min(100, ExteraConfig.getChatCardsBlur()));
        final File f = file(slot);
        final long stamp = f.lastModified();
        if (bitmaps[slot] != null && blurs[slot] == blur && stamps[slot] == stamp) {
            return bitmaps[slot];
        }
        try {
            Bitmap b = BitmapFactory.decodeFile(f.getAbsolutePath());
            if (b == null) {
                return null;
            }
            if (blur > 0) {
                b = blurred(b, blur);
            }
            bitmaps[slot] = b;
            blurs[slot] = blur;
            stamps[slot] = stamp;
            return b;
        } catch (Throwable e) {
            FileLog.e(e);
            return null;
        }
    }

    private static Bitmap blurred(Bitmap source, int amount) {
        final float scale = 1f + amount / 6f;
        final int w = Math.max(24, Math.round(source.getWidth() / scale));
        final int h = Math.max(24, Math.round(source.getHeight() / scale));
        final Bitmap small = Bitmap.createScaledBitmap(source, w, h, true).copy(Bitmap.Config.ARGB_8888, true);
        final int[] px = new int[w * h];
        small.getPixels(px, 0, w, 0, 0, w, h);
        final int r = 2;
        boxBlur(px, w, h, r, true);
        boxBlur(px, w, h, r, false);
        boxBlur(px, w, h, r, true);
        boxBlur(px, w, h, r, false);
        small.setPixels(px, 0, w, 0, 0, w, h);
        return small;
    }

    private static void boxBlur(int[] px, int w, int h, int r, boolean horizontal) {
        final int lines = horizontal ? h : w;
        final int len = horizontal ? w : h;
        final int[] tmp = new int[len];
        for (int line = 0; line < lines; line++) {
            for (int i = 0; i < len; i++) {
                int a = 0, rr = 0, g = 0, b = 0, cnt = 0;
                for (int k = -r; k <= r; k++) {
                    int idx = i + k;
                    if (idx < 0) {
                        idx = 0;
                    } else if (idx >= len) {
                        idx = len - 1;
                    }
                    final int p = horizontal ? px[line * w + idx] : px[idx * w + line];
                    a += (p >>> 24);
                    rr += (p >> 16) & 0xFF;
                    g += (p >> 8) & 0xFF;
                    b += p & 0xFF;
                    cnt++;
                }
                tmp[i] = ((a / cnt) << 24) | ((rr / cnt) << 16) | ((g / cnt) << 8) | (b / cnt);
            }
            for (int i = 0; i < len; i++) {
                if (horizontal) {
                    px[line * w + i] = tmp[i];
                } else {
                    px[i * w + line] = tmp[i];
                }
            }
        }
    }

    // --------------------------------------------------------------- рисование

    public static void draw(Canvas canvas, RecyclerView list) {
        try {
            drawInternal(canvas, list);
        } catch (Throwable e) {
            FileLog.e(e);
        }
    }

    private static void setClip(View cell, int code) {
        final Integer old = clipState.get(cell);
        final int o = old == null ? 0 : old;
        if (o == code) {
            return;
        }
        clipState.put(cell, code);
        if (code == 0) {
            cell.setClipToOutline(false);
        } else {
            cell.setOutlineProvider(PROVIDER);
            cell.setClipToOutline(true);
            cell.invalidateOutline();
        }
    }

    private static void releaseClips(RecyclerView list) {
        for (int i = 0; i < list.getChildCount(); i++) {
            final View v = list.getChildAt(i);
            if (v instanceof DialogCell) {
                setClip(v, 0);
            }
        }
    }

    private static int radiusPx() {
        return Math.round(dp(Math.max(10f, Math.min(28f, ExteraConfig.getSectionRadius()))));
    }

    private static void drawInternal(Canvas canvas, RecyclerView list) {
        final boolean merge = ExteraConfig.getChatCardsMerge();
        final boolean outline = ExteraConfig.getChatCardsOutline();
        final boolean bg = hasBg();
        if ((!merge && !outline && !bg) || AndroidUtilities.isTablet()) {
            releaseClips(list);
            return;
        }
        cells.clear();
        for (int i = 0; i < list.getChildCount(); i++) {
            final View v = list.getChildAt(i);
            if (v instanceof DialogCell && v.getVisibility() == View.VISIBLE) {
                cells.add((DialogCell) v);
            }
        }
        if (cells.isEmpty()) {
            return;
        }
        Collections.sort(cells, BY_Y);
        if (merge) {
            paintUnder(canvas, list);
        }
        final float left = dp(8);
        final float right = list.getWidth() - dp(8);
        int i = 0;
        while (i < cells.size()) {
            final DialogCell first = cells.get(i);
            final boolean pinned = first.getIsPinned();
            int j = i;
            while (j + 1 < cells.size()) {
                final DialogCell cur = cells.get(j);
                final DialogCell next = cells.get(j + 1);
                if (next.getIsPinned() != pinned || next.getY() - (cur.getY() + cur.getHeight()) > dp(2)) {
                    break;
                }
                j++;
            }
            final DialogCell last = cells.get(j);
            final int from = i;
            i = j + 1;
            if (!merge && !(pinned && (bg || outline))) {
                for (int k = from; k <= j; k++) {
                    setClip(cells.get(k), 0);
                }
                continue;
            }
            final boolean openTop = continues(list, first, pinned, -1);
            final boolean openBottom = continues(list, last, pinned, 1);
            final float top = openTop ? first.getY() - dp(80) : first.getY() + dp(4);
            final float bottom = openBottom ? last.getY() + last.getHeight() + dp(80) : last.getY() + last.getHeight() - dp(4);
            final int radiusCode = radiusPx() << 3;
            for (int k = from; k <= j; k++) {
                setClip(cells.get(k), 1 | radiusCode | (k == from && !openTop ? 2 : 0) | (k == j && !openBottom ? 4 : 0));
            }
            drawCard(canvas, list, left, top, right, bottom, pinned, merge, outline);
        }
        cells.clear();
    }

    private static int dimAlpha() {
        final int dim = Math.max(0, Math.min(100, ExteraConfig.getChatCardsDim()));
        return Math.min(235, Math.round(dim * 2.3f));
    }

    private static int scrimColor() {
        final int alpha = dimAlpha();
        return Theme.isCurrentThemeDark() ? (alpha << 24) : ((alpha << 24) | 0x00FFFFFF);
    }

    /** Фон под карточками: серый / белый / цвет / картинка. */
    private static void paintUnder(Canvas canvas, RecyclerView list) {
        final int mode = ExteraConfig.getChatCardsUnder();
        if (mode == 1) {
            canvas.drawColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        } else if (mode == 2) {
            canvas.drawColor(ExteraConfig.getChatCardsUnderColor() | 0xFF000000);
        } else if (mode == 3 && hasUnderBg()) {
            final Bitmap bmp = background(1);
            if (bmp != null) {
                final float w = list.getWidth();
                final float h = list.getHeight();
                final float k = Math.max(w / bmp.getWidth(), h / bmp.getHeight());
                final int sw = Math.max(1, Math.round(w / k));
                final int sh = Math.max(1, Math.round(h / k));
                src.set((bmp.getWidth() - sw) / 2, (bmp.getHeight() - sh) / 2, (bmp.getWidth() + sw) / 2, (bmp.getHeight() + sh) / 2);
                rect.set(0, 0, w, h);
                canvas.drawBitmap(bmp, src, rect, bitmapPaint);
                fillPaint.setShader(null);
                fillPaint.setStyle(Paint.Style.FILL);
                fillPaint.setColor(scrimColor());
                canvas.drawRect(rect, fillPaint);
                return;
            }
            canvas.drawColor(Theme.getColor(Theme.key_windowBackgroundGray));
        } else {
            canvas.drawColor(Theme.getColor(Theme.key_windowBackgroundGray));
        }
    }

    /** Есть ли у карточки продолжение за границей видимых строк. */
    private static boolean continues(RecyclerView list, DialogCell cell, boolean pinned, int direction) {
        try {
            final int pos = list.getChildAdapterPosition(cell);
            if (pos < 0 || !(list.getAdapter() instanceof org.telegram.ui.Adapters.DialogsAdapter)) {
                return false;
            }
            final int other = pos + direction;
            if (other < 0 || other >= list.getAdapter().getItemCount()) {
                return false;
            }
            final Object item = ((org.telegram.ui.Adapters.DialogsAdapter) list.getAdapter()).getItem(other);
            return item instanceof TLRPC.Dialog && ((TLRPC.Dialog) item).pinned == pinned;
        } catch (Throwable e) {
            return false;
        }
    }

    private static void drawCard(Canvas canvas, RecyclerView list, float l, float t, float r, float b, boolean pinned, boolean merge, boolean outline) {
        rect.set(l, t, r, b);
        final float radius = dp(Math.max(10f, Math.min(28f, ExteraConfig.getSectionRadius())));
        final boolean useBg = pinned && hasBg();
        if (merge || useBg) {
            fillPaint.setStyle(Paint.Style.FILL);
            fillPaint.setShader(null);
            final int cardAlpha = Math.round(Math.max(0, Math.min(100, ExteraConfig.getChatCardsAlpha())) * 2.55f);
            fillPaint.setColor(androidx.core.graphics.ColorUtils.setAlphaComponent(Theme.getColor(Theme.key_windowBackgroundWhite), cardAlpha));
            canvas.drawRoundRect(rect, radius, radius, fillPaint);
        }
        if (useBg) {
            final Bitmap bmp = background(0);
            if (bmp != null) {
                final int save = canvas.save();
                clipPath.rewind();
                clipPath.addRoundRect(rect, radius, radius, Path.Direction.CW);
                canvas.clipPath(clipPath);
                final int layer = canvas.saveLayer(rect, null);
                final float w = rect.width();
                final float h = rect.height();
                final float zoom = 1f + Math.max(0, Math.min(100, ExteraConfig.getChatCardsZoom())) / 50f;
                final float px = Math.max(0, Math.min(100, ExteraConfig.getChatCardsPosX())) / 100f;
                final float py = Math.max(0, Math.min(100, ExteraConfig.getChatCardsPosY())) / 100f;
                final float k = Math.max(w / bmp.getWidth(), h / bmp.getHeight()) * zoom;
                final int sw = Math.max(1, Math.min(bmp.getWidth(), Math.round(w / k)));
                final int sh = Math.max(1, Math.min(bmp.getHeight(), Math.round(h / k)));
                final int sx = Math.round((bmp.getWidth() - sw) * px);
                final int sy = Math.round((bmp.getHeight() - sh) * py);
                src.set(sx, sy, sx + sw, sy + sh);
                canvas.drawBitmap(bmp, src, rect, bitmapPaint);
                final float fade = Math.min(dp(44), h / 3f);
                maskPaint.setShader(new LinearGradient(0, rect.top, 0, rect.bottom,
                        new int[]{0x00000000, 0xFF000000, 0xFF000000, 0x00000000},
                        new float[]{0f, fade / h, 1f - fade / h, 1f}, Shader.TileMode.CLAMP));
                canvas.drawRect(rect, maskPaint);
                maskPaint.setShader(null);
                canvas.restoreToCount(layer);
                fillPaint.setColor(scrimColor());
                canvas.drawRect(rect, fillPaint);
                canvas.restoreToCount(save);
            }
        }
        if (outline) {
            final boolean dark = Theme.isCurrentThemeDark();
            final float sw = Math.max(1f, dp(1f));
            strokePaint.setStrokeWidth(sw);
            strokePaint.setShader(null);
            strokePaint.setColor(dark ? 0x38FFFFFF : 0x26000000);
            rect.inset(sw / 2f, sw / 2f);
            canvas.drawRoundRect(rect, radius, radius, strokePaint);
        }
    }
}
