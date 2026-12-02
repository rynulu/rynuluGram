#!/usr/bin/env python3
"""Tab bar gestures + "Focus" mode.

 * double tap on "Chats": scroll to the first unread chat (or to the top)
 * long tap on "Settings": quick actions (Focus, energy saving) on top of the usual menu
 * Focus: only pinned chats, Saved Messages and chosen chats stay in the list,
   notifications of the others are silenced, schedule, short summary on exit
 * settings in Settings > Chats
Run from the repository root. Safe to run twice.
"""
import os
import sys

ROOT = os.getcwd()
SKIP_DIRS = {".git", "build", ".gradle", "node_modules"}


def find_files(name, parent=None):
    hits = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        if name in files and (parent is None or os.path.basename(d) == parent):
            hits.append(os.path.join(d, name))
    return hits


def find_one(name, parent=None, must_contain=None):
    hits = find_files(name, parent)
    if must_contain:
        hits = [h for h in hits if must_contain in h.replace(os.sep, "/")]
    if len(hits) != 1:
        sys.exit("ERROR: expected exactly one %s, found %d: %s" % (name, len(hits), hits))
    return hits[0]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def patch(path, marker, edits):
    text = read(path)
    if marker in text:
        print("skip (already patched): " + os.path.relpath(path, ROOT))
        return
    crlf = "\r\n" in text
    if crlf:
        text = text.replace("\r\n", "\n")
    for anchor, repl in edits:
        if callable(anchor):
            anchor, repl = anchor(text), repl
        n = text.count(anchor)
        if n != 1:
            sys.exit("ERROR: anchor found %d times (need 1) in %s:\n%s" % (n, path, anchor))
        text = text.replace(anchor, repl, 1)
    if crlf:
        text = text.replace("\n", "\r\n")
    write(path, text)
    print("patched: " + os.path.relpath(path, ROOT))


def first_present(*anchors):
    """The first anchor that exists in the text (the patch may come after other ones)."""
    def pick(text):
        for a in anchors:
            if text.count(a) == 1:
                return a
        sys.exit("ERROR: none of the anchors found:\n" + "\n".join(anchors))
    return pick


