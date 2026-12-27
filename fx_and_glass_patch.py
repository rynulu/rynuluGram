#!/usr/bin/env python3
"""rynuluGram: анимации текста и стеклянные пузыри с ползунками. После text_animation_patch.py."""
import io, os, re, sys

U = "TMessagesProj/src/main/java/org/telegram/ui/"
FX = U + "Components/TextFx.java"
MD = U + "ActionBar/MessageDrawable.java"
GB = U + "ActionBar/GlassBubbles.java"
FS = U + "FxSettingsActivity.java"
SA = U + "SettingsActivity.java"

def read(p): return io.open(p, encoding="utf-8").read()

def replace(src, old, new, path):
    if src.count(old) != 1:
        sys.exit("Не найдено место вставки в %s: %r" % (path, old))
    return src.replace(old, new)

TEXTFX = r'''package org.telegram.ui.Components;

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
'''

GLASS = r'''package org.telegram.ui.ActionBar;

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
'''

SCREEN = r'''package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.ColorStateList;
import android.graphics.Canvas;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;

import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.GlassBubbles;
import org.telegram.ui.ActionBar.MessageDrawable;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.TextCheckCell;
import org.telegram.ui.Components.LayoutHelper;
import org.telegram.ui.Components.TextFx;

public class FxSettingsActivity extends BaseFragment {

    private final boolean glass;
    private LinearLayout card;
    private View preview;

    public FxSettingsActivity(boolean glass) {
        this.glass = glass;
    }

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setTitle(glass ? "Стеклянные пузыри" : "Анимация текста");
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) finishFragment();
            }
        });
        ScrollView scroll = new ScrollView(context);
        scroll.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));
        LinearLayout root = new LinearLayout(context);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(12), 0, dp(12), dp(24));
        scroll.addView(root);

        header(root, "Предпросмотр");
        if (glass) {
            preview = new View(context) {
                private final MessageDrawable in = new MessageDrawable(MessageDrawable.TYPE_TEXT, false, false);
                private final MessageDrawable out = new MessageDrawable(MessageDrawable.TYPE_TEXT, true, false);
                @Override
                protected void onDraw(Canvas canvas) {
                    int w = getWidth();
                    in.setTop(0, w, getHeight(), false, false);
                    in.setBounds(dp(8), dp(14), w * 2 / 3, dp(66));
                    in.draw(canvas);
                    out.setTop(0, w, getHeight(), false, false);
                    out.setBounds(w / 3, dp(78), w - dp(8), dp(130));
                    out.draw(canvas);
                }
            };
            GradientDrawable wallpaper = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                    new int[]{0xff6a85d8, 0xff9b6fc4, 0xff4fae9c});
            wallpaper.setCornerRadius(dp(16));
            preview.setBackground(wallpaper);
            root.addView(preview, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, 144));
        } else {
            card(context, root);
            EditText input = new EditText(context) {
                private TextFx fx;
                @Override
                public void draw(Canvas canvas) {
                    if (fx == null) fx = new TextFx(this);
                    super.draw(canvas);
                    fx.draw(canvas);
                }
            };
            input.setHint("Печатай и стирай здесь…");
            input.setTextSize(20);
            input.setBackground(null);
            input.setMinLines(2);
            input.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
            input.setHintTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteHintText));
            card.addView(input);
        }

        SharedPreferences p = glass ? GlassBubbles.prefs() : TextFx.prefs();
        if (glass) {
            header(root, "Где включить");
            card(context, root);
            toggle(p, "in", "Входящие сообщения", false);
            toggle(p, "out", "Исходящие сообщения", false);
            header(root, "Плотность");
            card(context, root);
            slider(p, "in_opacity", "Входящие", 0, 100, 55, " %");
            slider(p, "out_opacity", "Исходящие", 0, 100, 55, " %");
            header(root, "Обводка");
            card(context, root);
            slider(p, "border", "Яркость", 0, 100, 50, " %");
            slider(p, "width", "Толщина (десятые доли)", 0, 40, 10, "");
            toggle(p, "glare", "Блик", true);
        } else {
            header(root, "Основное");
            card(context, root);
            toggle(p, "on", "Анимации включены", true);
            toggle(p, "select", "Плавное выделение", true);
            toggle(p, "haptic", "Вибрация при наборе", false);
            header(root, "Появление");
            card(context, root);
            choice(p, "in_style", "Эффект", new String[]{"Проявление", "Всплытие", "Падение", "Цветная вспышка"}, 1);
            slider(p, "in_time", "Длительность", 100, 800, 260, " мс");
            header(root, "Удаление");
            card(context, root);
            choice(p, "out_style", "Эффект", new String[]{"Падение", "Взлёт", "Сжатие", "Растворение"}, 0);
            slider(p, "out_time", "Длительность", 100, 800, 300, " мс");
            slider(p, "distance", "Дальность полёта", 0, 40, 14, " dp");
        }
        fragmentView = scroll;
        return scroll;
    }

    private void header(LinearLayout root, String text) {
        TextView view = text(root.getContext(), text, 14, Theme.key_windowBackgroundWhiteBlueHeader);
        view.setPadding(dp(14), dp(18), dp(14), dp(8));
        root.addView(view);
    }

    private TextView text(Context context, String value, int size, int colorKey) {
        TextView view = new TextView(context);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(Theme.getColor(colorKey));
        return view;
    }

    private void card(Context context, LinearLayout root) {
        card = new LinearLayout(context);
        card.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable background = new GradientDrawable();
        background.setColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        background.setCornerRadius(dp(16));
        card.setBackground(background);
        card.setPadding(dp(4), dp(6), dp(4), dp(6));
        root.addView(card, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));
    }

    private void changed() {
        if (preview != null) preview.invalidate();
    }

    private void toggle(SharedPreferences p, String key, String title, boolean def) {
        TextCheckCell cell = new TextCheckCell(card.getContext());
        cell.setTextAndCheck(title, p.getBoolean(key, def), false);
        cell.setOnClickListener(v -> {
            boolean value = !cell.isChecked();
            p.edit().putBoolean(key, value).apply();
            cell.setChecked(value);
            changed();
        });
        card.addView(cell);
    }

    private void slider(SharedPreferences p, String key, String title, int min, int max, int def, String unit) {
        Context context = card.getContext();
        TextView label = text(context, title + ": " + p.getInt(key, def) + unit, 16, Theme.key_windowBackgroundWhiteBlackText);
        label.setPadding(dp(17), dp(10), dp(17), 0);
        card.addView(label);
        SeekBar bar = new SeekBar(context);
        ColorStateList accent = ColorStateList.valueOf(Theme.getColor(Theme.key_chats_actionBackground));
        bar.setProgressTintList(accent);
        bar.setThumbTintList(accent);
        bar.setMax(max - min);
        bar.setProgress(p.getInt(key, def) - min);
        bar.setPadding(dp(20), dp(12), dp(20), dp(12));
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar s, int progress, boolean fromUser) {
                p.edit().putInt(key, min + progress).apply();
                label.setText(title + ": " + (min + progress) + unit);
                changed();
            }
            @Override public void onStartTrackingTouch(SeekBar s) {}
            @Override public void onStopTrackingTouch(SeekBar s) {}
        });
        card.addView(bar);
    }

    private void choice(SharedPreferences p, String key, String title, String[] names, int def) {
        TextView view = text(card.getContext(), title + ": " + names[p.getInt(key, def)], 16, Theme.key_windowBackgroundWhiteBlackText);
        view.setPadding(dp(17), dp(12), dp(17), dp(12));
        view.setOnClickListener(v -> showDialog(new AlertDialog.Builder(getParentActivity())
                .setTitle(title)
                .setItems(names, (d, which) -> {
                    p.edit().putInt(key, which).apply();
                    view.setText(title + ": " + names[which]);
                })
                .create()));
        card.addView(view);
    }
}
'''

