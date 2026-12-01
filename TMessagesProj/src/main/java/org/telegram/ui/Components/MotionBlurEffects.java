package org.telegram.ui.Components;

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