FOCUS_JAVA = r'''package com.exteragram.messenger.focus;

import android.os.Handler;
import android.os.Looper;

import com.exteragram.messenger.ExteraConfig;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.DialogObject;
import org.telegram.messenger.LocaleController;
import org.telegram.messenger.MessagesController;
import org.telegram.messenger.NotificationCenter;
import org.telegram.messenger.R;
import org.telegram.messenger.UserConfig;
import org.telegram.messenger.UserObject;
import org.telegram.tgnet.TLRPC;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.Set;

/**
 * "Focus" mode: only pinned chats, Saved Messages and the chats picked by the user stay in the list,
 * notifications of all the other chats are silenced. Can be switched on by hand or by a daily schedule.
 */
public final class FocusMode {

    private static final IdentityHashMap<ArrayList<TLRPC.Dialog>, ArrayList<TLRPC.Dialog>> filtered = new IdentityHashMap<>();
    private static final HashMap<String, Integer> baseline = new HashMap<>();
    private static final Handler handler = new Handler(Looper.getMainLooper());
    private static boolean tickerStarted;
    private static boolean lastActive;

    private FocusMode() {
    }

    // ---- state

    public static boolean isFeatureEnabled() {
        return ExteraConfig.getFocusModeEnabled();
    }

    public static boolean isScheduledNow() {
        if (!ExteraConfig.getFocusScheduleEnabled()) {
            return false;
        }
        final int start = ExteraConfig.getFocusScheduleStart();
        final int end = ExteraConfig.getFocusScheduleEnd();
        if (start == end) {
            return false;
        }
        final Calendar c = Calendar.getInstance();
        final int now = c.get(Calendar.HOUR_OF_DAY) * 60 + c.get(Calendar.MINUTE);
        return start < end ? (now >= start && now < end) : (now >= start || now < end);
    }

    public static boolean isActive() {
        if (!isFeatureEnabled()) {
            return false;
        }
        if (ExteraConfig.getFocusManual()) {
            return true;
        }
        return isScheduledNow() && System.currentTimeMillis() >= ExteraConfig.getFocusSnoozeUntil();
    }

    public static void enter(int account) {
        ExteraConfig.setFocusManual(true);
        ExteraConfig.setFocusSnoozeUntil(0L);
        captureBaseline(account);
        lastActive = true;
        notifyChanged();
    }

    /** @return a short summary of what was missed in the hidden chats, or null if nothing */
    public static String exit(int account) {
        final String summary = buildSummary(account);
        ExteraConfig.setFocusManual(false);
        ExteraConfig.setFocusSnoozeUntil(isScheduledNow() ? nextScheduleEnd() : 0L);
        baseline.clear();
        lastActive = false;
        notifyChanged();
        return summary;
    }

    private static long nextScheduleEnd() {
        final int end = ExteraConfig.getFocusScheduleEnd();
        final Calendar c = Calendar.getInstance();
        c.set(Calendar.HOUR_OF_DAY, end / 60);
        c.set(Calendar.MINUTE, end % 60);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
        if (c.getTimeInMillis() <= System.currentTimeMillis()) {
            c.add(Calendar.DAY_OF_YEAR, 1);
        }
        return c.getTimeInMillis();
    }

    // ---- which chats stay

    public static boolean isKept(int account, long dialogId) {
        if (dialogId == UserConfig.getInstance(account).getClientUserId()) {
            return true;
        }
        final Set<String> chosen = ExteraConfig.getFocusKeptDialogs();
        return chosen != null && chosen.contains(Long.toString(dialogId));
    }

    private static boolean isKept(int account, TLRPC.Dialog dialog) {
        return dialog.pinned || isKept(account, dialog.id);
    }

    public static void setKept(long dialogId, boolean kept) {
        final java.util.HashSet<String> set = new java.util.HashSet<>(ExteraConfig.getFocusKeptDialogs());
        if (kept) {
            set.add(Long.toString(dialogId));
        } else {
            set.remove(Long.toString(dialogId));
        }
        ExteraConfig.setFocusKeptDialogs(set);
        notifyChanged();
    }

    /** For the notifications: true while Focus is on and the chat is not one of the kept ones. */
    public static boolean isSilenced(int account, long dialogId) {
        try {
            if (!isActive() || isKept(account, dialogId)) {
                return false;
            }
            final TLRPC.Dialog dialog = MessagesController.getInstance(account).dialogs_dict.get(dialogId);
            return dialog == null || !dialog.pinned;
        } catch (Throwable ignore) {
            return false;
        }
    }

    /** The chat list with the hidden chats taken out. The same list object is reused for the same source. */
    public static ArrayList<TLRPC.Dialog> filter(int account, ArrayList<TLRPC.Dialog> source) {
        ArrayList<TLRPC.Dialog> out = filtered.get(source);
        if (out == null) {
            if (filtered.size() > 16) {
                filtered.clear();
            }
            out = new ArrayList<>();
            filtered.put(source, out);
        }
        out.clear();
        for (int i = 0, n = source.size(); i < n; i++) {
            final TLRPC.Dialog dialog = source.get(i);
            if (dialog == null || isKept(account, dialog)) {
                out.add(dialog);
            }
        }
        return out;
    }

    // ---- summary of the missed

    private static String key(int account, long dialogId) {
        return account + "_" + dialogId;
    }

    private static void captureBaseline(int account) {
        baseline.clear();
        final ArrayList<TLRPC.Dialog> dialogs = MessagesController.getInstance(account).getDialogs(0);
        for (int i = 0; i < dialogs.size(); i++) {
            final TLRPC.Dialog d = dialogs.get(i);
            if (d != null && !isKept(account, d)) {
                baseline.put(key(account, d.id), d.unread_count);
            }
        }
    }

    private static String title(int account, long dialogId) {
        final MessagesController mc = MessagesController.getInstance(account);
        if (DialogObject.isUserDialog(dialogId)) {
            final TLRPC.User user = mc.getUser(dialogId);
            return user == null ? "" : UserObject.getUserName(user);
        }
        final TLRPC.Chat chat = mc.getChat(-dialogId);
        return chat == null || chat.title == null ? "" : chat.title;
    }

    private static String buildSummary(int account) {
        final ArrayList<TLRPC.Dialog> dialogs = MessagesController.getInstance(account).getDialogs(0);
        int total = 0;
        int chats = 0;
        final ArrayList<String> names = new ArrayList<>();
        final ArrayList<Integer> counts = new ArrayList<>();
        for (int i = 0; i < dialogs.size(); i++) {
            final TLRPC.Dialog d = dialogs.get(i);
            if (d == null || isKept(account, d)) {
                continue;
            }
            final Integer was = baseline.get(key(account, d.id));
            final int delta = d.unread_count - (was == null ? 0 : was);
            if (delta <= 0) {
                continue;
            }
            total += delta;
            chats++;
            final String name = title(account, d.id);
            int at = counts.size();
            while (at > 0 && counts.get(at - 1) < delta) {
                at--;
            }
            names.add(at, name);
            counts.add(at, delta);
        }
        if (total == 0) {
            return null;
        }
        final StringBuilder sb = new StringBuilder(LocaleController.formatString(R.string.FocusSummary, total, chats));
        final int shown = Math.min(3, names.size());
        if (shown > 0) {
            sb.append('\n');
            for (int i = 0; i < shown; i++) {
                if (i > 0) {
                    sb.append(", ");
                }
                sb.append(names.get(i));
            }
            if (chats > shown) {
                sb.append(' ').append(LocaleController.formatString(R.string.FocusSummaryMore, chats - shown));
            }
        }
        return sb.toString();
    }

    // ---- refreshing the UI

    /** Makes every chat list rebuild itself. */
    public static void notifyChanged() {
        AndroidUtilities.runOnUIThread(() -> {
            for (int a = 0; a < UserConfig.MAX_ACCOUNT_COUNT; a++) {
                if (UserConfig.getInstance(a).isClientActivated()) {
                    NotificationCenter.getInstance(a).postNotificationName(NotificationCenter.dialogsNeedReload);
                }
            }
        });
    }

    private static final Runnable ticker = new Runnable() {
        @Override
        public void run() {
            final boolean active = isActive();
            if (active != lastActive) {
                lastActive = active;
                if (active) {
                    for (int a = 0; a < UserConfig.MAX_ACCOUNT_COUNT; a++) {
                        if (UserConfig.getInstance(a).isClientActivated()) {
                            captureBaseline(a);
                        }
                    }
                }
                notifyChanged();
            }
            handler.postDelayed(this, 30_000L);
        }
    };

    /** Checks the schedule every 30 seconds while the app is alive. */
    public static void startTicker() {
        if (tickerStarted) {
            return;
        }
        tickerStarted = true;
        lastActive = isActive();
        handler.postDelayed(ticker, 30_000L);
    }
}
'''

