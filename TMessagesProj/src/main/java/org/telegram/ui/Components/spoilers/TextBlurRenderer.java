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
 * Alternative looks for hidden (spoiler) text.
 * DOTS is the stock particle effect, drawn by SpoilerEffect itself.
 */
public final class TextBlurRenderer {

    public static final int STYLE_DOTS = 0;
    public static final int STYLE_MOSAIC = 1;
    public static final int STYLE_SOFT = 2;
    public static final int STYLE_LINES = 3;

    private static final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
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

    public static void draw(Canvas canvas, Rect bounds, int color, int alpha, int style) {
        if (bounds.isEmpty() || Color.alpha(color) == 0) {
            return;
        }
        final int baseAlpha = Math.round(Color.alpha(color) * (alpha / 255f));
        final int rgb = color & 0x00FFFFFF;
        final int save = canvas.save();
        canvas.clipRect(bounds);
        paint.setStyle(Paint.Style.FILL);
        paint.setShader(null);
        switch (style) {
            case STYLE_MOSAIC:
                drawMosaic(canvas, bounds, rgb, baseAlpha);
                break;
            case STYLE_SOFT:
                drawSoft(canvas, bounds, rgb, baseAlpha);
                break;
            case STYLE_LINES:
                drawLines(canvas, bounds, rgb, baseAlpha);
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

    private static void drawMosaic(Canvas canvas, Rect b, int rgb, int baseAlpha) {
        final float target = AndroidUtilities.dpf2(3.6f);
        final int cols = Math.max(1, Math.round(b.width() / target));
        final int rows = Math.max(1, Math.round(b.height() / target));
        final float cw = b.width() / (float) cols;
        final float ch = b.height() / (float) rows;
        final float gap = Math.min(1f, Math.min(cw, ch) * 0.12f);
        final int seed = b.left * 31 + b.top * 17;
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                final float n = noise(c, r, seed);
                if (n < 0.14f) {
                    continue;
                }
                final float a = 0.30f + 0.70f * ((n - 0.14f) / 0.86f);
                paint.setColor(rgb | (Math.round(baseAlpha * a) << 24));
                final float l = b.left + c * cw;
                final float t = b.top + r * ch;
                canvas.drawRect(l, t, l + cw - gap, t + ch - gap, paint);
            }
        }
    }

    private static void drawSoft(Canvas canvas, Rect b, int rgb, int baseAlpha) {
        if (softShader == null || softShaderRgb != rgb) {
            softShader = new RadialGradient(0f, 0f, 1f, new int[]{rgb | 0xFF000000, rgb}, null, Shader.TileMode.CLAMP);
            softShaderRgb = rgb;
        }
        paint.setShader(softShader);
        final float h = b.height();
        final float step = Math.max(AndroidUtilities.dpf2(4f), h * 0.42f);
        final float cy = b.centerY();
        final int seed = b.left * 13 + b.top * 7;
        int i = 0;
        for (float x = b.left; x < b.right + step; x += step, i++) {
            final float n1 = noise(i, 1, seed);
            final float n2 = noise(i, 2, seed);
            final float rx = step * (1.0f + 0.7f * n1);
            final float ry = h * (0.55f + 0.30f * n2);
            paint.setAlpha(Math.round(baseAlpha * (0.38f + 0.30f * n2)));
            canvas.save();
            canvas.translate(x, cy + (n1 - 0.5f) * h * 0.2f);
            canvas.scale(rx, ry);
            canvas.drawCircle(0f, 0f, 1f, paint);
            canvas.restore();
        }
        paint.setShader(null);
    }

    private static void drawLines(Canvas canvas, Rect b, int rgb, int baseAlpha) {
        final float pitch = AndroidUtilities.dpf2(3.4f);
        final float thick = AndroidUtilities.dpf2(1.4f);
        final int rows = Math.max(1, (int) (b.height() / pitch));
        final float offset = (b.height() - rows * pitch) / 2f + (pitch - thick) / 2f;
        final int seed = b.top;
        for (int r = 0; r < rows; r++) {
            final float n = noise(r, 3, seed);
            paint.setColor(rgb | (Math.round(baseAlpha * (0.55f + 0.35f * n)) << 24));
            final float y = b.top + offset + r * pitch;
            canvas.drawRect(b.left, y, b.right, y + thick, paint);
        }
    }
}
