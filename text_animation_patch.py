#!/usr/bin/env python3
"""rynuluGram: плавный ввод, удаление и выделение текста."""
import io, os, re, sys

U = "TMessagesProj/src/main/java/org/telegram/ui/"
ET = U + "Components/EditTextCaption.java"
FX = U + "Components/TextFx.java"
AG = U + "AiAgentActivity.java"

def read(p): return io.open(p, encoding="utf-8").read()

HELPER = r'''package org.telegram.ui.Components;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.animation.ValueAnimator;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.text.Editable;
import android.text.Layout;
import android.text.Spanned;
import android.text.TextPaint;
import android.text.TextWatcher;
import android.text.style.CharacterStyle;
import android.text.style.UpdateAppearance;
import android.view.animation.DecelerateInterpolator;
import android.widget.EditText;

import java.util.ArrayList;

public class TextFx implements TextWatcher {

    private static class Fade extends CharacterStyle implements UpdateAppearance {
        float alpha;
        @Override
        public void updateDrawState(TextPaint paint) {
            paint.setAlpha((int) (paint.getAlpha() * alpha));
        }
    }

    private static class Ghost {
        String text;
        float x, y, progress;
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
        a.setInterpolator(new DecelerateInterpolator(1.5f));
        return a;
    }

    @Override
    public void beforeTextChanged(CharSequence s, int start, int count, int after) {
        Layout layout = view.getLayout();
        if (layout == null || !view.isFocused() || count <= after || count > 40) return;
        for (int i = start; i < start + count; ) {
            int step = Character.charCount(Character.codePointAt(s, i));
            Ghost g = new Ghost();
            g.text = s.subSequence(i, Math.min(i + step, s.length())).toString();
            g.x = view.getCompoundPaddingLeft() + layout.getPrimaryHorizontal(i);
            g.y = view.getExtendedPaddingTop() + layout.getLineBaseline(layout.getLineForOffset(i));
            ghosts.add(g);
            i += step;
            ValueAnimator a = animator(260);
            a.addUpdateListener(v -> {
                g.progress = (float) v.getAnimatedValue();
                if (g.progress >= 1f) ghosts.remove(g);
                view.invalidate();
            });
            a.start();
        }
    }

    @Override
    public void onTextChanged(CharSequence s, int start, int before, int count) {
        if (!(s instanceof Editable) || !view.isFocused() || count <= before || count > 200) return;
        Editable text = (Editable) s;
        Fade fade = new Fade();
        text.setSpan(fade, start, start + count, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        ValueAnimator a = animator(240);
        a.addUpdateListener(v -> {
            fade.alpha = (float) v.getAnimatedValue();
            int from = text.getSpanStart(fade), to = text.getSpanEnd(fade);
            if (from < 0) return;
            if (fade.alpha >= 1f) {
                text.removeSpan(fade);
            } else {
                text.setSpan(fade, from, to, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            }
        });
        a.start();
    }

    @Override
    public void afterTextChanged(Editable s) {}

    /** вызывать после super.draw(canvas) */
    public void draw(Canvas canvas) {
        boolean selected = view.getSelectionStart() != view.getSelectionEnd();
        if (selected != hadSelection) {
            hadSelection = selected;
            if (selection != null) selection.cancel();
            if (selected) {
                int full = highlight >>> 24;
                selection = animator(280);
                selection.addUpdateListener(v -> view.setHighlightColor(
                        (highlight & 0x00ffffff) | ((int) (full * (float) v.getAnimatedValue()) << 24)));
                selection.start();
            }
        }
        if (ghosts.isEmpty()) return;
        Paint paint = new Paint(view.getPaint());
        paint.setColor(view.getCurrentTextColor());
        int alpha = paint.getAlpha();
        for (Ghost g : ghosts) {
            paint.setAlpha((int) (alpha * (1f - g.progress)));
            canvas.drawText(g.text, g.x, g.y + dp(10) * g.progress, paint);
        }
    }
}
'''

et = read(ET)
if "TextFx" in et:
    sys.exit("Патч уже применён")
if re.search(r"void draw\(Canvas", et):
    sys.exit("В EditTextCaption уже есть draw(), пришли этот файл")
head = re.search(r"public class EditTextCaption [^{]*\{\n", et)
if not head:
    sys.exit("Не найден класс EditTextCaption")
et = et[:head.end()] + '''
    private TextFx textFx;

    @Override
    public void draw(android.graphics.Canvas canvas) {
        if (textFx == null) textFx = new TextFx(this);
        super.draw(canvas);
        textFx.draw(canvas);
    }
''' + et[head.end():]

files = [(ET, et), (FX, HELPER)]
if os.path.exists(AG):
    ag = read(AG)
    old = "input = new EditText(context);"
    if ag.count(old) == 1:
        ag = ag.replace(old, '''input = new EditText(context) {
            private org.telegram.ui.Components.TextFx fx;
            @Override
            public void draw(android.graphics.Canvas canvas) {
                if (fx == null) fx = new org.telegram.ui.Components.TextFx(this);
                super.draw(canvas);
                fx.draw(canvas);
            }
        };''')
        files.append((AG, ag))

for path, text in files:
    io.open(path, "w", encoding="utf-8").write(text)
print("Готово")
