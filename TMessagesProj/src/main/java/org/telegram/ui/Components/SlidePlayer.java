package org.telegram.ui.Components;

import static org.telegram.messenger.AndroidUtilities.dp;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.content.Context;
import android.view.HapticFeedbackConstants;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.drawable.GradientDrawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.VelocityTracker;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.animation.DecelerateInterpolator;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.core.graphics.ColorUtils;

import com.exteragram.messenger.ExteraConfig;
import com.exteragram.messenger.player.ui.PlayerSettingsSheet;

import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.MediaController;
import org.telegram.messenger.MessageObject;
import org.telegram.messenger.SharedConfig;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.Theme;

import java.util.Locale;

/**
 * Выдвижной плеер. На мини-плеере внизу по центру светлая полоска: потяните её вниз,
 * и под плеером выезжает карточка с прогрессом, таймингами и кнопками управления.
 * Свернуть: потянуть полоску вверх, нажать на неё или нажать вне карточки.
 */
public final class SlidePlayer {

    private static final float[] SPEEDS = {0.5f, 1f, 1.2f, 1.5f, 1.7f, 2f};
    private static final String[] SPEED_NAMES = {"0.5", "1", "1.2", "1.5", "1.7", "2"};

    private static final int K_REPEAT = 0;
    private static final int K_PREV = 1;
    private static final int K_PLAY = 2;
    private static final int K_NEXT = 3;
    private static final int K_MORE = 4;

    public static boolean isEnabled(Context c) {
        try {
            return ExteraConfig.getSlidePlayerEnabled();
        } catch (Throwable t) {
            return true;
        }
    }

    public static void setEnabled(Context c, boolean value) {
        try {
            ExteraConfig.setSlidePlayerEnabled(value);
        } catch (Throwable ignore) {
        }
    }

    private final FrameLayout hostFrame;
    private final BaseFragment fragment;
    private final Theme.ResourcesProvider rp;
    private final Context context;
    private final int slop;
    private final HandleView miniHandle;
    private final Rect clipRect = new Rect();

    private FrameLayout rootView;
    private View scrim;
    private BgView bgView;
    private int bgMode;
    private int cachedCoverId;

    private int titleC() {
        return bgMode != 0 ? 0xFFFFFFFF : color(Theme.key_inappPlayerTitle);
    }

    private int perfC() {
        return bgMode != 0 ? 0xB3FFFFFF : color(Theme.key_inappPlayerPerformer);
    }
    private FrameLayout clipper;
    private FrameLayout card;
    private SeekView seek;
    private TextView curTime;
    private TextView totalTime;
    private IconView repeatBtn;
    private IconView playBtn;
    private int cardW;
    private int cardH;
    private boolean attached;
    private float progress;
    private ValueAnimator anim;
    private boolean audioStyle;
    private boolean syncing;

    private final Runnable autoRun = new Runnable() {
        @Override
        public void run() {
            if (attached) {
                animateTo(0f);
            }
        }
    };

    private final Runnable syncRun = new Runnable() {
        @Override
        public void run() {
            if (!audioStyle) {
                syncing = false;
                return;
            }
            if (hostFrame.isAttachedToWindow()) {
                final boolean show = isEnabled(context);
                miniHandle.setVisibility(show ? View.VISIBLE : View.GONE);
                if (!show && attached) {
                    collapseNow();
                }
                AndroidUtilities.runOnUIThread(this, 1000);
            } else {
                syncing = false;
            }
        }
    };

    private final Runnable poll = new Runnable() {
        @Override
        public void run() {
            if (!attached) {
                return;
            }
            update();
            if (attached) {
                AndroidUtilities.runOnUIThread(this, 250);
            }
        }
    };

    public SlidePlayer(FrameLayout hostFrame, BaseFragment fragment, Theme.ResourcesProvider rp) {
        this.hostFrame = hostFrame;
        this.fragment = fragment;
        this.rp = rp;
        this.context = hostFrame.getContext();
        this.slop = ViewConfiguration.get(context).getScaledTouchSlop();
        miniHandle = new HandleView(context);
        miniHandle.setOnTouchListener(new DragTouch());
        miniHandle.setVisibility(View.GONE);
        hostFrame.addView(miniHandle, new FrameLayout.LayoutParams(dp(64), dp(18), Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));
    }

