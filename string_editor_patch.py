#!/usr/bin/env python3
"""rynuluGram: редактор строк интерфейса (Язык -> значок карандаша)."""
import io, sys

J = "TMessagesProj/src/main/java/org/telegram/"
LC = J + "messenger/LocaleController.java"
LS = J + "ui/LanguageSelectActivity.java"
SE = J + "ui/StringEditorActivity.java"

def read(p): return io.open(p, encoding="utf-8").read()

def replace(src, old, new, path):
    if src.count(old) != 1:
        sys.exit("Не найдено место вставки в %s: %r" % (path, old))
    return src.replace(old, new)

HOOK = '''    // --- string editor ---
    private android.content.SharedPreferences overridePrefs() {
        LocaleInfo info = currentLocaleInfo;
        String lang = info == null ? "default" : info.shortName;
        return ApplicationLoader.applicationContext.getSharedPreferences("string_overrides_" + lang, Context.MODE_PRIVATE);
    }

    public static String getOverride(String key) {
        return getInstance().overridePrefs().getString(key, null);
    }

    /** value == null removes the override */
    public static void setOverride(String key, String value) {
        android.content.SharedPreferences.Editor editor = getInstance().overridePrefs().edit();
        if (value == null) editor.remove(key); else editor.putString(key, value);
        editor.apply();
    }

    private String getStringV2(String key, @StringRes int stringRes, String fallback) {
        if (ApplicationLoader.applicationContext != null) {
            String name = key;
            if (name == null && stringRes != 0) {
                try {
                    name = ApplicationLoader.applicationContext.getResources().getResourceEntryName(stringRes);
                } catch (Exception ignore) {}
            }
            if (name != null) {
                String custom = overridePrefs().getString(name, null);
                if (custom != null) return custom;
            }
        }
        return getStringOriginal(key, stringRes, fallback);
    }

    private String getStringOriginal(String key, @StringRes int stringRes, String fallback) {
'''

