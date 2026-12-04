package org.telegram.ui.Components.spoilers;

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
            // softedge-v1: the blob never reaches past the bounds, so it fades to zero before the edge
            final float room = Math.min(cx - b.left, b.right - cx);
            final float roomY = Math.min(cyy - b.top, b.bottom - cyy);
            final float rx = Math.min(step * (1.8f + 0.6f * n1 + 0.15f * (float) Math.sin(t * 0.9f + n3 * TWO_PI)),
                    Math.max(room, AndroidUtilities.dpf2(1f)));
            final float ry = Math.min(h * (0.52f + 0.10f * n2 + 0.04f * (float) Math.sin(t * 0.7f + n1 * TWO_PI)),
                    Math.max(roomY, AndroidUtilities.dpf2(1f)));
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
