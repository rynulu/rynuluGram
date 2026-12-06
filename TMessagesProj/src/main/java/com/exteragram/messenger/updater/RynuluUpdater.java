package com.exteragram.messenger.updater;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.widget.Toast;

import androidx.core.content.FileProvider;

import com.exteragram.messenger.ExteraConfig;

import org.json.JSONArray;
import org.json.JSONObject;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.BuildVars;
import org.telegram.messenger.FileLog;
import org.telegram.ui.ActionBar.AlertDialog;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * Проверка и установка обновлений из GitHub Releases (rynulu/rynuluGram).
 */
public class RynuluUpdater {

    private static final String API = "https://api.github.com/repos/rynulu/rynuluGram/releases/latest";
    private static final long DAY_MS = 24L * 60L * 60L * 1000L;
    private static boolean running;

    private static long intervalDays() {
        final int idx = ExteraConfig.getRgUpdateDays();
        return idx == 1 ? 4 : idx == 2 ? 7 : 2;
    }

    public static void check(final Activity activity, final boolean force) {
        if (activity == null || running) {
            return;
        }
        if (!force) {
            if (!ExteraConfig.getRgUpdateAuto()) {
                return;
            }
            if (System.currentTimeMillis() - ExteraConfig.getRgUpdateLast() < intervalDays() * DAY_MS) {
                return;
            }
        }
        running = true;
        if (force) {
            Toast.makeText(activity, "Проверяю обновления…", Toast.LENGTH_SHORT).show();
        }
        new Thread(() -> {
            long remote = 0;
            String tag = null;
            String apk = null;
            String body = null;
            boolean ok = false;
            try {
                final HttpURLConnection c = (HttpURLConnection) new URL(API).openConnection();
                c.setConnectTimeout(10000);
                c.setReadTimeout(15000);
                c.setRequestProperty("Accept", "application/vnd.github+json");
                c.setRequestProperty("User-Agent", "rynuluGram");
                if (c.getResponseCode() == 200) {
                    final String json = readAll(c.getInputStream());
                    final JSONObject o = new JSONObject(json);
                    tag = o.optString("tag_name", "");
                    body = o.optString("body", "");
                    final JSONArray assets = o.optJSONArray("assets");
                    if (assets != null) {
                        for (int i = 0; i < assets.length(); i++) {
                            final JSONObject a = assets.getJSONObject(i);
                            if (a.optString("name", "").endsWith(".apk")) {
                                apk = a.optString("browser_download_url", null);
                                break;
                            }
                        }
                    }
                    final String digits = tag.replaceAll("[^0-9]", "");
                    remote = digits.isEmpty() ? 0 : Long.parseLong(digits);
                    ok = true;
                }
                c.disconnect();
            } catch (Throwable e) {
                FileLog.e(e);
            }
            final boolean fOk = ok;
            final long fRemote = remote;
            final String fApk = apk;
            final String fBody = body;
            AndroidUtilities.runOnUIThread(() -> {
                running = false;
                if (!fOk) {
                    if (force) {
                        Toast.makeText(activity, "Не удалось проверить обновления", Toast.LENGTH_LONG).show();
                    }
                    return;
                }
                ExteraConfig.setRgUpdateLast(System.currentTimeMillis());
                if (fRemote > BuildVars.BUILD_VERSION && fApk != null) {
                    showDialog(activity, fRemote, fBody, fApk);
                } else if (force) {
                    Toast.makeText(activity, "Установлена последняя версия", Toast.LENGTH_SHORT).show();
                }
            });
        }).start();
    }

    private static void showDialog(final Activity activity, long version, String body, final String apkUrl) {
        try {
            String text = "Доступна новая версия: " + version;
            if (body != null && !body.trim().isEmpty()) {
                final String b = body.trim();
                text += "\n\n" + (b.length() > 600 ? b.substring(0, 600) + "…" : b);
            }
            final AlertDialog.Builder builder = new AlertDialog.Builder(activity);
            builder.setTitle("Обновление rynuluGram");
            builder.setMessage(text);
            builder.setPositiveButton("Скачать и обновить", (d, w) -> download(activity, apkUrl));
            builder.setNegativeButton("Позже", null);
            builder.show();
        } catch (Throwable e) {
            FileLog.e(e);
        }
    }

    private static void download(final Activity activity, final String url) {
        Toast.makeText(activity, "Скачиваю обновление…", Toast.LENGTH_LONG).show();
        new Thread(() -> {
            File out = null;
            try {
                out = new File(activity.getCacheDir(), "rynulu_update.apk");
                final HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
                c.setInstanceFollowRedirects(true);
                c.setConnectTimeout(15000);
                c.setReadTimeout(30000);
                c.setRequestProperty("User-Agent", "rynuluGram");
                if (c.getResponseCode() / 100 != 2) {
                    throw new RuntimeException("HTTP " + c.getResponseCode());
                }
                try (InputStream in = c.getInputStream(); FileOutputStream fo = new FileOutputStream(out)) {
                    final byte[] buf = new byte[64 * 1024];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        fo.write(buf, 0, n);
                    }
                }
                c.disconnect();
                final File done = out;
                AndroidUtilities.runOnUIThread(() -> install(activity, done));
            } catch (Throwable e) {
                FileLog.e(e);
                AndroidUtilities.runOnUIThread(() -> Toast.makeText(activity, "Не удалось скачать обновление", Toast.LENGTH_LONG).show());
            }
        }).start();
    }

    private static void install(Activity activity, File apk) {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.getPackageManager().canRequestPackageInstalls()) {
                Toast.makeText(activity, "Разрешите установку из этого приложения и нажмите «Проверить сейчас» ещё раз", Toast.LENGTH_LONG).show();
                final Intent s = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + activity.getPackageName()));
                activity.startActivity(s);
                return;
            }
            final Uri uri = FileProvider.getUriForFile(activity, activity.getPackageName() + ".provider", apk);
            final Intent i = new Intent(Intent.ACTION_VIEW);
            i.setDataAndType(uri, "application/vnd.android.package-archive");
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(i);
        } catch (Throwable e) {
            FileLog.e(e);
            Toast.makeText(activity, "Не удалось запустить установку", Toast.LENGTH_LONG).show();
        }
    }

    private static String readAll(InputStream in) throws Exception {
        final ByteArrayOutputStream bo = new ByteArrayOutputStream();
        final byte[] buf = new byte[8192];
        int n;
        while ((n = in.read(buf)) > 0) {
            bo.write(buf, 0, n);
        }
        in.close();
        return bo.toString("UTF-8");
    }
}