ACTIVITY = r'''package org.telegram.ui;

import android.content.Context;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.Toast;

import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;

import org.telegram.messenger.LocaleController;
import org.telegram.messenger.NotificationCenter;
import org.telegram.messenger.R;
import org.telegram.ui.ActionBar.ActionBar;
import org.telegram.ui.ActionBar.ActionBarMenuItem;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;
import org.telegram.ui.Cells.TextDetailSettingsCell;
import org.telegram.ui.Components.LayoutHelper;
import org.telegram.ui.Components.RecyclerListView;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class StringEditorActivity extends BaseFragment {

    private static final String[] FOLDERS = {"Чаты", "Настройки", "Профиль", "Остальное", "Изменённые"};
    private static final int CHANGED = 4;

    private final int folder; // -1 = list of folders
    private final ArrayList<String> keys = new ArrayList<>();
    private final ArrayList<String> shown = new ArrayList<>();
    private String query = "";
    private RecyclerView.Adapter<RecyclerView.ViewHolder> adapter;

    public StringEditorActivity() {
        this(-1);
    }

    private StringEditorActivity(int folder) {
        this.folder = folder;
    }

    private static int folderOf(String key) {
        String k = key.toLowerCase();
        if (k.contains("setting") || k.contains("privacy") || k.contains("notification")) return 1;
        if (k.contains("profile") || k.contains("userbio") || k.contains("username")) return 2;
        if (k.contains("chat") || k.contains("message") || k.contains("group") || k.contains("channel")) return 0;
        return 3;
    }

    private static String valueOf(String key) {
        String v = LocaleController.getString(key);
        return v == null ? "" : v;
    }

    private void loadKeys() {
        keys.clear();
        for (Field f : R.string.class.getFields()) {
            String key = f.getName();
            if (folder == CHANGED ? LocaleController.getOverride(key) != null : folderOf(key) == folder) {
                keys.add(key);
            }
        }
        Collections.sort(keys);
    }

    private void filter() {
        shown.clear();
        for (String key : keys) {
            if (query.isEmpty() || key.toLowerCase().contains(query) || valueOf(key).toLowerCase().contains(query)) {
                shown.add(key);
            }
        }
        if (adapter != null) adapter.notifyDataSetChanged();
    }

    @Override
    public View createView(Context context) {
        actionBar.setBackButtonImage(R.drawable.ic_ab_back);
        actionBar.setTitle(folder < 0 ? "Редактор строк" : FOLDERS[folder]);
        actionBar.setActionBarMenuOnItemClick(new ActionBar.ActionBarMenuOnItemClick() {
            @Override
            public void onItemClick(int id) {
                if (id == -1) finishFragment();
            }
        });

        if (folder >= 0) {
            actionBar.createMenu().addItem(0, R.drawable.outline_header_search).setIsSearchField(true)
                    .setActionBarMenuItemSearchListener(new ActionBarMenuItem.ActionBarMenuItemSearchListener() {
                        @Override
                        public void onTextChanged(EditText editText) {
                            query = editText.getText().toString().toLowerCase();
                            filter();
                        }

                        @Override
                        public void onSearchCollapse() {
                            query = "";
                            filter();
                        }
                    });
            loadKeys();
            filter();
        }

        FrameLayout frame = new FrameLayout(context);
        frame.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundGray));
        fragmentView = frame;

        RecyclerListView list = new RecyclerListView(context);
        list.setLayoutManager(new LinearLayoutManager(context));
        adapter = new RecyclerListView.SelectionAdapter() {
            @Override
            public boolean isEnabled(RecyclerView.ViewHolder holder) {
                return true;
            }

            @Override
            public int getItemCount() {
                return folder < 0 ? FOLDERS.length : shown.size();
            }

            @Override
            public RecyclerView.ViewHolder onCreateViewHolder(ViewGroup parent, int viewType) {
                TextDetailSettingsCell cell = new TextDetailSettingsCell(parent.getContext());
                cell.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));
                cell.setLayoutParams(new RecyclerView.LayoutParams(RecyclerView.LayoutParams.MATCH_PARENT, RecyclerView.LayoutParams.WRAP_CONTENT));
                return new RecyclerListView.Holder(cell);
            }

            @Override
            public void onBindViewHolder(RecyclerView.ViewHolder holder, int position) {
                TextDetailSettingsCell cell = (TextDetailSettingsCell) holder.itemView;
                if (folder < 0) {
                    cell.setTextAndValue(FOLDERS[position], "Открыть папку", true);
                } else {
                    String key = shown.get(position);
                    cell.setTextAndValue(valueOf(key), key, true);
                }
            }
        };
        list.setAdapter(adapter);
        list.setOnItemClickListener((view, position) -> {
            if (folder < 0) {
                presentFragment(new StringEditorActivity(position));
            } else {
                edit(shown.get(position));
            }
        });
        frame.addView(list, LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, LayoutHelper.MATCH_PARENT));
        return fragmentView;
    }

    private static List<String> placeholders(String s) {
        ArrayList<String> result = new ArrayList<>();
        Matcher m = Pattern.compile("%(\\d+\\$)?[-#+ 0,(]*\\d*(\\.\\d+)?[a-zA-Z%]").matcher(s);
        while (m.find()) result.add(m.group());
        Collections.sort(result);
        return result;
    }

    private void edit(String key) {
        Context context = getParentActivity();
        if (context == null) return;
        String current = valueOf(key);
        EditText input = new EditText(context);
        input.setText(current);
        input.setTextColor(Theme.getColor(Theme.key_dialogTextBlack));

        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle(key);
        builder.setView(input);
        builder.setPositiveButton("Сохранить", (d, w) -> {
            String value = input.getText().toString();
            if (!placeholders(value).equals(placeholders(current))) {
                Toast.makeText(context, "Не сохранено: метки вида %s и %1$d должны остаться", Toast.LENGTH_LONG).show();
                return;
            }
            apply(key, value);
        });
        builder.setNeutralButton("Сбросить", (d, w) -> apply(key, null));
        builder.setNegativeButton("Отмена", null);
        showDialog(builder.create());
    }

    private void apply(String key, String value) {
        LocaleController.setOverride(key, value);
        if (folder == CHANGED) loadKeys();
        filter();
        NotificationCenter.getGlobalInstance().postNotificationName(NotificationCenter.reloadInterface);
        if (parentLayout != null) parentLayout.rebuildAllFragmentViews(false, false);
    }
}
'''

lc = read(LC)
if "getStringOriginal" in lc:
    sys.exit("Патч уже применён")
lc = replace(lc, "    private String getStringV2(String key, @StringRes int stringRes, String fallback) {\n", HOOK, LC)

ls = read(LS)
anchor = "        searchItem = menu.addItem(0, R.drawable.outline_header_search)"
ls = replace(ls, anchor, "        menu.addItem(1, R.drawable.msg_edit);\n" + anchor, LS)
back = "                if (id == -1) {\n                    finishFragment();\n                }\n"
ls = replace(ls, back, back.rstrip("\n") + " else if (id == 1) {\n                    presentFragment(new StringEditorActivity());\n                }\n", LS)

# пишем только когда все места найдены
for path, text in ((LC, lc), (LS, ls), (SE, ACTIVITY)):
    io.open(path, "w", encoding="utf-8").write(text)
print("Готово")