    /** Вызывается при смене стиля мини-плеера. */
    public void onStyle(boolean audio) {
        audioStyle = audio;
        final boolean show = audio && isEnabled(context);
        miniHandle.setVisibility(show ? View.VISIBLE : View.GONE);
        if (!show) {
            collapseNow();
        }
        startSync();
    }

    private void startSync() {
        if (audioStyle && !syncing) {
            syncing = true;
            AndroidUtilities.runOnUIThread(syncRun, 1000);
        }
    }

    private static final Object MISSING = new Object();

    /** Вызов метода по имени: если в вашем форке его нет, сборка всё равно проходит. */
    private static Object invoke(Object target, String name, Object... args) {
        if (target == null) {
            return MISSING;
        }
        try {
            for (java.lang.reflect.Method m : target.getClass().getMethods()) {
                if (!m.getName().equals(name) || m.getParameterTypes().length != args.length) {
                    continue;
                }
                try {
                    return m.invoke(target, args);
                } catch (IllegalArgumentException e) {
                    // не те типы параметров, ищем следующий вариант
                }
            }
        } catch (Throwable e) {
            org.telegram.messenger.FileLog.e(e);
        }
        return MISSING;
    }

    private static Object invokeStatic(Class<?> c, String name, Object... args) {
        try {
            for (java.lang.reflect.Method m : c.getMethods()) {
                if (!m.getName().equals(name) || m.getParameterTypes().length != args.length
                        || !java.lang.reflect.Modifier.isStatic(m.getModifiers())) {
                    continue;
                }
                try {
                    return m.invoke(null, args);
                } catch (IllegalArgumentException e) {
                    // не те типы параметров
                }
            }
        } catch (Throwable e) {
            org.telegram.messenger.FileLog.e(e);
        }
        return MISSING;
    }

    private static int repeatMode() {
        final Object r = invoke(MediaController.getInstance(), "getRepeatMode");
        if (r instanceof Integer) {
            return (Integer) r;
        }
        try {
            return SharedConfig.class.getField("repeatMode").getInt(null);
        } catch (Throwable e) {
            return 0;
        }
    }

    private static void toggleRepeat() {
        if (invoke(MediaController.getInstance(), "toggleRepeatMode") != MISSING) {
            return;
        }
        if (invokeStatic(SharedConfig.class, "toggleRepeatMode") != MISSING) {
            return;
        }
        invokeStatic(SharedConfig.class, "setRepeatMode", Integer.valueOf((repeatMode() + 1) % 3));
    }

    private static int durationOf(MessageObject mo) {
        final Object d = invoke(mo, "getDuration");
        if (d instanceof Integer) {
            return (Integer) d;
        }
        try {
            return mo.getClass().getField("audioPlayerDuration").getInt(mo);
        } catch (Throwable e) {
            return 0;
        }
    }

    private static float progressOf(MessageObject mo) {
        try {
            return mo.getClass().getField("audioProgress").getFloat(mo);
        } catch (Throwable e) {
            return 0f;
        }
    }

    private void buzz() {
        try {
            if (ExteraConfig.getSlidePlayerHaptic()) {
                hostFrame.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
            }
        } catch (Throwable ignore) {
        }
    }

    private void cancelAuto() {
        AndroidUtilities.cancelRunOnUIThread(autoRun);
    }

    private void scheduleAuto() {
        cancelAuto();
        final int idx = ExteraConfig.getSlidePlayerAutoCollapse();
        final long[] ms = {0L, 5000L, 10000L, 20000L};
        if (attached && idx > 0 && idx < ms.length) {
            AndroidUtilities.runOnUIThread(autoRun, ms[idx]);
        }
    }

    private void refreshPlayer() {
        try {
            final MessageObject mo = MediaController.getInstance().getPlayingMessageObject();
            org.telegram.messenger.NotificationCenter.getGlobalInstance().postNotificationName(org.telegram.messenger.NotificationCenter.messagePlayingDidStart, mo);
            org.telegram.messenger.NotificationCenter.getGlobalInstance().postNotificationName(org.telegram.messenger.NotificationCenter.messagePlayingPlayStateChanged, MediaController.getInstance().getPlayingMessageObject() != null ? MediaController.getInstance().getPlayingMessageObject().getId() : 0);
        } catch (Throwable e) {
            org.telegram.messenger.FileLog.e(e);
        }
    }

