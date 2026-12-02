package com.exteragram.messenger.focus;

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