STRINGS_EN = """    <string name="TabsGesturesHeader">Tab bar gestures</string>
    <string name="TabsDoubleTapChats">Double tap on Chats</string>
    <string name="TabsDoubleTapAction">Double tap action</string>
    <string name="TabsDoubleTapUnread">To the first unread chat</string>
    <string name="TabsDoubleTapTop">To the very top</string>
    <string name="TabsLongTapSettings">Long tap on Settings</string>
    <string name="TabsLongTapInfo">Quick actions: Focus mode and energy saving.</string>
    <string name="FocusModeTitle">Focus mode</string>
    <string name="FocusModeInfo">Hides all chats except pinned, Saved Messages and chosen ones, and silences them.</string>
    <string name="FocusSchedule">Focus schedule</string>
    <string name="FocusScheduleStart">Turn on at</string>
    <string name="FocusScheduleEnd">Turn off at</string>
    <string name="FocusEnter">Turn on Focus</string>
    <string name="FocusExit">Turn off Focus</string>
    <string name="FocusOn">Focus is on: only pinned chats are shown</string>
    <string name="FocusOff">Focus is off, nothing was missed</string>
    <string name="FocusSummary">While in Focus: %1$d new messages in %2$d chats</string>
    <string name="FocusSummaryMore">and %1$d more</string>
    <string name="EnergySavingQuick">Energy saving</string>
"""

