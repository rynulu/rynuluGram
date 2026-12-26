package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.view.Gravity;
import android.view.View;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.Toast;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.R;
import org.telegram.messenger.browser.Browser;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;

import java.util.List;

public class QuickButton {

    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("quick_button", Context.MODE_PRIVATE);
    }

    public static String label() {
        return prefs().getString("label", "Выключена");
    }

    private static void save(String type, String target, String label) {
        prefs().edit().putString("type", type).putString("target", target).putString("label", label).apply();
    }

    public static ImageView create(BaseFragment fragment, Context context) {
        ImageView button = new ImageView(context);
        button.setScaleType(ImageView.ScaleType.CENTER);
        button.setImageResource(R.drawable.msg_openin);
        button.setColorFilter(Theme.getColor(Theme.key_chats_actionIcon));
        button.setBackground(Theme.createSimpleSelectorCircleDrawable(dp(52),
                Theme.getColor(Theme.key_chats_actionBackground), Theme.getColor(Theme.key_chats_actionPressedBackground)));
        button.setElevation(dp(4));
        button.setOnClickListener(v -> open(context));
        button.setOnLongClickListener(v -> {
            showSettings(fragment, () -> update(button));
            return true;
        });
        update(button);
        return button;
    }

    public static void update(View button) {
        if (button != null) {
            button.setVisibility(prefs().getString("type", null) == null ? View.GONE : View.VISIBLE);
        }
    }

    public static void place(View button, int bottom) {
        if (button == null) return;
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(dp(52), dp(52), Gravity.BOTTOM | Gravity.LEFT);
        lp.leftMargin = dp(16);
        lp.bottomMargin = bottom + dp(12);
        button.setLayoutParams(lp);
    }

    private static void open(Context context) {
        String type = prefs().getString("type", null);
        String target = prefs().getString("target", null);
        if (type == null || target == null) return;
        try {
            if (type.equals("app")) {
                Intent intent = context.getPackageManager().getLaunchIntentForPackage(target);
                if (intent == null) {
                    Toast.makeText(context, "Приложение не найдено", Toast.LENGTH_SHORT).show();
                    return;
                }
                context.startActivity(intent);
            } else {
                Browser.openUrl(context, Uri.parse(target));
            }
        } catch (Exception e) {
            Toast.makeText(context, "Не удалось открыть", Toast.LENGTH_SHORT).show();
        }
    }

    public static void showSettings(BaseFragment fragment, Runnable done) {
        Context context = fragment.getParentActivity();
        if (context == null) return;
        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle("Плавающая кнопка");
        builder.setItems(new CharSequence[]{"Открывать приложение", "Открывать сайт", "Выключить"}, (d, which) -> {
            if (which == 0) {
                chooseApp(fragment, done);
            } else if (which == 1) {
                enterSite(fragment, done);
            } else {
                prefs().edit().clear().apply();
                done.run();
            }
        });
        fragment.showDialog(builder.create());
    }

    private static void chooseApp(BaseFragment fragment, Runnable done) {
        Context context = fragment.getParentActivity();
        if (context == null) return;
        PackageManager pm = context.getPackageManager();
        Intent main = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
        java.util.Collections.sort(apps, new ResolveInfo.DisplayNameComparator(pm));
        CharSequence[] names = new CharSequence[apps.size()];
        for (int i = 0; i < names.length; i++) {
            names[i] = apps.get(i).loadLabel(pm);
        }
        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle("Выбери приложение");
        builder.setItems(names, (d, which) -> {
            save("app", apps.get(which).activityInfo.packageName, names[which].toString());
            done.run();
        });
        later(() -> fragment.showDialog(builder.create()));
    }

    private static void enterSite(BaseFragment fragment, Runnable done) {
        Context context = fragment.getParentActivity();
        if (context == null) return;
        EditText input = new EditText(context);
        input.setHint("example.com");
        input.setSingleLine(true);
        input.setTextColor(Theme.getColor(Theme.key_dialogTextBlack));
        input.setHintTextColor(Theme.getColor(Theme.key_dialogTextHint));
        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle("Адрес сайта");
        builder.setView(input);
        builder.setPositiveButton("Сохранить", (d, w) -> {
            String url = input.getText().toString().trim();
            if (url.isEmpty()) return;
            if (!url.startsWith("http://") && !url.startsWith("https://")) url = "https://" + url;
            save("url", url, url);
            done.run();
        });
        builder.setNegativeButton("Отмена", null);
        later(() -> fragment.showDialog(builder.create()));
    }

    // второй диалог открываем после закрытия первого
    private static void later(Runnable r) {
        org.telegram.messenger.AndroidUtilities.runOnUIThread(r, 200);
    }
}
