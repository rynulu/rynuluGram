package org.telegram.ui.Components;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.widget.FrameLayout;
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
    private TextView cur, total, title, author, play;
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
        minH = AndroidUtilities.dp(64);
        maxH = AndroidUtilities.dp(215);
        setElevation(AndroidUtilities.dp(8));

        LinearLayout root = new LinearLayout(context);
        root.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(0xFF1A1A1A);
        bg.setCornerRadius(AndroidUtilities.dp(20));
        root.setBackground(bg);
        int pad = AndroidUtilities.dp(12);
        root.setPadding(pad, AndroidUtilities.dp(10), pad, AndroidUtilities.dp(6));
        addView(root, new LayoutParams(-1, -2));

        LinearLayout row = new LinearLayout(context);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        root.addView(row, new LinearLayout.LayoutParams(-1, -2));

        View thumb = new View(context);
        GradientDrawable tb = new GradientDrawable();
        tb.setColor(0xFF7C4DFF);
        tb.setCornerRadius(AndroidUtilities.dp(8));
        thumb.setBackground(tb);
        row.addView(thumb, new LinearLayout.LayoutParams(AndroidUtilities.dp(40), AndroidUtilities.dp(40)));

        LinearLayout texts = new LinearLayout(context);
        texts.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams tp = new LinearLayout.LayoutParams(0, -2, 1f);
        tp.leftMargin = AndroidUtilities.dp(12);
        row.addView(texts, tp);
        title = new TextView(context);
        title.setTextColor(Color.WHITE);
        title.setTextSize(15);
        title.setSingleLine(true);
        texts.addView(title, new LinearLayout.LayoutParams(-1, -2));
        author = new TextView(context);
        author.setTextColor(0xFF888888);
        author.setTextSize(13);
        author.setSingleLine(true);
        texts.addView(author, new LinearLayout.LayoutParams(-1, -2));

        TextView close = new TextView(context);
        close.setText("✕");
        close.setTextColor(Color.WHITE);
        close.setTextSize(18);
        close.setPadding(AndroidUtilities.dp(8), 0, 0, 0);
        row.addView(close, new LinearLayout.LayoutParams(-2, -2));
        close.setOnClickListener(v -> {
            if (lastMsg != null) {
                dismissedId = lastMsg.getId();
                MediaController.getInstance().pauseMessage(lastMsg);
            }
            setVisibility(GONE);
        });

        expanded = new LinearLayout(context);
        expanded.setOrientation(LinearLayout.VERTICAL);
        expanded.setVisibility(GONE);
        LinearLayout.LayoutParams ep = new LinearLayout.LayoutParams(-1, -2);
        ep.topMargin = AndroidUtilities.dp(10);
        root.addView(expanded, ep);

        seek = new SeekBar(context);
        seek.setMax(1000);
        expanded.addView(seek, new LinearLayout.LayoutParams(-1, -2));

        LinearLayout times = new LinearLayout(context);
        times.setOrientation(LinearLayout.HORIZONTAL);
        expanded.addView(times, new LinearLayout.LayoutParams(-1, -2));
        cur = new TextView(context);
        cur.setTextColor(Color.WHITE);
        cur.setTextSize(12);
        times.addView(cur, new LinearLayout.LayoutParams(0, -2, 1f));
        total = new TextView(context);
        total.setTextColor(Color.WHITE);
        total.setTextSize(12);
        times.addView(total, new LinearLayout.LayoutParams(-2, -2));

        LinearLayout controls = new LinearLayout(context);
        controls.setOrientation(LinearLayout.HORIZONTAL);
        controls.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams cp = new LinearLayout.LayoutParams(-1, -2);
        cp.topMargin = AndroidUtilities.dp(8);
        expanded.addView(controls, cp);

        TextView repeat = glyph(context, "↻", 20);
        controls.addView(repeat, new LinearLayout.LayoutParams(AndroidUtilities.dp(44), AndroidUtilities.dp(44)));
        repeat.setOnClickListener(v -> invoke("toggleRepeat"));
        controls.addView(new View(context), new LinearLayout.LayoutParams(0, 1, 1f));
        TextView prev = glyph(context, "⏮", 22);
        circle(prev);
        controls.addView(prev, new LinearLayout.LayoutParams(AndroidUtilities.dp(52), AndroidUtilities.dp(52)));
        prev.setOnClickListener(v -> invoke("playPreviousMessage"));
        play = glyph(context, "▶", 24);
        circle(play);
        LinearLayout.LayoutParams pp = new LinearLayout.LayoutParams(AndroidUtilities.dp(60), AndroidUtilities.dp(60));
        pp.leftMargin = pp.rightMargin = AndroidUtilities.dp(14);
        controls.addView(play, pp);
        play.setOnClickListener(v -> {
            if (lastMsg == null) return;
            if (MediaController.getInstance().isPlayingMessage(lastMsg)) {
                MediaController.getInstance().pauseMessage(lastMsg);
            } else {
                MediaController.getInstance().playMessage(lastMsg);
            }
        });
        TextView next = glyph(context, "⏭", 22);
        circle(next);
        controls.addView(next, new LinearLayout.LayoutParams(AndroidUtilities.dp(52), AndroidUtilities.dp(52)));
        next.setOnClickListener(v -> invoke("playNextMessage"));
        controls.addView(new View(context), new LinearLayout.LayoutParams(0, 1, 1f));
        TextView menu = glyph(context, "⋮", 20);
        controls.addView(menu, new LinearLayout.LayoutParams(AndroidUtilities.dp(44), AndroidUtilities.dp(44)));
        menu.setOnClickListener(v -> Toast.makeText(getContext(), "Скоро", Toast.LENGTH_SHORT).show());

        View handle = new View(context);
        GradientDrawable hb = new GradientDrawable();
        hb.setColor(0x66FFFFFF);
        hb.setCornerRadius(AndroidUtilities.dp(2));
        handle.setBackground(hb);
        LinearLayout.LayoutParams hp = new LinearLayout.LayoutParams(AndroidUtilities.dp(36), AndroidUtilities.dp(4));
        hp.gravity = Gravity.CENTER_HORIZONTAL;
        hp.topMargin = AndroidUtilities.dp(6);
        root.addView(handle, hp);

        handle.setOnTouchListener((v, e) -> {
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
                    if (h > minH + AndroidUtilities.dp(8)) expanded.setVisibility(VISIBLE);
                    return true;
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL:
                    float dy = e.getRawY() - downY;
                    if (Math.abs(dy) < AndroidUtilities.dp(6)) setExpanded(!isExpanded);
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
                MediaController.getInstance().seekToProgress(s.getProgress() / 1000f);
            }
        });
    }

    private TextView glyph(Context c, String s, int size) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextColor(Color.WHITE);
        t.setTextSize(size);
        t.setGravity(Gravity.CENTER);
        return t;
    }

    private void circle(View v) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.OVAL);
        g.setColor(0xFF808080);
        v.setBackground(g);
    }

    private void invoke(String name) {
        try {
            MediaController.getInstance().getClass().getMethod(name).invoke(MediaController.getInstance());
        } catch (Throwable t) {
            Toast.makeText(getContext(), "Не поддерживается", Toast.LENGTH_SHORT).show();
        }
    }

    public void setExpanded(boolean exp) {
        isExpanded = exp;
        if (exp) expanded.setVisibility(VISIBLE);
        if (anim != null) anim.cancel();
        anim = ValueAnimator.ofInt(getHeight(), exp ? maxH : minH);
        anim.setDuration(220);
        anim.addUpdateListener(a -> {
            getLayoutParams().height = (int) a.getAnimatedValue();
            requestLayout();
        });
        anim.addListener(new AnimatorListenerAdapter() {
            @Override public void onAnimationEnd(Animator a) {
                if (!isExpanded) expanded.setVisibility(GONE);
            }
        });
        anim.start();
    }

    public void update(MessageObject m) {
        if (seek == null) return;
        if (m == null || m.getId() == dismissedId) { setVisibility(GONE); return; }
        lastMsg = m;
        setVisibility(VISIBLE);
        title.setText(m.musicTitle != null ? m.musicTitle : "Audio");
        author.setText(m.musicAuthor != null ? m.musicAuthor : "");
        int dur = m.getDuration();
        float p = MediaController.getInstance().getProgress();
        if (!dragging) seek.setProgress((int) (p * 1000));
        cur.setText(fmt((int) (p * dur)));
        total.setText(fmt(dur));
        play.setText(MediaController.getInstance().isPlayingMessage(m) ? "⏸" : "▶");
    }

    private String fmt(int s) { return (s / 60) + ":" + String.format("%02d", s % 60); }
}