    private void openSettings() {
        if (fragment == null) {
            return;
        }
        collapseNow();
        try {
            new PlayerSettingsSheet(context, fragment, rp, new PlayerSettingsSheet.Delegate() {
                @Override
                public void onCoverColorsChanged() {
                    refreshPlayer();
                }

                @Override
                public void onMotionCoversChanged() {
                    refreshPlayer();
                }

                @Override
                public void onCanvasChanged() {
                    refreshPlayer();
                }

                @Override
                public void onRhythmBackgroundChanged() {
                    refreshPlayer();
                }

                @Override
                public void onLyricsOnlineChanged() {
                    refreshPlayer();
                }

                @Override
                public void onLyricsProvidersChanged() {
                    refreshPlayer();
                }

                @Override
                public void onLyricsProgressChanged() {
                    refreshPlayer();
                }

                @Override
                public void onLyricsSubtitleChanged() {
                    refreshPlayer();
                }
            }).show();
        } catch (Throwable e) {
            org.telegram.messenger.FileLog.e(e);
        }
    }

    private int color(int key) {
        return Theme.getColor(key, rp);
    }

    private FrameLayout getRoot() {
        final View v = fragment != null ? fragment.getFragmentView() : null;
        return v instanceof FrameLayout ? (FrameLayout) v : null;
    }

    // ------------------------------------------------------------ состояния

    private static final int OVERLAP = dp(16);

