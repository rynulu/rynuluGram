package org.telegram.ui;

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