STRINGS_RU = """    <string name="TabsGesturesHeader">Жесты на нижней панели</string>
    <string name="TabsDoubleTapChats">Двойной тап по «Чаты»</string>
    <string name="TabsDoubleTapAction">Действие двойного тапа</string>
    <string name="TabsDoubleTapUnread">К первому непрочитанному чату</string>
    <string name="TabsDoubleTapTop">В самый верх</string>
    <string name="TabsLongTapSettings">Долгий тап по «Настройки»</string>
    <string name="TabsLongTapInfo">Быстрые действия: режим «Фокус» и экономия.</string>
    <string name="FocusModeTitle">Режим «Фокус»</string>
    <string name="FocusModeInfo">Скрывает все чаты, кроме закреплённых, «Избранного» и выбранных, и отключает их уведомления.</string>
    <string name="FocusSchedule">Расписание «Фокуса»</string>
    <string name="FocusScheduleStart">Включать в</string>
    <string name="FocusScheduleEnd">Выключать в</string>
    <string name="FocusEnter">Включить «Фокус»</string>
    <string name="FocusExit">Выключить «Фокус»</string>
    <string name="FocusOn">«Фокус» включён: видны только закреплённые чаты</string>
    <string name="FocusOff">«Фокус» выключен, ничего не пропущено</string>
    <string name="FocusSummary">Пока вы были в «Фокусе»: %1$d новых сообщений в %2$d чатах</string>
    <string name="FocusSummaryMore">и ещё %1$d</string>
    <string name="EnergySavingQuick">Режим экономии</string>
"""


