package org.telegram.ui.Components;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.animation.ValueAnimator;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.text.Editable;
import android.text.Layout;
import android.text.Spanned;
import android.text.TextPaint;
import android.text.TextWatcher;
import android.text.style.CharacterStyle;
import android.text.style.UpdateAppearance;
import android.view.HapticFeedbackConstants;
import android.view.animation.DecelerateInterpolator;
import android.widget.EditText;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.ui.ActionBar.Theme;

import java.util.ArrayList;

public class TextFx implements TextWatcher {

    public static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("text_fx2", Context.MODE_PRIVATE);
    }

    private static boolean on() { return prefs().getBoolean("on", true); }
    private static int get(String key, int def) { return prefs().getInt(key, def); }

    private static class Appear extends CharacterStyle implements UpdateAppearance {
        float t;
        final int style = get("in_style", 1);
        @Override
        public void updateDrawState(TextPaint paint) {
            if (style == 3) { // из акцентного цвета в обычный
                paint.setColor(androidx.core.graphics.ColorUtils.blendARGB(
                        Theme.getColor(Theme.key_chats_actionBackground), paint.getColor(), t));
                return;
            }
            paint.setAlpha((int) (paint.getAlpha() * t));
            if (style == 1) paint.baselineShift += (int) (dp(8) * (1 - t));
            if (style == 2) paint.baselineShift -= (int) (dp(8) * (1 - t));
        }
    }

    private static class Ghost {
        String text;
        float x, y, t;
    }

    private final EditText view;
    private final ArrayList<Ghost> ghosts = new ArrayList<>();
    private ValueAnimator selection;
    private boolean hadSelection;
    private final int highlight;

    public TextFx(EditText view) {
        this.view = view;
        highlight = view.getHighlightColor();
        view.addTextChangedListener(this);
    }

    private static ValueAnimator animator(int duration) {
        ValueAnimator a = ValueAnimator.ofFloat(0f, 1f);
        a.setDuration(duration);
        a.setInterpolator(new DecelerateInterpolator(1.8f));
        return a;
    }

    @Override
    public void beforeTextChanged(CharSequence s, int start, int count, int after) {
        Layout layout = view.getLayout();
        if (!on() || layout == null || !view.isFocused() || count <= after || count > 40) return;
        for (int i = start; i < start + count; ) {
            int step = Character.charCount(Character.codePointAt(s, i));
            Ghost g = new Ghost();
            g.text = s.subSequence(i, Math.min(i + step, s.length())).toString();
            g.x = view.getCompoundPaddingLeft() + layout.getPrimaryHorizontal(i);
            g.y = view.getExtendedPaddingTop() + layout.getLineBaseline(layout.getLineForOffset(i));
            ghosts.add(g);
            i += step;
            ValueAnimator a = animator(get("out_time", 300));
            a.addUpdateListener(v -> {
                g.t = (float) v.getAnimatedValue();
                if (g.t >= 1f) ghosts.remove(g);
                view.invalidate();
            });
            a.start();
        }
    }

    @Override
    public void onTextChanged(CharSequence s, int start, int before, int count) {
        if (!on() || !(s instanceof Editable) || !view.isFocused()) return;
        if (prefs().getBoolean("haptic", false) && count != before) {
            view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
        }
        if (count <= before || count > 200) return;
        Editable text = (Editable) s;
        Appear span = new Appear();
        // анимируем только новые символы
        text.setSpan(span, start + before, start + count, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        ValueAnimator a = animator(get("in_time", 260));
        a.addUpdateListener(v -> {
            span.t = (float) v.getAnimatedValue();
            int from = text.getSpanStart(span), to = text.getSpanEnd(span);
            if (from < 0) return;
            if (span.t >= 1f) text.removeSpan(span);
            else text.setSpan(span, from, to, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        });
        a.start();
    }

    @Override
    public void afterTextChanged(Editable s) {}

    public void draw(Canvas canvas) {
        boolean selected = view.getSelectionStart() != view.getSelectionEnd();
        if (selected != hadSelection) {
            hadSelection = selected;
            if (selection != null) selection.cancel();
            view.setHighlightColor(highlight);
            if (selected && on() && prefs().getBoolean("select", true)) {
                int full = highlight >>> 24;
                selection = animator(300);
                selection.addUpdateListener(v -> view.setHighlightColor(
                        (highlight & 0x00ffffff) | ((int) (full * (float) v.getAnimatedValue()) << 24)));
                selection.start();
            }
        }
        if (ghosts.isEmpty()) return;
        Paint paint = new Paint(view.getPaint());
        paint.setColor(view.getCurrentTextColor());
        int alpha = paint.getAlpha();
        int style = get("out_style", 0);
        float distance = dp(get("distance", 14));
        for (Ghost g : ghosts) {
            paint.setAlpha((int) (alpha * (1f - g.t)));
            float y = style == 0 ? g.y + distance * g.t : style == 1 ? g.y - distance * g.t : g.y;
            canvas.save();
            if (style == 2) canvas.scale(1 - g.t, 1 - g.t, g.x, g.y);
            canvas.drawText(g.text, g.x, y, paint);
            canvas.restore();
        }
    }
}
