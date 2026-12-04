#!/usr/bin/env python3
"""Виды заметок в профиле: обычная, чеклист, ссылка, напоминание, скрытая.
- создаёт Components/notes/NoteStyle.java
- правит ProfileActivity.java (4 точечные правки, всё или ничего)
Запускать из корня репозитория. Повторный запуск безопасен."""
import os
import re
import sys

ROOT = os.getcwd()

NOTE_STYLE = r'''package org.telegram.ui.Components.notes;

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
'''

DIALOG_METHOD = '''private void showNoteTypeDialog(final int position) {
        if (getContext() == null) return;
        final NoteStyle.Type[] all = NoteStyle.Type.values();
        final CharSequence[] titles = new CharSequence[all.length];
        for (int i = 0; i < all.length; i++) titles[i] = all[i].title;
        showDialog(new AlertDialog.Builder(getContext(), getResourceProvider())
                .setTitle("Вид заметки")
                .setItems(titles, (di, which) -> {
                    final NoteStyle.Type type = all[which];
                    NoteStyle.setType(getContext(), userId, type);
                    if (type == NoteStyle.Type.REMINDER) {
                        NoteStyle.pickReminder(getContext(), userId, () -> listAdapter.notifyItemChanged(position));
                    } else {
                        listAdapter.notifyItemChanged(position);
                    }
                })
                .create());
    }

    private boolean editNotes(View view, int position) {'''

BINDING_RE = re.compile(
    r"CharSequence text;\s*"
    r"if \(!UserConfig\.getInstance\(currentAccount\)\.isPremium\(\)\) \{\s*"
    r"text = MessageObject\.formatTextWithEntities\(MessageObject\.removeLinks\(note\)\);\s*"
    r"\} else \{\s*"
    r"text = MessageObject\.formatTextWithEntities\(note\);\s*"
    r"if \(!\(text instanceof SpannableStringBuilder\)\) \{\s*"
    r"text = new SpannableStringBuilder\(text\);\s*"
    r"\}\s*"
    r"AndroidUtilities\.addLinksSafe\(\(SpannableStringBuilder\) text, Linkify\.WEB_URLS, false, false\);\s*"
    r"\}"
)
BINDING_NEW = "CharSequence text = NoteStyle.format(getContext(), userId, note, UserConfig.getInstance(currentAccount).isPremium());"

IMPORT_A = "import org.telegram.messenger.AndroidUtilities;"
IMPORT_NEW = IMPORT_A + "\nimport org.telegram.ui.Components.notes.NoteStyle;"
MENU_A = "o.addIf(userInfo != null, R.drawable.msg_copy, getString(R.string.Copy), () -> {"
MENU_NEW = 'o.add(R.drawable.msg_edit, "Вид заметки", () -> showNoteTypeDialog(position));\n        ' + MENU_A
METHOD_A = "private boolean editNotes(View view, int position) {"


def find(name):
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in {".git", "build", ".gradle"}]
        if name in files:
            return os.path.join(d, name)
    return None


pa = find("ProfileActivity.java")
if not pa:
    sys.exit("ERROR: ProfileActivity.java не найден")

with open(pa, "r", encoding="utf-8", newline="") as f:
    text = f.read()
crlf = "\r\n" in text
if crlf:
    text = text.replace("\r\n", "\n")

if "NoteStyle.format(" in text:
    sys.exit("already patched")

problems = []
for label, n in [
    ("import AndroidUtilities", text.count(IMPORT_A)),
    ("блок заметки в onBindViewHolder", len(BINDING_RE.findall(text))),
    ("меню editNotes (Copy)", text.count(MENU_A)),
    ("метод editNotes", text.count(METHOD_A)),
]:
    if n != 1:
        problems.append("%s: найдено %d раз (нужно 1)" % (label, n))
if problems:
    sys.exit("ERROR, ProfileActivity не изменён:\n" + "\n".join(problems))

text = text.replace(IMPORT_A, IMPORT_NEW, 1)
text = BINDING_RE.sub(lambda m: BINDING_NEW, text, count=1)
text = text.replace(MENU_A, MENU_NEW, 1)
text = text.replace(METHOD_A, DIALOG_METHOD, 1)

if crlf:
    text = text.replace("\n", "\r\n")
with open(pa, "w", encoding="utf-8", newline="") as f:
    f.write(text)
print("patched:", os.path.relpath(pa, ROOT))

target_dir = os.path.join(os.path.dirname(pa), "Components", "notes")
os.makedirs(target_dir, exist_ok=True)
p = os.path.join(target_dir, "NoteStyle.java")
with open(p, "w", encoding="utf-8", newline="") as f:
    f.write(NOTE_STYLE)
print("written:", os.path.relpath(p, ROOT))