    private void attach() {
        if (attached) {
            return;
        }
        final FrameLayout r = getRoot();
        final int w = hostFrame.getWidth();
        if (r == null || w <= 0) {
            return;
        }
        rootView = r;
        cardW = w;
        cardH = OVERLAP + dp(36 + 30 + (ExteraConfig.getSlidePlayerTimes() ? 20 : 0) + (ExteraConfig.getSlidePlayerCompact() ? 56 : 72));
        build();

        final int[] a = new int[2];
        final int[] b = new int[2];
        hostFrame.getLocationInWindow(a);
        r.getLocationInWindow(b);

        final FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(cardW, cardH, Gravity.TOP | Gravity.LEFT);
        lp.leftMargin = a[0] - b[0];
        lp.topMargin = a[1] - b[1] + hostFrame.getHeight() - OVERLAP;
        int idx = r.getChildCount();
        View anc = hostFrame;
        while (anc.getParent() instanceof View && anc.getParent() != r) {
            anc = (View) anc.getParent();
        }
        if (anc.getParent() == r) {
            idx = r.indexOfChild(anc);
        }
        r.addView(clipper, idx, lp);

        scrim = new View(context);
        scrim.setOnTouchListener((v, e) -> {
            final float limit = clipper.getTop() + clipRect.height();
            if (e.getY() < limit) {
                return false;
            }
            if (e.getActionMasked() == MotionEvent.ACTION_UP) {
                animateTo(0f);
            }
            return true;
        });
        r.addView(scrim, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        attached = true;
        apply(progress);
        update();
        AndroidUtilities.runOnUIThread(poll, 250);
    }

    private void detach() {
        AndroidUtilities.cancelRunOnUIThread(poll);
        cancelAuto();
        if (rootView != null) {
            if (clipper != null) {
                clipper.setClipBounds(null);
                rootView.removeView(clipper);
            }
            if (scrim != null) {
                rootView.removeView(scrim);
            }
        }
        clipper = null;
        card = null;
        scrim = null;
        rootView = null;
        attached = false;
        progress = 0f;
    }

    private void collapseNow() {
        if (anim != null) {
            anim.cancel();
            anim = null;
        }
        if (attached) {
            detach();
        }
        progress = 0f;
    }

    private void apply(float p) {
        progress = p;
        if (!attached || clipper == null) {
            return;
        }
        clipRect.set(0, 0, cardW, Math.max(1, Math.round(cardH * p)));
        clipper.setClipBounds(clipRect);
        card.setTranslationY(-(1f - p) * cardH);
        card.setAlpha(Math.min(1f, p * 2f));
    }

    private void animateTo(final float target) {
        if (anim != null) {
            anim.cancel();
        }
        if ((target > 0.5f) != (progress > 0.5f)) {
            buzz();
        }
        final ValueAnimator va = ValueAnimator.ofFloat(progress, target);
        anim = va;
        va.setDuration(Math.max(140L, (long) (260 * Math.abs(target - progress)) + 80L));
        va.setInterpolator(new DecelerateInterpolator(1.6f));
        va.addUpdateListener(animation -> apply((float) animation.getAnimatedValue()));
        va.addListener(new AnimatorListenerAdapter() {
            private boolean canceled;

            @Override
            public void onAnimationCancel(Animator animation) {
                canceled = true;
            }

            @Override
            public void onAnimationEnd(Animator animation) {
                if (!canceled && target <= 0f) {
                    detach();
                } else if (!canceled) {
                    scheduleAuto();
                }
            }
        });
        va.start();
    }

    private void toggle() {
        if (attached && progress > 0.5f) {
            animateTo(0f);
        } else {
            attach();
            if (attached) {
                animateTo(1f);
            }
        }
    }

    // ------------------------------------------------------------- карточка

    private void build() {
        clipper = new FrameLayout(context);
        card = new FrameLayout(context);
        bgMode = ExteraConfig.getSlidePlayerBackground();

        final GradientDrawable bg = new GradientDrawable();
        bg.setColor(ColorUtils.setAlphaComponent(color(Theme.key_inappPlayerBackground), 0xFF));
        bg.setCornerRadii(new float[]{0, 0, 0, 0, dp(18), dp(18), dp(18), dp(18)});
        card.setBackground(bg);
        if (bgMode != 0) {
            bgView = new BgView(context, bgMode);
            card.addView(bgView, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        } else {
            bgView = null;
        }

        final int primary = titleC();
        final int secondary = perfC();

        final LinearLayout col = new LinearLayout(context);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setPadding(dp(20), dp(14) + OVERLAP, dp(20), dp(18));

        seek = new SeekView(context);
        col.addView(seek, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(30)));

        final FrameLayout times = new FrameLayout(context);
        curTime = new TextView(context);
        curTime.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);
        curTime.setTextColor(secondary);
        curTime.setText("0:00");
        times.addView(curTime, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.LEFT | Gravity.CENTER_VERTICAL));
        totalTime = new TextView(context);
        totalTime.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);
        totalTime.setTextColor(secondary);
        totalTime.setText("0:00");
        times.addView(totalTime, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.RIGHT | Gravity.CENTER_VERTICAL));
        times.setVisibility(ExteraConfig.getSlidePlayerTimes() ? View.VISIBLE : View.GONE);
        col.addView(times, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(20)));

        final LinearLayout row = new LinearLayout(context);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        repeatBtn = new IconView(context, K_REPEAT);
        final IconView prev = new IconView(context, K_PREV);
        playBtn = new IconView(context, K_PLAY);
        final IconView next = new IconView(context, K_NEXT);
        final IconView more = new IconView(context, K_MORE);
        final IconView[] all = {repeatBtn, prev, playBtn, next, more};
        for (IconView v : all) {
            row.addView(v, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f));
        }
        repeatBtn.setVisibility(ExteraConfig.getSlidePlayerRepeat() ? View.VISIBLE : View.GONE);
        prev.setVisibility(ExteraConfig.getSlidePlayerPrev() ? View.VISIBLE : View.GONE);
        next.setVisibility(ExteraConfig.getSlidePlayerNext() ? View.VISIBLE : View.GONE);
        more.setVisibility(ExteraConfig.getSlidePlayerMore() ? View.VISIBLE : View.GONE);
        col.addView(row, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(ExteraConfig.getSlidePlayerCompact() ? 56 : 72)));

        repeatBtn.setOnClickListener(v -> {
            toggleRepeat();
            update();
        });
        prev.setOnClickListener(v -> invoke(MediaController.getInstance(), "playPreviousMessage"));
        next.setOnClickListener(v -> invoke(MediaController.getInstance(), "playNextMessage"));
        playBtn.setOnClickListener(v -> {
            final MediaController mc = MediaController.getInstance();
            final MessageObject mo = mc.getPlayingMessageObject();
            if (mo == null) {
                return;
            }
            if (mc.isMessagePaused()) {
                invoke(mc, "playMessage", mo);
            } else {
                invoke(mc, "pauseMessage", mo);
            }
            update();
        });
        more.setOnClickListener(v -> showMenu());

        card.addView(col, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        final HandleView cardHandle = new HandleView(context);
        cardHandle.setOnTouchListener(new DragTouch());
        card.addView(cardHandle, new FrameLayout.LayoutParams(dp(64), dp(18), Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));

        clipper.addView(card, new FrameLayout.LayoutParams(cardW, cardH));
    }

    private void update() {
        final MediaController mc = MediaController.getInstance();
        final MessageObject mo = mc.getPlayingMessageObject();
        if (mo == null || !hostFrame.isAttachedToWindow()) {
            collapseNow();
            return;
        }
        if (seek == null) {
            return;
        }
        final int dur = Math.max(0, durationOf(mo));
        final float prog = progressOf(mo);
        if (!seek.dragging) {
            seek.setProgress(prog);
        }
        final float shown = seek.dragging ? seek.progress : prog;
        curTime.setText(fmt(Math.round(dur * shown)));
        totalTime.setText(fmt(dur));
        playBtn.setPaused(mc.isMessagePaused());
        repeatBtn.setMode(repeatMode());
        if (bgView != null) {
            try {
                final Object info = invoke(mc, "getAudioInfo");
                final Object cov = info != MISSING && info != null ? invoke(info, "getCover") : null;
                final android.graphics.Bitmap bmp = cov instanceof android.graphics.Bitmap ? (android.graphics.Bitmap) cov : null;
                final int id = bmp != null ? System.identityHashCode(bmp) : 0;
                if (id != cachedCoverId) {
                    cachedCoverId = id;
                    bgView.setCover(bmp);
                }
            } catch (Throwable ignore) {
            }
        }
    }

    private static String fmt(int s) {
        if (s < 0) {
            s = 0;
        }
        final int h = s / 3600;
        final int m = (s % 3600) / 60;
        final int sec = s % 60;
        if (h > 0) {
            return String.format(Locale.US, "%d:%02d:%02d", h, m, sec);
        }
        return String.format(Locale.US, "%d:%02d", m, sec);
    }

    private void showMenu() {
        final MessageObject mo = MediaController.getInstance().getPlayingMessageObject();
        final boolean music = mo != null && mo.isMusic();
        final CharSequence[] items = new CharSequence[SPEEDS.length + 2];
        for (int i = 0; i < SPEEDS.length; i++) {
            items[i] = "Скорость ×" + SPEED_NAMES[i];
        }
        items[SPEEDS.length] = "Настройки выдвижного плеера";
        items[SPEEDS.length + 1] = "Отключить выдвижной плеер";
        final AlertDialog.Builder b = new AlertDialog.Builder(context, rp);
        b.setTitle("Плеер");
        b.setItems(items, (d, which) -> {
            if (which < SPEEDS.length) {
                MediaController.getInstance().setPlaybackSpeed(music, SPEEDS[which]);
            } else if (which == SPEEDS.length) {
                openSettings();
            } else {
                setEnabled(context, false);
                miniHandle.setVisibility(View.GONE);
                collapseNow();
            }
        });
        final AlertDialog dialog = b.create();
        if (fragment != null) {
            fragment.showDialog(dialog);
        } else {
            dialog.show();
        }
    }

    // ---------------------------------------------------------------- виды

    private final class HandleView extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF r = new RectF();

        HandleView(Context c) {
            super(c);
        }

        @Override
        protected void onAttachedToWindow() {
            super.onAttachedToWindow();
            startSync();
        }

        @Override
        protected void onDraw(Canvas canvas) {
            p.setColor(ColorUtils.setAlphaComponent(titleC(), 0xA6));
            final float w = dp(32);
            final float h = dp(4);
            final float cx = getWidth() / 2f;
            final float cy = getHeight() - dp(6);
            r.set(cx - w / 2f, cy - h / 2f, cx + w / 2f, cy + h / 2f);
            canvas.drawRoundRect(r, h / 2f, h / 2f, p);
        }
    }

    private final class SeekView extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF r = new RectF();
        float progress;
        boolean dragging;

        SeekView(Context c) {
            super(c);
        }

        void setProgress(float value) {
            progress = Math.max(0f, Math.min(1f, value));
            invalidate();
        }

        @Override
        protected void onDraw(Canvas canvas) {
            final int primary = titleC();
            final float left = dp(4);
            final float right = getWidth() - dp(4);
            final float cy = getHeight() / 2f;
            final float th = dp(4);
            p.setColor(ColorUtils.setAlphaComponent(primary, 0x40));
            r.set(left, cy - th / 2f, right, cy + th / 2f);
            canvas.drawRoundRect(r, th / 2f, th / 2f, p);
            final float x = left + (right - left) * progress;
            p.setColor(primary);
            r.set(left, cy - th / 2f, x, cy + th / 2f);
            canvas.drawRoundRect(r, th / 2f, th / 2f, p);
            canvas.drawCircle(x, cy, dp(dragging ? 8 : 6), p);
        }

        @Override
        public boolean onTouchEvent(MotionEvent e) {
            final float left = dp(4);
            final float right = getWidth() - dp(4);
            final float value = (e.getX() - left) / Math.max(1f, right - left);
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    dragging = true;
                    cancelAuto();
                    getParent().requestDisallowInterceptTouchEvent(true);
                    setProgress(value);
                    return true;
                case MotionEvent.ACTION_MOVE:
                    setProgress(value);
                    return true;
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL:
                    setProgress(value);
                    dragging = false;
                    scheduleAuto();
                    if (e.getActionMasked() == MotionEvent.ACTION_UP) {
                        final MediaController mc = MediaController.getInstance();
                        final MessageObject mo = mc.getPlayingMessageObject();
                        if (mo != null) {
                            invoke(mc, "seekToProgress", mo, Float.valueOf(progress));
                        }
                    }
                    return true;
                default:
                    return true;
            }
        }
    }

    private final class IconView extends View {
        private final int kind;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path path = new Path();
        private final RectF r = new RectF();
        private boolean paused = true;
        private int mode;

        IconView(Context c, int kind) {
            super(c);
            this.kind = kind;
        }

        @Override
        public boolean performClick() {
            buzz();
            scheduleAuto();
            return super.performClick();
        }

        private void drawRes(Canvas canvas, int res, int tint, int sizeDp) {
            try {
                final android.graphics.drawable.Drawable d = getContext().getResources().getDrawable(res).mutate();
                d.setColorFilter(new android.graphics.PorterDuffColorFilter(tint, android.graphics.PorterDuff.Mode.SRC_IN));
                final int cx = getWidth() / 2;
                final int cy = getHeight() / 2;
                final int h = dp(sizeDp) / 2;
                d.setBounds(cx - h, cy - h, cx + h, cy + h);
                d.draw(canvas);
            } catch (Throwable ignore) {
            }
        }

        void setPaused(boolean value) {
            if (paused != value) {
                paused = value;
                invalidate();
            }
        }

        void setMode(int value) {
            if (mode != value) {
                mode = value;
                invalidate();
            }
        }

        @Override
        protected void onDraw(Canvas canvas) {
            final int primary = titleC();
            final int dim = ColorUtils.setAlphaComponent(primary, 0x80);
            final float cx = getWidth() / 2f;
            final float cy = getHeight() / 2f;
            p.setStyle(Paint.Style.FILL);
            p.setColor(primary);
            path.reset();
            switch (kind) {
                case K_PLAY:
                    p.setColor(ColorUtils.setAlphaComponent(primary, 0x26));
                    canvas.drawCircle(cx, cy, dp(30), p);
                    p.setColor(primary);
                    if (paused) {
                        path.moveTo(cx - dp(7), cy - dp(11));
                        path.lineTo(cx + dp(11), cy);
                        path.lineTo(cx - dp(7), cy + dp(11));
                        path.close();
                        canvas.drawPath(path, p);
                    } else {
                        r.set(cx - dp(9), cy - dp(10), cx - dp(3), cy + dp(10));
                        canvas.drawRoundRect(r, dp(1.5f), dp(1.5f), p);
                        r.set(cx + dp(3), cy - dp(10), cx + dp(9), cy + dp(10));
                        canvas.drawRoundRect(r, dp(1.5f), dp(1.5f), p);
                    }
                    break;
                case K_PREV:
                    drawRes(canvas, org.telegram.messenger.R.drawable.ic_action_previous, primary, 24);
                    break;
                case K_NEXT:
                    drawRes(canvas, org.telegram.messenger.R.drawable.ic_action_next, primary, 24);
                    break;
                case K_MORE:
                    canvas.drawCircle(cx, cy - dp(7), dp(2), p);
                    canvas.drawCircle(cx, cy, dp(2), p);
                    canvas.drawCircle(cx, cy + dp(7), dp(2), p);
                    break;
                default:
                    drawRes(canvas, mode == 2 ? org.telegram.messenger.R.drawable.player_new_repeatone : mode == 1 ? org.telegram.messenger.R.drawable.player_new_repeatall : org.telegram.messenger.R.drawable.player_new_repeat_off, mode == 0 ? dim : primary, 24);
                    break;
            }
        }
    }

    private final class BgView extends View {
        private final int mode;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path clip = new Path();
        private final Rect src = new Rect();
        private final Rect dst = new Rect();
        private android.graphics.Bitmap cover;
        private int c1;
        private int c2;
        private final float[] ph = {0f, 1.7f, 3.1f, 4.4f};
        private final float[] sp = {0.00055f, 0.00041f, 0.00067f, 0.00049f};
        private final float[] sx = new float[14];
        private final float[] sy = new float[14];
        private final float[] sf = new float[14];

        BgView(Context c, int mode) {
            super(c);
            this.mode = mode;
            final java.util.Random rnd = new java.util.Random(7);
            for (int i = 0; i < sx.length; i++) {
                sx[i] = rnd.nextFloat();
                sy[i] = rnd.nextFloat();
                sf[i] = 0.5f + rnd.nextFloat() * 1.5f;
            }
            setColors(Theme.getColor(Theme.key_windowBackgroundWhiteBlueHeader, rp));
        }

        private void setColors(int base) {
            final float[] hsl = new float[3];
            ColorUtils.colorToHSL(base, hsl);
            hsl[2] = Math.min(0.38f, hsl[2]);
            hsl[1] = Math.max(0.45f, hsl[1]);
            c1 = ColorUtils.HSLToColor(hsl);
            hsl[0] = (hsl[0] + 45f) % 360f;
            hsl[2] = Math.max(0.18f, hsl[2] - 0.12f);
            c2 = ColorUtils.HSLToColor(hsl);
        }

        void setCover(android.graphics.Bitmap bmp) {
            cover = bmp;
            if (bmp != null && !bmp.isRecycled()) {
                try {
                    final android.graphics.Bitmap t = android.graphics.Bitmap.createScaledBitmap(bmp, 2, 2, true);
                    final int a = t.getPixel(0, 0);
                    final int b = t.getPixel(1, 1);
                    c1 = ColorUtils.blendARGB(a, 0xFF000000, 0.35f);
                    c2 = ColorUtils.blendARGB(b, 0xFF000000, 0.45f);
                } catch (Throwable ignore) {
                }
            }
            invalidate();
        }

        @Override
        protected void onDraw(Canvas canvas) {
            final int w = getWidth();
            final int h = getHeight();
            if (w <= 0 || h <= 0) {
                return;
            }
            clip.reset();
            final float r = dp(18);
            clip.addRoundRect(0, 0, w, h, new float[]{0, 0, 0, 0, r, r, r, r}, Path.Direction.CW);
            canvas.save();
            canvas.clipPath(clip);
            if (mode == 2 && cover != null && !cover.isRecycled()) {
                final int bw = cover.getWidth();
                final int bh = cover.getHeight();
                final float k = Math.max((float) w / bw, (float) h / bh);
                final int sw = Math.round(w / k);
                final int sh = Math.round(h / k);
                src.set((bw - sw) / 2, (bh - sh) / 2, (bw + sw) / 2, (bh + sh) / 2);
                dst.set(0, 0, w, h);
                p.setShader(null);
                p.setColor(0xFFFFFFFF);
                canvas.drawBitmap(cover, src, dst, p);
                p.setColor(0x73000000);
                canvas.drawRect(0, 0, w, h, p);
                canvas.restore();
                return;
            }
            p.setShader(new android.graphics.LinearGradient(0, 0, w, h, c1, c2, android.graphics.Shader.TileMode.CLAMP));
            canvas.drawRect(0, 0, w, h, p);
            p.setShader(null);
            final long t = android.os.SystemClock.uptimeMillis();
            p.setXfermode(new android.graphics.PorterDuffXfermode(android.graphics.PorterDuff.Mode.SCREEN));
            for (int i = 0; i < 4; i++) {
                final float x = w * (0.5f + 0.45f * (float) Math.sin(t * sp[i] + ph[i]));
                final float y = h * (0.5f + 0.4f * (float) Math.cos(t * sp[i] * 0.8f + ph[i]));
                final float rad = Math.max(w, h) * 0.55f;
                final int col = i % 2 == 0 ? ColorUtils.blendARGB(c1, 0xFFFFFFFF, 0.45f) : ColorUtils.blendARGB(c2, 0xFFFFFFFF, 0.4f);
                p.setShader(new android.graphics.RadialGradient(x, y, rad, ColorUtils.setAlphaComponent(col, 0x66), ColorUtils.setAlphaComponent(col, 0), android.graphics.Shader.TileMode.CLAMP));
                canvas.drawCircle(x, y, rad, p);
            }
            p.setShader(null);
            for (int i = 0; i < sx.length; i++) {
                final float tw = 0.5f + 0.5f * (float) Math.sin(t * 0.0012f * sf[i] + i * 1.3f);
                final float x = (sx[i] + 0.03f * (float) Math.sin(t * 0.0002f * sf[i] + i)) * w;
                final float y = (sy[i] + 0.04f * (float) Math.cos(t * 0.00025f * sf[i] + i)) * h;
                p.setColor(ColorUtils.setAlphaComponent(0xFFFFFFFF, (int) (30 + 150 * tw)));
                canvas.drawCircle(x, y, dp(1f + 1.6f * tw), p);
                p.setColor(ColorUtils.setAlphaComponent(0xFFFFFFFF, (int) (14 * tw)));
                canvas.drawCircle(x, y, dp(6f * tw + 2f), p);
            }
            p.setXfermode(null);
            canvas.restore();
            postInvalidateOnAnimation();
        }
    }

    private final class DragTouch implements View.OnTouchListener {
        private float downY;
        private float startProgress;
        private boolean dragging;
        private VelocityTracker vt;

        @Override
        public boolean onTouch(View v, MotionEvent e) {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    if (!isEnabled(context)) {
                        miniHandle.setVisibility(View.GONE);
                        return false;
                    }
                    cancelAuto();
                    downY = e.getRawY();
                    startProgress = progress;
                    dragging = false;
                    if (vt != null) {
                        vt.recycle();
                    }
                    vt = VelocityTracker.obtain();
                    vt.addMovement(e);
                    return true;
                case MotionEvent.ACTION_MOVE: {
                    if (vt == null) {
                        return true;
                    }
                    vt.addMovement(e);
                    final float dy = e.getRawY() - downY;
                    if (!dragging && Math.abs(dy) > slop) {
                        if (!attached && dy < 0) {
                            return true;
                        }
                        dragging = true;
                        if (anim != null) {
                            anim.cancel();
                            anim = null;
                            startProgress = progress;
                        }
                        if (v.getParent() != null) {
                            v.getParent().requestDisallowInterceptTouchEvent(true);
                        }
                        if (!attached) {
                            attach();
                        }
                    }
                    if (dragging && attached) {
                        apply(Math.max(0f, Math.min(1f, startProgress + dy / cardH)));
                    }
                    return true;
                }
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL: {
                    float vy = 0f;
                    if (vt != null) {
                        vt.addMovement(e);
                        vt.computeCurrentVelocity(1000);
                        vy = vt.getYVelocity();
                        vt.recycle();
                        vt = null;
                    }
                    if (!dragging) {
                        if (e.getActionMasked() == MotionEvent.ACTION_UP) {
                            toggle();
                        }
                        return true;
                    }
                    if (attached) {
                        final boolean open = vy > 900f || (vy >= -900f && progress > 0.4f);
                        animateTo(open ? 1f : 0f);
                    }
                    return true;
                }
                default:
                    return true;
            }
        }
    }
}
