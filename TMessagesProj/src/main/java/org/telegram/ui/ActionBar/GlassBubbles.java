package org.telegram.ui.ActionBar;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Rect;
import android.graphics.Shader;

import org.telegram.messenger.ApplicationLoader;

public class GlassBubbles {

    private static final Paint border = new Paint(Paint.ANTI_ALIAS_FLAG);

    public static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("glass_bubbles", Context.MODE_PRIVATE);
    }

    public static boolean on(boolean out) {
        return prefs().getBoolean(out ? "out" : "in", false);
    }

    public static int opacity(boolean out) {
        return prefs().getInt(out ? "out_opacity" : "in_opacity", 55);
    }

    public static void border(Canvas canvas, Path path, Rect b, int alpha) {
        int strength = prefs().getInt("border", 50) * alpha / 100;
        float width = prefs().getInt("width", 10) / 10f;
        if (strength <= 0 || width <= 0) return;
        border.setStyle(Paint.Style.STROKE);
        border.setStrokeWidth(dp(width));
        int light = (strength << 24) | 0xffffff, dim = ((strength / 5) << 24) | 0xffffff;
        // блик: светлые углы по диагонали
        border.setShader(prefs().getBoolean("glare", true)
                ? new LinearGradient(b.left, b.top, b.right, b.bottom, new int[]{light, dim, light}, null, Shader.TileMode.CLAMP)
                : null);
        border.setColor(light);
        canvas.drawPath(path, border);
    }
}