if not os.path.exists(FX):
    sys.exit("Сначала примени text_animation_patch.py")
md, sa = read(MD), read(SA)
if "GlassBubbles" in md:
    sys.exit("Патч уже применён")

md = replace(md, "if (!shouldRemoveMessageTail() && paintToUse == null &&",
    "if (!GlassBubbles.on(isOut) && !shouldRemoveMessageTail() && paintToUse == null &&", MD)
md = replace(md, "        if (paintToUse == null && gradientShader == null) {\n",
'''        if (paintToUse == null && GlassBubbles.on(isOut)) {
            if (gradientShader == null && overrideColor != null) {
                colorAlpha = Color.alpha(overrideColor);
                paint.setColor(overrideColor);
            }
            int wasAlpha = p.getAlpha();
            int full = gradientShader == null ? colorAlpha * alpha / 255 : alpha;
            p.setAlpha(full * GlassBubbles.opacity(isOut) / 100);
            canvas.drawPath(path, p);
            p.setAlpha(wasAlpha);
            GlassBubbles.border(canvas, path, bounds, alpha);
        } else if (paintToUse == null && gradientShader == null) {
''', MD)

# убираем старый выбор скорости, если он был
sa = re.sub(r"        items\.add\(SettingCell\.Factory\.of\(102,.*\n", "", sa)
sa = re.sub(r"            case 102:\n.*?\.create\(\)\);\n                break;\n", "", sa, flags=re.S)
lang = "        items.add(SettingCell.Factory.of(10, "
start = sa.find(lang)
if start < 0:
    sys.exit("Не найдена строка языка в настройках")
end = sa.index("\n", start) + 1
row = '        items.add(SettingCell.Factory.of(%d, IconBackgroundColors.CYAN.top, IconBackgroundColors.CYAN.bottom, R.drawable.%s, "%s"));\n'
sa = sa[:end] + row % (102, "msg_edit", "Анимация текста") + row % (103, "msg_palette", "Стеклянные пузыри") + sa[end:]
sa = replace(sa, "            case 10:\n                presentSettingFragment(new LanguageSelectActivity());\n",
    "            case 102:\n                presentSettingFragment(new FxSettingsActivity(false));\n                break;\n"
    "            case 103:\n                presentSettingFragment(new FxSettingsActivity(true));\n                break;\n"
    "            case 10:\n                presentSettingFragment(new LanguageSelectActivity());\n", SA)

for path, text in ((FX, TEXTFX), (MD, md), (GB, GLASS), (FS, SCREEN), (SA, sa)):
    io.open(path, "w", encoding="utf-8").write(text)
print("Готово")
