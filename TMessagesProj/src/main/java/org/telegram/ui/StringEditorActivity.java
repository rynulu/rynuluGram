package org.telegram.ui;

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
        askRestart();
    }

    private void askRestart() {
        Context context = getParentActivity();
        if (context == null) return;
        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle("Сохранено");
        builder.setMessage("Чтобы текст обновился на всех экранах, перезапусти приложение.");
        builder.setPositiveButton("Перезапустить", (d, w) -> {
            android.content.Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
            if (launch == null) return;
            context.startActivity(android.content.Intent.makeRestartActivityTask(launch.getComponent()));
            Runtime.getRuntime().exit(0);
        });
        builder.setNegativeButton("Позже", null);
        org.telegram.messenger.AndroidUtilities.runOnUIThread(() -> showDialog(builder.create()), 200);
    }
}
