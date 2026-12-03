package org.telegram.ui.Components;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.MediaController;
import org.telegram.messenger.MessageObject;
import org.telegram.messenger.MessagesController;

public class ExpandableMiniPlayer extends FrameLayout {

    private LinearLayout expanded;
    private SeekBar seek;
    private TextView cur, total, title, author;
    private ImageView play;
    private boolean isExpanded, dragging;
    private long dismissedId;
    private MessageObject lastMsg;
    private int minH, maxH;
    private float downY, downH;
    private ValueAnimator anim;

    public ExpandableMiniPlayer(Context context) {
        super(context);
        if (!MessagesController.getGlobalMainSettings().getBoolean("exteraExpandablePlayer", true)) {
            setVisibility(GONE);
            return;
        }
        minH = dp(76);
        maxH = dp(240);
        setElevation(dp(8));

        LinearLayout root = new LinearLayout(context);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackground(round(0xFF1A1A1A, 20));
        root.setPadding(dp(12), dp(10), dp(12), dp(6));
        addView(root, new LayoutParams(-1, -2));

        LinearLayout row = new LinearLayout(context);
        row.setGravity(Gravity.CENTER_VERTICAL);
        root.addView(row, new LinearLayout.LayoutParams(-1, -2));

        View thumb = new View(context);
        thumb.setBackground(round(0xFF7C4DFF, 8));
        row.addView(thumb, new LinearLayout.LayoutParams(dp(40), dp(40)));

        LinearLayout col = new LinearLayout(context);
        col.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(0, -2, 1f);
        clp.leftMargin = dp(12);
        row.addView(col, clp);
        title = text("", 15, Color.WHITE);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        author = text("", 13, 0xFF888888);
        col.addView(title);
        col.addView(author);

        TextView close = text("×", 22, Color.WHITE);
        close.setGravity(Gravity.CENTER);
        close.setOnClickListener(v -> {
            if (lastMsg != null) {
                dismissedId = lastMsg.getId();
                call("pauseMessage", true);
            }
            setVisibility(GONE);
        });
        row.addView(close, new LinearLayout.LayoutParams(dp(28), dp(28)));

        expanded = new LinearLayout(context);
        expanded.setOrientation(LinearLayout.VERTICAL);
        expanded.setVisibility(GONE);
        LinearLayout.LayoutParams elp = new LinearLayout.LayoutParams(-1, -2);
        elp.topMargin = dp(10);
        root.addView(expanded, elp);

        seek = new SeekBar(context);
        seek.setMax(1000);
        expanded.addView(seek, new LinearLayout.LayoutParams(-1, dp(28)));

        LinearLayout times = new LinearLayout(context);
        cur = text("0:00", 12, Color.WHITE);
        total = text("0:00", 12, Color.WHITE);
        times.addView(cur, new LinearLayout.LayoutParams(0, -2, 1f));
        times.addView(total, new LinearLayout.LayoutParams(-2, -2));
        expanded.addView(times, new LinearLayout.LayoutParams(-1, -2));

        LinearLayout ctrl = new LinearLayout(context);
        ctrl.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams klp = new LinearLayout.LayoutParams(-1, -2);
        klp.topMargin = dp(8);
        expanded.addView(ctrl, klp);

        TextView repeat = text("↻", 20, 0xFFAAAAAA);
        repeat.setGravity(Gravity.CENTER);
        repeat.setOnClickListener(v -> {
            if (call("toggleRepeat", false)) return;
            try {
                Object mc = MediaController.getInstance();
                int mode = (Integer) mc.getClass().getMethod("getRepeatMode").invoke(mc);
                mc.getClass().getMethod("setRepeatMode", int.class).invoke(mc, mode >= 2 ? 0 : mode + 1);
            } catch (Throwable t) {
                toast();
            }
        });
        ctrl.addView(repeat, new LinearLayout.LayoutParams(dp(44), dp(44)));
        ctrl.addView(spacer());

        ImageView prev = icon(android.R.drawable.ic_media_previous);
        prev.setOnClickListener(v -> {
            if (!call("playPreviousMessage", false) && !call("playPrevious", false)) toast();
        });
        ctrl.addView(prev, new LinearLayout.LayoutParams(dp(52), dp(52)));

        play = icon(android.R.drawable.ic_media_play);
        play.setPadding(dp(14), dp(14), dp(14), dp(14));
        play.setOnClickListener(v -> {
            if (lastMsg == null) return;
            if (MediaController.getInstance().isPlayingMessage(lastMsg)) call("pauseMessage", true);
            else if (!call("resumeMessage", true)) call("playMessage", true);
        });
        LinearLayout.LayoutParams plp = new LinearLayout.LayoutParams(dp(60), dp(60));
        plp.leftMargin = plp.rightMargin = dp(14);
        ctrl.addView(play, plp);

        ImageView next = icon(android.R.drawable.ic_media_next);
        next.setOnClickListener(v -> {
            if (!call("playNextMessage", false) && !call("playNext", false)) toast();
        });
        ctrl.addView(next, new LinearLayout.LayoutParams(dp(52), dp(52)));
        ctrl.addView(spacer());

        TextView menu = text("⋮", 20, Color.WHITE);
        menu.setGravity(Gravity.CENTER);
        menu.setOnClickListener(v -> toast());
        ctrl.addView(menu, new LinearLayout.LayoutParams(dp(44), dp(44)));

        FrameLayout hwrap = new FrameLayout(context);
        View bar = new View(context);
        bar.setBackground(round(0x66FFFFFF, 2));
        FrameLayout.LayoutParams blp = new FrameLayout.LayoutParams(dp(36), dp(4));
        blp.gravity = Gravity.CENTER;
        hwrap.addView(bar, blp);
        LinearLayout.LayoutParams hlp = new LinearLayout.LayoutParams(dp(90), dp(18));
        hlp.gravity = Gravity.CENTER_HORIZONTAL;
        hlp.topMargin = dp(2);
        root.addView(hwrap, hlp);

        hwrap.setOnTouchListener((v, e) -> {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    if (anim != null) anim.cancel();
                    downY = e.getRawY();
                    downH = getHeight();
                    return true;
                case MotionEvent.ACTION_MOVE:
                    int h = (int) Math.max(minH, Math.min(maxH, downH + e.getRawY() - downY));
                    getLayoutParams().height = h;
                    requestLayout();
                    if (h > minH + dp(8)) expanded.setVisibility(VISIBLE);
                    return true;
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL:
                    float dy = e.getRawY() - downY;
                    if (Math.abs(dy) < dp(6)) setExpanded(!isExpanded);
                    else setExpanded(getHeight() > (minH + maxH) / 2);
                    return true;
            }
            return false;
        });