def main():
    config = find_one("ExteraConfig.kt")
    chats = find_one("ChatsPreferencesActivity.kt")
    tabs = find_one("MainTabsActivity.java")
    dialogs = find_one("DialogsActivity.java")
    notif = find_one("NotificationsController.java")
    xml_en = find_one("extera.xml", parent="values", must_contain="src/main/res/")
    xml_ru = find_one("extera.xml", parent="values-ru", must_contain="src/main/res/")

    focus_dir = os.path.join(os.path.dirname(config), "focus")
    os.makedirs(focus_dir, exist_ok=True)
    focus_path = os.path.join(focus_dir, "FocusMode.java")
    write(focus_path, FOCUS_JAVA)
    print("written: " + os.path.relpath(focus_path, ROOT))

    # ---- config
    patch(config, "tabsDoubleTapChats", [
        ("var stickerTimeMode by EnumPref(StickerTimeMode.DEFAULT)",
         "var stickerTimeMode by EnumPref(StickerTimeMode.DEFAULT)\n"
         "var tabsDoubleTapChats by BooleanPref(true)\n"
         "var tabsDoubleTapAction by IntegerPref(0)\n"
         "var tabsLongTapSettings by BooleanPref(true)\n"
         "var focusModeEnabled by BooleanPref(true)\n"
         "var focusManual by BooleanPref(false)\n"
         "var focusScheduleEnabled by BooleanPref(false)\n"
         "var focusScheduleStart by IntegerPref(540)\n"
         "var focusScheduleEnd by IntegerPref(1080)\n"
         "var focusSnoozeUntil by LongPref(0L)\n"
         "var focusKeptDialogs by StringSetPref(emptySet())"),
    ])

    # ---- bottom bar
    patch(tabs, "handleChatsDoubleTap", [
        ("import com.exteragram.messenger.ExteraConfig;",
         "import com.exteragram.messenger.ExteraConfig;\nimport com.exteragram.messenger.focus.FocusMode;"),
        ("        tabsView = new MainTabsLayout(context, resourceProvider);",
         "        FocusMode.startTicker();\n        tabsView = new MainTabsLayout(context, resourceProvider);"),
        ("                int position = indexToPosition(index);\n                if (viewPager.getCurrentPosition() == position) {",
         "                if (index == INDEX_CHATS && handleChatsDoubleTap()) {\n                    return;\n                }\n\n"
         "                int position = indexToPosition(index);\n                if (viewPager.getCurrentPosition() == position) {"),
        ("    @SuppressLint(\"ClickableViewAccessibility\")\n    private void openSettingsTabOptions(View v) {",
         "    private long lastChatsTapTime;\n\n"
         "    /** Double tap on \"Chats\": scroll to the first unread chat or to the top (see the tab bar gestures settings). */\n"
         "    private boolean handleChatsDoubleTap() {\n"
         "        final long now = android.os.SystemClock.uptimeMillis();\n"
         "        final boolean isDouble = now - lastChatsTapTime < 320;\n"
         "        lastChatsTapTime = now;\n"
         "        if (!isDouble || !ExteraConfig.getTabsDoubleTapChats()) {\n"
         "            return false;\n"
         "        }\n"
         "        lastChatsTapTime = 0;\n"
         "        final DialogsActivity dialogs = getDialogsActivity();\n"
         "        if (dialogs == null || viewPager.getCurrentPosition() != indexToPosition(INDEX_CHATS)) {\n"
         "            return false;\n"
         "        }\n"
         "        if (ExteraConfig.getTabsDoubleTapAction() == 1) {\n"
         "            dialogs.scrollToTop(true, true);\n"
         "        } else {\n"
         "            dialogs.scrollToFirstUnread(true);\n"
         "        }\n"
         "        return true;\n"
         "    }\n\n"
         "    private void toggleFocusMode() {\n"
         "        if (FocusMode.isActive()) {\n"
         "            final String summary = FocusMode.exit(currentAccount);\n"
         "            BulletinFactory.of(this).createSimpleBulletin(R.raw.info, summary != null ? summary : getString(R.string.FocusOff)).show();\n"
         "        } else {\n"
         "            FocusMode.enter(currentAccount);\n"
         "            BulletinFactory.of(this).createSimpleBulletin(R.raw.info, getString(R.string.FocusOn)).show();\n"
         "        }\n"
         "    }\n\n"
         "    @SuppressLint(\"ClickableViewAccessibility\")\n    private void openSettingsTabOptions(View v) {"),
        ("        io.addGap();\n\n        MainMenuHelper.addConfiguredItemOptions(io, mainMenuContext, id ->",
         "        if (ExteraConfig.getTabsLongTapSettings()) {\n"
         "            if (FocusMode.isFeatureEnabled()) {\n"
         "                final boolean focusOn = FocusMode.isActive();\n"
         "                io.add(focusOn ? R.drawable.msg_unmute : R.drawable.msg_mute,\n"
         "                        getString(focusOn ? R.string.FocusExit : R.string.FocusEnter),\n"
         "                        () -> toggleFocusMode());\n"
         "            }\n"
         "            io.add(R.drawable.msg_settings, getString(R.string.EnergySavingQuick),\n"
         "                    () -> presentFragment(new LiteModeSettingsActivity()));\n"
         "        }\n"
         "        io.addGap();\n\n        MainMenuHelper.addConfiguredItemOptions(io, mainMenuContext, id ->"),
    ])

    # ---- chat list
    patch(dialogs, "FocusMode", [
        ("import org.telegram.messenger.AccountInstance;",
         "import com.exteragram.messenger.focus.FocusMode;\nimport org.telegram.messenger.AccountInstance;"),
        ("    @NonNull\n    public ArrayList<TLRPC.Dialog> getDialogsArray(int currentAccount, int dialogsType, int folderId, boolean frozen) {\n"
         "        if (frozen && frozenDialogsList != null) {\n            return frozenDialogsList;\n        }",
         "    @NonNull\n    public ArrayList<TLRPC.Dialog> getDialogsArray(int currentAccount, int dialogsType, int folderId, boolean frozen) {\n"
         "        if (frozen && frozenDialogsList != null) {\n            return frozenDialogsList;\n        }\n"
         "        final ArrayList<TLRPC.Dialog> dialogs = getDialogsArrayInternal(currentAccount, dialogsType, folderId, frozen);\n"
         "        // Focus mode: only pinned, Saved Messages and the chosen chats stay in the main list\n"
         "        if (!onlySelect && initialDialogsType == DIALOGS_TYPE_DEFAULT && folderId == 0 && communityId == 0\n"
         "                && (dialogsType == DIALOGS_TYPE_DEFAULT || dialogsType == 7 || dialogsType == 8) && FocusMode.isActive()) {\n"
         "            return FocusMode.filter(currentAccount, dialogs);\n"
         "        }\n"
         "        return dialogs;\n"
         "    }\n\n"
         "    @NonNull\n    private ArrayList<TLRPC.Dialog> getDialogsArrayInternal(int currentAccount, int dialogsType, int folderId, boolean frozen) {\n"
         "        if (frozen && frozenDialogsList != null) {\n            return frozenDialogsList;\n        }"),
        ("    public void scrollToTop(boolean animated, boolean expandStories) {",
         "    /** Tab bar gesture: scroll to the first chat with unread messages (muted ones only if there is nothing else). */\n"
         "    public void scrollToFirstUnread(boolean animated) {\n"
         "        if (viewPages == null || viewPages[0] == null || viewPages[0].dialogsAdapter == null || viewPages[0].layoutManager == null) {\n"
         "            return;\n"
         "        }\n"
         "        if (rightSlidingDialogContainer != null && rightSlidingDialogContainer.hasFragment()) {\n"
         "            return;\n"
         "        }\n"
         "        final DialogsAdapter adapter = viewPages[0].dialogsAdapter;\n"
         "        final int count = adapter.getItemCount();\n"
         "        int target = -1;\n"
         "        int mutedTarget = -1;\n"
         "        for (int i = 0; i < count; i++) {\n"
         "            final Object item = adapter.getItem(i);\n"
         "            if (!(item instanceof TLRPC.Dialog)) {\n"
         "                continue;\n"
         "            }\n"
         "            final TLRPC.Dialog d = (TLRPC.Dialog) item;\n"
         "            if (d.unread_count > 0 || d.unread_mark) {\n"
         "                if (!getMessagesController().isDialogMuted(d.id, 0)) {\n"
         "                    target = i;\n"
         "                    break;\n"
         "                } else if (mutedTarget < 0) {\n"
         "                    mutedTarget = i;\n"
         "                }\n"
         "            }\n"
         "        }\n"
         "        if (target < 0) {\n"
         "            target = mutedTarget;\n"
         "        }\n"
         "        if (target < 0) {\n"
         "            scrollToTop(animated, true);\n"
         "            return;\n"
         "        }\n"
         "        final int first = viewPages[0].layoutManager.findFirstVisibleItemPosition();\n"
         "        viewPages[0].scrollHelper.setScrollDirection(target < first\n"
         "                ? RecyclerAnimationScrollHelper.SCROLL_DIRECTION_UP\n"
         "                : RecyclerAnimationScrollHelper.SCROLL_DIRECTION_DOWN);\n"
         "        viewPages[0].scrollHelper.scrollToPosition(target, 0, false, animated);\n"
         "        resetScroll();\n"
         "    }\n\n"
         "    public void scrollToTop(boolean animated, boolean expandStories) {"),
    ])

    # ---- notifications
    patch(notif, "FocusMode", [
        ("    private int getNotifyOverride(SharedPreferences preferences, long dialog_id, long topicId) {",
         "    private int getNotifyOverride(SharedPreferences preferences, long dialog_id, long topicId) {\n"
         "        if (com.exteragram.messenger.focus.FocusMode.isSilenced(currentAccount, dialog_id)) {\n"
         "            return 2;\n"
         "        }"),
    ])

    # ---- settings screen: Settings > Chats
    text = read(chats)
    if "TABS_DOUBLE_TAP" not in text:
        enum_anchor = first_present("MOTION_BLUR_STRENGTH;", "TEXT_BLUR;", "SHOW_FORWARDS_COUNT;")(text)
        row_anchor = first_present(
            'value = motionBlurOptions[motionBlurStrength.coerceIn(0, 2)], linkAlias = "motionBlurStrength"))',
            'value = textBlurOptions[textBlurStyle.ordinal], linkAlias = "textBlur"))',
            "items.add(UItem.asCustom(ChatsItem.MESSAGES_PREVIEW.id, messagesPreviewCell))")(text)
        click_anchor = first_present(
            "                    motionBlurStrength = i\n                }",
            "ChatsItem.TEXT_BLUR -> showTextBlurSheet()",
            "ChatsItem.SPEECH_RECOGNITION_LANGUAGE -> handleSpeechRecognitionLanguageClick(item)")(text)
        click_new = (
            "ChatsItem.TABS_DOUBLE_TAP -> toggleBooleanSettingAndRefresh(item) { tabsDoubleTapChats = it }\n"
            "            ChatsItem.TABS_DOUBLE_TAP_ACTION ->\n"
            "                showListDialog(item, tabsActionOptions, getString(R.string.TabsDoubleTapAction), tabsDoubleTapAction.coerceIn(0, 1)) { i ->\n"
            "                    tabsDoubleTapAction = i\n"
            "                }\n"
            "            ChatsItem.TABS_LONG_TAP -> toggleBooleanSettingAndRefresh(item) { tabsLongTapSettings = it }\n"
            "            ChatsItem.FOCUS_ENABLED -> toggleBooleanSettingAndRefresh(item) {\n"
            "                focusModeEnabled = it\n"
            "                FocusMode.notifyChanged()\n"
            "            }\n"
            "            ChatsItem.FOCUS_SCHEDULE -> toggleBooleanSettingAndRefresh(item) {\n"
            "                focusScheduleEnabled = it\n"
            "                FocusMode.notifyChanged()\n"
            "            }\n"
            "            ChatsItem.FOCUS_SCHEDULE_START -> pickFocusTime(true)\n"
            "            ChatsItem.FOCUS_SCHEDULE_END -> pickFocusTime(false)\n"
            "            ")
        if click_anchor.startswith("                    motionBlurStrength"):
            # insert a new branch after the motion blur strength one
            click_repl = click_anchor + "\n            " + click_new.rstrip()
        elif click_anchor == "ChatsItem.TEXT_BLUR -> showTextBlurSheet()":
            click_repl = click_anchor + "\n            " + click_new.rstrip()
        else:
            click_repl = click_new + click_anchor
        patch(chats, "TABS_DOUBLE_TAP", [
            ("import org.telegram.ui.ActionBar.ActionBarMenuItem",
             "import com.exteragram.messenger.focus.FocusMode\nimport org.telegram.ui.ActionBar.ActionBarMenuItem"),
            (enum_anchor,
             enum_anchor[:-1] + ",\n        TABS_DOUBLE_TAP,\n        TABS_DOUBLE_TAP_ACTION,\n        TABS_LONG_TAP,\n"
             "        FOCUS_ENABLED,\n        FOCUS_SCHEDULE,\n        FOCUS_SCHEDULE_START,\n        FOCUS_SCHEDULE_END;"),
            ("private lateinit var recognitionLanguageOptions: Array<CharSequence>",
             "private lateinit var recognitionLanguageOptions: Array<CharSequence>\n"
             "    private lateinit var tabsActionOptions: Array<CharSequence>"),
            ("recognitionLanguageOptions = languageCodes.map {",
             "tabsActionOptions = arrayOf(\n"
             "            getString(R.string.TabsDoubleTapUnread),\n"
             "            getString(R.string.TabsDoubleTapTop)\n"
             "        )\n"
             "        recognitionLanguageOptions = languageCodes.map {"),
            (row_anchor,
             row_anchor + "\n"
             '        items.add(uCheck(ChatsItem.TABS_DOUBLE_TAP, getString(R.string.TabsDoubleTapChats), tabsDoubleTapChats, linkAlias = "tabsDoubleTapChats"))\n'
             '        items.add(uButton(ChatsItem.TABS_DOUBLE_TAP_ACTION, getString(R.string.TabsDoubleTapAction), value = tabsActionOptions[tabsDoubleTapAction.coerceIn(0, 1)], linkAlias = "tabsDoubleTapAction"))\n'
             '        items.add(uCheck(ChatsItem.TABS_LONG_TAP, getString(R.string.TabsLongTapSettings), tabsLongTapSettings, getString(R.string.TabsLongTapInfo), linkAlias = "tabsLongTapSettings"))\n'
             '        items.add(uCheck(ChatsItem.FOCUS_ENABLED, getString(R.string.FocusModeTitle), focusModeEnabled, getString(R.string.FocusModeInfo), linkAlias = "focusMode"))\n'
             '        items.add(uCheck(ChatsItem.FOCUS_SCHEDULE, getString(R.string.FocusSchedule), focusScheduleEnabled, linkAlias = "focusSchedule"))\n'
             '        items.add(uButton(ChatsItem.FOCUS_SCHEDULE_START, getString(R.string.FocusScheduleStart), value = formatFocusTime(focusScheduleStart), linkAlias = "focusScheduleStart"))\n'
             '        items.add(uButton(ChatsItem.FOCUS_SCHEDULE_END, getString(R.string.FocusScheduleEnd), value = formatFocusTime(focusScheduleEnd), linkAlias = "focusScheduleEnd"))'),
            (click_anchor, click_repl),
            ("private fun updateReplySettings() {",
             "private fun formatFocusTime(total: Int): CharSequence = String.format(\"%02d:%02d\", total / 60, total % 60)\n\n"
             "    private fun pickFocusTime(start: Boolean) {\n"
             "        val current = if (start) focusScheduleStart else focusScheduleEnd\n"
             "        android.app.TimePickerDialog(context, { _, hour, minute ->\n"
             "            val value = hour * 60 + minute\n"
             "            if (start) focusScheduleStart = value else focusScheduleEnd = value\n"
             "            FocusMode.notifyChanged()\n"
             "            listView.adapter.update(true)\n"
             "        }, current / 60, current % 60, true).show()\n"
             "    }\n\n"
             "    private fun updateReplySettings() {"),
        ])
    else:
        print("skip (already patched): " + os.path.relpath(chats, ROOT))

    patch(xml_en, "TabsGesturesHeader", [("</resources>", STRINGS_EN + "</resources>")])
    patch(xml_ru, "TabsGesturesHeader", [("</resources>", STRINGS_RU + "</resources>")])
    print("done")


if __name__ == "__main__":
    main()
