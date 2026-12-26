#!/usr/bin/env python3
"""rynuluGram: чат с ИИ-агентом (любой OpenAI-совместимый API)."""
import io, sys

SA = "TMessagesProj/src/main/java/org/telegram/ui/SettingsActivity.java"
AG = "TMessagesProj/src/main/java/org/telegram/ui/AiAgentActivity.java"

def read(p): return io.open(p, encoding="utf-8").read()

def replace(src, old, new, path):
    if src.count(old) != 1:
        sys.exit("Не найдено место вставки в %s: %r" % (path, old))
    return src.replace(old, new)

CODE = r'''package org.telegram.ui;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.provider.MediaStore;
import android.util.Base64;
import android.view.Gravity;
import android.view.View;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import androidx.core.content.FileProvider;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import org.json.JSONArray;
import org.json.JSONObject;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Components.LayoutHelper;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

public class AiAgentActivity extends BaseFragment {

    private static final int CAMERA = 7101, GALLERY = 7102;
    // история живёт, пока приложение запущено
    private static JSONArray history = new JSONArray();
    private static boolean busy;
    private static AiAgentActivity visible;

    private LinearLayout messages;
    private ScrollView scroll;
    private EditText input;
    private String photo; // base64 jpeg
    private File photoFile;

    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("ai_agent", Context.MODE_PRIVATE);
    }

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setTitle("ИИ-агент");
        actionBar.createMenu().addItem(2, R.drawable.msg_delete);
        actionBar.createMenu().addItem(1, R.drawable.msg_settings);
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) finishFragment();
                else if (id == 1) settings();
                else if (id == 2 && !busy) {
                    history = new JSONArray();
                    render();
                }
            }
        });

        LinearLayout root = new LinearLayout(context);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));
        ViewCompat.setOnApplyWindowInsetsListener(root, (v, insets) -> {
            int bottom = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.ime()).bottom;
            v.setPadding(0, 0, 0, bottom);
            return insets;
        });

        scroll = new ScrollView(context);
        messages = new LinearLayout(context);
        messages.setOrientation(LinearLayout.VERTICAL);
        messages.setPadding(dp(8), dp(8), dp(8), dp(8));
        scroll.addView(messages);
        root.addView(scroll, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, 0, 1f));

        LinearLayout bar = new LinearLayout(context);
        bar.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.addView(button(context, "📷", v -> pickPhoto()));
        input = new EditText(context);
        input.setHint("Сообщение");
        input.setMaxLines(5);
        input.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        input.setHintTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteHintText));
        bar.addView(input, LayoutHelper.createLinear(0, LayoutHelper.WRAP_CONTENT, 1f));
        bar.addView(button(context, "➤", v -> send()));
        root.addView(bar, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT));

        fragmentView = root;
        render();
        return root;
    }

    private TextView button(Context context, String text, View.OnClickListener listener) {
        TextView view = new TextView(context);
        view.setText(text);
        view.setTextSize(22);
        view.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlueText));
        view.setPadding(dp(12), dp(10), dp(12), dp(10));
        view.setOnClickListener(listener);
        return view;
    }

    @Override
    public void onResume() {
        super.onResume();
        visible = this;
        AndroidUtilities.requestAdjustResize(getParentActivity(), classGuid);
        render();
    }

    private void render() {
        if (messages == null) return;
        Context context = messages.getContext();
        messages.removeAllViews();
        if (history.length() == 0) {
            bubble(context, "Открой настройки (шестерёнка), укажи адрес API, ключ и модель, затем напиши сообщение.", false);
        }
        for (int i = 0; i < history.length(); i++) {
            JSONObject m = history.optJSONObject(i);
            Object content = m.opt("content");
            String text = content instanceof JSONArray
                    ? "📷 " + ((JSONArray) content).optJSONObject(0).optString("text")
                    : String.valueOf(content);
            bubble(context, text, "user".equals(m.optString("role")));
        }
        if (busy) bubble(context, "Думаю…", false);
        scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN));
    }

    private void bubble(Context context, String text, boolean mine) {
        TextView view = new TextView(context);
        view.setText(text);
        view.setTextSize(16);
        view.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        view.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
        view.setPadding(dp(12), dp(8), dp(12), dp(8));
        view.setOnClickListener(v -> {
            AndroidUtilities.addToClipboard(text);
            Toast.makeText(context, "Скопировано", Toast.LENGTH_SHORT).show();
        });
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.gravity = mine ? Gravity.RIGHT : Gravity.LEFT;
        lp.setMargins(mine ? dp(48) : 0, dp(4), mine ? 0 : dp(48), dp(4));
        messages.addView(view, lp);
    }

    private void settings() {
        Context context = getParentActivity();
        if (context == null) return;
        LinearLayout box = new LinearLayout(context);
        box.setOrientation(LinearLayout.VERTICAL);
        String[] keys = {"url", "key", "model"};
        String[] hints = {"Адрес, например https://api.openai.com/v1", "API-ключ", "Название модели"};
        EditText[] fields = new EditText[3];
        for (int i = 0; i < 3; i++) {
            fields[i] = new EditText(context);
            fields[i].setHint(hints[i]);
            fields[i].setSingleLine(true);
            fields[i].setText(prefs().getString(keys[i], ""));
            fields[i].setTextColor(Theme.getColor(Theme.key_dialogTextBlack));
            fields[i].setHintTextColor(Theme.getColor(Theme.key_dialogTextHint));
            box.addView(fields[i]);
        }
        fields[1].setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle("Настройки ИИ");
        builder.setView(box);
        builder.setPositiveButton("Сохранить", (d, w) -> {
            SharedPreferences.Editor editor = prefs().edit();
            for (int i = 0; i < 3; i++) editor.putString(keys[i], fields[i].getText().toString().trim());
            editor.apply();
        });
        builder.setNegativeButton("Отмена", null);
        showDialog(builder.create());
    }

    private void pickPhoto() {
        Context context = getParentActivity();
        if (context == null) return;
        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setItems(new CharSequence[]{"Сделать фото", "Из галереи"}, (d, which) -> {
            if (which == 0) camera();
            else startActivityForResult(new Intent(Intent.ACTION_GET_CONTENT).setType("image/*"), GALLERY);
        });
        showDialog(builder.create());
    }

    private void camera() {
        Activity activity = getParentActivity();
        if (activity == null) return;
        if (activity.checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            activity.requestPermissions(new String[]{Manifest.permission.CAMERA}, CAMERA);
            Toast.makeText(activity, "Разреши камеру и нажми ещё раз", Toast.LENGTH_LONG).show();
            return;
        }
        try {
            photoFile = new File(AndroidUtilities.getCacheDir(), "ai_photo.jpg");
            Uri uri = FileProvider.getUriForFile(activity, ApplicationLoader.getApplicationId() + ".provider", photoFile);
            Intent intent = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, uri);
            intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivityForResult(intent, CAMERA);
        } catch (Exception e) {
            Toast.makeText(activity, "Камера не открылась: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    @Override
    public void onActivityResultFragment(int requestCode, int resultCode, Intent data) {
        if (resultCode != Activity.RESULT_OK || (requestCode != CAMERA && requestCode != GALLERY)) return;
        try {
            Uri uri = requestCode == CAMERA ? Uri.fromFile(photoFile) : data.getData();
            BitmapFactory.Options options = new BitmapFactory.Options();
            options.inJustDecodeBounds = true;
            try (InputStream in = ApplicationLoader.applicationContext.getContentResolver().openInputStream(uri)) {
                BitmapFactory.decodeStream(in, null, options);
            }
            options.inSampleSize = Math.max(1, Math.max(options.outWidth, options.outHeight) / 1280);
            options.inJustDecodeBounds = false;
            try (InputStream in = ApplicationLoader.applicationContext.getContentResolver().openInputStream(uri)) {
                Bitmap bitmap = BitmapFactory.decodeStream(in, null, options);
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                bitmap.compress(Bitmap.CompressFormat.JPEG, 80, out);
                photo = Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP);
            }
            Toast.makeText(getParentActivity(), "Фото прикреплено, напиши вопрос", Toast.LENGTH_SHORT).show();
        } catch (Exception e) {
            Toast.makeText(getParentActivity(), "Не удалось прочитать фото", Toast.LENGTH_SHORT).show();
        }
    }

    private void send() {
        String text = input.getText().toString().trim();
        if (busy || (text.isEmpty() && photo == null)) return;
        String url = prefs().getString("url", ""), key = prefs().getString("key", ""), model = prefs().getString("model", "");
        if (!url.startsWith("https://") || model.isEmpty()) {
            settings();
            return;
        }
        try {
            JSONObject message = new JSONObject().put("role", "user");
            if (photo == null) {
                message.put("content", text);
            } else {
                message.put("content", new JSONArray()
                        .put(new JSONObject().put("type", "text").put("text", text.isEmpty() ? "Что на фото?" : text))
                        .put(new JSONObject().put("type", "image_url")
                                .put("image_url", new JSONObject().put("url", "data:image/jpeg;base64," + photo))));
            }
            history.put(message);
            String body = new JSONObject().put("model", model).put("messages", history).toString();
            photo = null;
            input.setText("");
            busy = true;
            render();
            new Thread(() -> request(url, key, body)).start();
        } catch (Exception e) {
            Toast.makeText(getParentActivity(), e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    private static void request(String base, String key, String body) {
        String answer = null, error = null;
        try {
            String url = base.replaceAll("/+$", "");
            if (!url.endsWith("/chat/completions")) url += "/chat/completions";
            HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(20000);
            c.setReadTimeout(120000);
            c.setRequestMethod("POST");
            c.setRequestProperty("Content-Type", "application/json");
            if (!key.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + key);
            c.setDoOutput(true);
            c.getOutputStream().write(body.getBytes(StandardCharsets.UTF_8));
            int code = c.getResponseCode();
            InputStream in = code < 400 ? c.getInputStream() : c.getErrorStream();
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            for (int n; in != null && (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
            String response = out.toString("UTF-8");
            if (code >= 400) error = "Ошибка " + code + ": " + response;
            else answer = new JSONObject(response).getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content");
        } catch (Exception e) {
            error = "Ошибка: " + e.getMessage();
        }
        String result = answer, failure = error;
        AndroidUtilities.runOnUIThread(() -> {
            busy = false;
            if (result != null) {
                try {
                    history.put(new JSONObject().put("role", "assistant").put("content", result));
                } catch (Exception ignore) {}
            } else {
                // неудачный запрос убираем из истории, чтобы он не ломал следующие
                history.remove(history.length() - 1);
                Toast.makeText(ApplicationLoader.applicationContext, failure, Toast.LENGTH_LONG).show();
            }
            if (visible != null) visible.render();
        });
    }
}
'''

sa = read(SA)
if "AiAgentActivity" in sa:
    sys.exit("Патч уже применён")
lang = "        items.add(SettingCell.Factory.of(10, "
start = sa.find(lang)
if start < 0:
    sys.exit("Не найдена строка языка в настройках")
end = sa.index("\n", start) + 1
sa = sa[:end] + ('        items.add(SettingCell.Factory.of(101, IconBackgroundColors.PURPLE.top, IconBackgroundColors.PURPLE.bottom, '
    'R.drawable.msg_bot, "ИИ-агент"));\n') + sa[end:]
sa = replace(sa, "            case 10:\n                presentSettingFragment(new LanguageSelectActivity());\n",
    "            case 101:\n                presentSettingFragment(new AiAgentActivity());\n                break;\n"
    "            case 10:\n                presentSettingFragment(new LanguageSelectActivity());\n", SA)

for path, text in ((SA, sa), (AG, CODE)):
    io.open(path, "w", encoding="utf-8").write(text)
print("Готово")