        seek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar s, int p, boolean user) {}
            public void onStartTrackingTouch(SeekBar s) { dragging = true; }
            public void onStopTrackingTouch(SeekBar s) {
                dragging = false;
                try { MediaController.getInstance().seekToProgress(lastMsg, s.getProgress() / 1000f); } catch (Throwable ignored) {}
            }
        });
    }

    public void setExpanded(boolean exp) {
        isExpanded = exp;
        int target = minH;
        if (exp) {
            expanded.setVisibility(VISIBLE);
            expanded.measure(MeasureSpec.makeMeasureSpec(getWidth() > 0 ? getWidth() : dp(300), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED));
            target = minH + expanded.getMeasuredHeight();
        }
        if (anim != null) anim.cancel();
        anim = ValueAnimator.ofInt(getHeight(), target);
        anim.setDuration(220);
        anim.addUpdateListener(a -> {
            getLayoutParams().height = (int) a.getAnimatedValue();
            requestLayout();
        });
        anim.addListener(new android.animation.AnimatorListenerAdapter() {
            public void onAnimationEnd(android.animation.Animator a) {
                if (!isExpanded) expanded.setVisibility(GONE);
            }
        });
        anim.start();
    }

    public void update(MessageObject m) {
        if (seek == null) return;
        if (m == null || m.getId() == dismissedId) {
            setVisibility(GONE);
            return;
        }
        lastMsg = m;
        setVisibility(VISIBLE);
        title.setText(audioTitle(m));
        author.setText(audioAuthor(m));
        int dur = (int) m.getDuration();
        float p = progressOf(m);
        if (!dragging) seek.setProgress((int) (p * 1000));
        cur.setText(fmt((int) (p * dur)));
        total.setText(fmt(dur));
        play.setImageResource(MediaController.getInstance().isPlayingMessage(m) ? android.R.drawable.ic_media_pause : android.R.drawable.ic_media_play);
    }

    private boolean call(String name, boolean withMsg) {
        try {
            if (withMsg) MediaController.getInstance().getClass().getMethod(name, MessageObject.class).invoke(MediaController.getInstance(), lastMsg);
            else MediaController.getInstance().getClass().getMethod(name).invoke(MediaController.getInstance());
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    private void toast() { Toast.makeText(getContext(), "Скоро", Toast.LENGTH_SHORT).show(); }

    private int dp(float v) { return AndroidUtilities.dp(v); }

    private GradientDrawable round(int color, float r) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(r));
        return d;
    }

    private GradientDrawable oval() {
        GradientDrawable d = new GradientDrawable();
        d.setShape(GradientDrawable.OVAL);
        d.setColor(0xFF808080);
        return d;
    }

    private TextView text(String s, float sp, int color) {
        TextView t = new TextView(getContext());
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setSingleLine(true);
        t.setEllipsize(TextUtils.TruncateAt.END);
        return t;
    }

    private ImageView icon(int res) {
        ImageView i = new ImageView(getContext());
        i.setImageResource(res);
        i.setColorFilter(Color.WHITE);
        i.setBackground(oval());
        i.setPadding(dp(12), dp(12), dp(12), dp(12));
        i.setScaleType(ImageView.ScaleType.FIT_CENTER);
        return i;
    }

    private View spacer() {
        View v = new View(getContext());
        v.setLayoutParams(new LinearLayout.LayoutParams(0, 1, 1f));
        return v;
    }

    private String fmt(int s) {
        if (s < 0) s = 0;
        return (s / 60) + ":" + String.format("%02d", s % 60);
    }

    private String reflectString(Object o, String name) {
        try {
            Object r = o.getClass().getMethod(name).invoke(o);
            if (r instanceof String) return (String) r;
        } catch (Throwable ignored) {}
        return null;
    }

    private String audioTitle(MessageObject m) {
        String t = reflectString(m, "getMusicTitle");
        if (t != null && t.length() > 0) return t;
        try {
            org.telegram.tgnet.TLRPC.Document d = m.getDocument();
            if (d != null && d.attributes != null) {
                for (org.telegram.tgnet.TLRPC.DocumentAttribute a : d.attributes) {
                    if (a instanceof org.telegram.tgnet.TLRPC.TL_documentAttributeAudio) {
                        String s = ((org.telegram.tgnet.TLRPC.TL_documentAttributeAudio) a).title;
                        if (s != null && s.length() > 0) return s;
                    }
                }
            }
        } catch (Throwable ignored) {}
        return "Audio";
    }

    private String audioAuthor(MessageObject m) {
        String t = reflectString(m, "getMusicAuthor");
        if (t != null) return t;
        try {
            org.telegram.tgnet.TLRPC.Document d = m.getDocument();
            if (d != null && d.attributes != null) {
                for (org.telegram.tgnet.TLRPC.DocumentAttribute a : d.attributes) {
                    if (a instanceof org.telegram.tgnet.TLRPC.TL_documentAttributeAudio) {
                        String s = ((org.telegram.tgnet.TLRPC.TL_documentAttributeAudio) a).performer;
                        if (s != null) return s;
                    }
                }
            }
        } catch (Throwable ignored) {}
        return "";
    }

    private float progressOf(MessageObject m) {
        Object mc = MediaController.getInstance();
        try { return (Float) mc.getClass().getMethod("getProgress", MessageObject.class).invoke(mc, m); } catch (Throwable ignored) {}
        try { return (Float) mc.getClass().getMethod("getProgress").invoke(mc); } catch (Throwable ignored) {}
        return 0f;
    }
}
