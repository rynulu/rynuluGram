package org.telegram.ui.Components.notes;

import android.app.DatePickerDialog;
import android.app.TimePickerDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.StrikethroughSpan;
import android.text.util.Linkify;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.MessageObject;
import org.telegram.tgnet.TLRPC;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Date;
import java.util.Locale;

/** Вид отображения заметки профиля (хранится локально, по пользователю). */
public final class NoteStyle {

    public enum Type {
        TEXT("Обычная"),
        CHECKLIST("Чеклист"),
        LINK("Ссылка"),
        REMINDER("Напоминание"),
        PRIVATE("Скрытая");

        public final String title;

        Type(String title) {
            this.title = title;
        }
    }

    private NoteStyle() {
    }

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("exteragram_note_types", Context.MODE_PRIVATE);
    }

    public static Type getType(Context c, long userId) {
        try {
            return Type.valueOf(prefs(c).getString("type_" + userId, Type.TEXT.name()));
        } catch (Exception e) {
            return Type.TEXT;
        }
    }

    public static void setType(Context c, long userId, Type type) {
        prefs(c).edit().putString("type_" + userId, type.name()).apply();
    }

    public static long getRemindAt(Context c, long userId) {
        return prefs(c).getLong("remind_" + userId, 0);
    }

    public static void setRemindAt(Context c, long userId, long time) {
        prefs(c).edit().putLong("remind_" + userId, time).apply();
    }

    /** Выбор даты и времени для напоминания. */
    public static void pickReminder(final Context ctx, final long userId, final Runnable done) {
        final Calendar now = Calendar.getInstance();
        new DatePickerDialog(ctx, (dv, y, m, d) -> {
            new TimePickerDialog(ctx, (tv, h, min) -> {
                Calendar r = Calendar.getInstance();
                r.set(y, m, d, h, min, 0);
                setRemindAt(ctx, userId, r.getTimeInMillis());
                if (done != null) done.run();
            }, now.get(Calendar.HOUR_OF_DAY), now.get(Calendar.MINUTE), true).show();
        }, now.get(Calendar.YEAR), now.get(Calendar.MONTH), now.get(Calendar.DAY_OF_MONTH)).show();
    }

    /** Обычное отображение, как было в оригинале. */
    private static CharSequence plain(TLRPC.TL_textWithEntities note, boolean premium) {
        if (!premium) {
            return MessageObject.formatTextWithEntities(MessageObject.removeLinks(note));
        }
        return linkified(note);
    }

    private static CharSequence linkified(TLRPC.TL_textWithEntities note) {
        CharSequence text = MessageObject.formatTextWithEntities(note);
        if (!(text instanceof SpannableStringBuilder)) {
            text = new SpannableStringBuilder(text);
        }
        AndroidUtilities.addLinksSafe((SpannableStringBuilder) text, Linkify.WEB_URLS, false, false);
        return text;
    }

    public static CharSequence format(Context c, long userId, TLRPC.TL_textWithEntities note, boolean premium) {
        final Type type = getType(c, userId);
        final String raw = note != null && note.text != null ? note.text : "";
        switch (type) {
            case PRIVATE: {
                // весь текст заметки скрывается спойлером: работает ваш стиль размытия
                TLRPC.TL_textWithEntities copy = new TLRPC.TL_textWithEntities();
                copy.text = raw;
                copy.entities = new ArrayList<>();
                if (note != null && note.entities != null) {
                    copy.entities.addAll(note.entities);
                }
                TLRPC.TL_messageEntitySpoiler spoiler = new TLRPC.TL_messageEntitySpoiler();
                spoiler.offset = 0;
                spoiler.length = raw.length();
                copy.entities.add(spoiler);
                return MessageObject.formatTextWithEntities(copy);
            }
            case LINK:
                return linkified(note);
            case CHECKLIST: {
                SpannableStringBuilder sb = new SpannableStringBuilder();
                String[] lines = raw.split("\n", -1);
                for (int i = 0; i < lines.length; i++) {
                    String t = lines[i].trim();
                    boolean done = false;
                    String line = lines[i];
                    if (t.startsWith("[x] ") || t.startsWith("[X] ")) {
                        line = "☑ " + t.substring(4);
                        done = true;
                    } else if (t.startsWith("[ ] ")) {
                        line = "☐ " + t.substring(4);
                    } else if (t.startsWith("- ") || t.startsWith("* ")) {
                        line = "☐ " + t.substring(2);
                    }
                    int start = sb.length();
                    sb.append(line);
                    if (done) {
                        sb.setSpan(new StrikethroughSpan(), start, sb.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
                    }
                    if (i < lines.length - 1) sb.append('\n');
                }
                return sb;
            }
            case REMINDER: {
                long at = getRemindAt(c, userId);
                SpannableStringBuilder sb = new SpannableStringBuilder();
                if (at > 0) {
                    sb.append("⏰ ")
                            .append(new SimpleDateFormat("d MMM, HH:mm", Locale.getDefault()).format(new Date(at)))
                            .append("\n");
                }
                sb.append(plain(note, premium));
                return sb;
            }
            default:
                return plain(note, premium);
        }
    }
}
