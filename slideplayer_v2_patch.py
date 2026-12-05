#!/usr/bin/env python3
"""Выдвижной плеер v2: полоска на мини-плеере + настройки в экране настроек плеера.
Меняет: FragmentContextView.java (подключение), ExteraConfig.kt (9 настроек),
PlayerSettingsSheet.java (раздел «Выдвижной плеер»), создаёт/обновляет SlidePlayer.java.
Всё или ничего: если хоть одно место не найдено, ничего не изменяется.
Можно запускать поверх первой версии (slideplayer_patch.py). Из корня репозитория."""
import os
import sys

ROOT = os.getcwd()
JAVA = 'package org.telegram.ui.Components;\n\nimport static org.telegram.messenger.AndroidUtilities.dp;\n\nimport android.animation.Animator;\nimport android.animation.AnimatorListenerAdapter;\nimport android.animation.ValueAnimator;\nimport android.content.Context;\nimport android.view.HapticFeedbackConstants;\nimport android.graphics.Canvas;\nimport android.graphics.Paint;\nimport android.graphics.Path;\nimport android.graphics.Rect;\nimport android.graphics.RectF;\nimport android.graphics.drawable.GradientDrawable;\nimport android.util.TypedValue;\nimport android.view.Gravity;\nimport android.view.MotionEvent;\nimport android.view.VelocityTracker;\nimport android.view.View;\nimport android.view.ViewConfiguration;\nimport android.view.animation.DecelerateInterpolator;\nimport android.widget.FrameLayout;\nimport android.widget.LinearLayout;\nimport android.widget.TextView;\n\nimport androidx.core.graphics.ColorUtils;\n\nimport com.exteragram.messenger.ExteraConfig;\nimport com.exteragram.messenger.player.ui.PlayerSettingsSheet;\n\nimport org.telegram.messenger.AndroidUtilities;\nimport org.telegram.messenger.MediaController;\nimport org.telegram.messenger.MessageObject;\nimport org.telegram.ui.ActionBar.AlertDialog;\nimport org.telegram.ui.ActionBar.BaseFragment;\nimport org.telegram.ui.ActionBar.Theme;\n\nimport java.util.Locale;\n\n/**\n * Выдвижной плеер. На мини-плеере внизу по центру светлая полоска: потяните её вниз,\n * и под плеером выезжает карточка с прогрессом, таймингами и кнопками управления.\n * Свернуть: потянуть полоску вверх, нажать на неё или нажать вне карточки.\n */\npublic final class SlidePlayer {\n\n    private static final float[] SPEEDS = {0.5f, 1f, 1.2f, 1.5f, 1.7f, 2f};\n    private static final String[] SPEED_NAMES = {"0.5", "1", "1.2", "1.5", "1.7", "2"};\n\n    private static final int K_REPEAT = 0;\n    private static final int K_PREV = 1;\n    private static final int K_PLAY = 2;\n    private static final int K_NEXT = 3;\n    private static final int K_MORE = 4;\n\n    public static boolean isEnabled(Context c) {\n        try {\n            return ExteraConfig.getSlidePlayerEnabled();\n        } catch (Throwable t) {\n            return true;\n        }\n    }\n\n    public static void setEnabled(Context c, boolean value) {\n        try {\n            ExteraConfig.setSlidePlayerEnabled(value);\n        } catch (Throwable ignore) {\n        }\n    }\n\n    private final FrameLayout hostFrame;\n    private final BaseFragment fragment;\n    private final Theme.ResourcesProvider rp;\n    private final Context context;\n    private final int slop;\n    private final HandleView miniHandle;\n    private final Rect clipRect = new Rect();\n\n    private FrameLayout rootView;\n    private View scrim;\n    private FrameLayout clipper;\n    private FrameLayout card;\n    private SeekView seek;\n    private TextView curTime;\n    private TextView totalTime;\n    private IconView repeatBtn;\n    private IconView playBtn;\n    private int cardW;\n    private int cardH;\n    private boolean attached;\n    private float progress;\n    private ValueAnimator anim;\n    private boolean audioStyle;\n    private boolean syncing;\n\n    private final Runnable autoRun = new Runnable() {\n        @Override\n        public void run() {\n            if (attached) {\n                animateTo(0f);\n            }\n        }\n    };\n\n    private final Runnable syncRun = new Runnable() {\n        @Override\n        public void run() {\n            if (!audioStyle) {\n                syncing = false;\n                return;\n            }\n            if (hostFrame.isAttachedToWindow()) {\n                final boolean show = isEnabled(context);\n                miniHandle.setVisibility(show ? View.VISIBLE : View.GONE);\n                if (!show && attached) {\n                    collapseNow();\n                }\n                AndroidUtilities.runOnUIThread(this, 1000);\n            } else {\n                syncing = false;\n            }\n        }\n    };\n\n    private final Runnable poll = new Runnable() {\n        @Override\n        public void run() {\n            if (!attached) {\n                return;\n            }\n            update();\n            if (attached) {\n                AndroidUtilities.runOnUIThread(this, 250);\n            }\n        }\n    };\n\n    public SlidePlayer(FrameLayout hostFrame, BaseFragment fragment, Theme.ResourcesProvider rp) {\n        this.hostFrame = hostFrame;\n        this.fragment = fragment;\n        this.rp = rp;\n        this.context = hostFrame.getContext();\n        this.slop = ViewConfiguration.get(context).getScaledTouchSlop();\n        miniHandle = new HandleView(context);\n        miniHandle.setOnTouchListener(new DragTouch());\n        miniHandle.setVisibility(View.GONE);\n        hostFrame.addView(miniHandle, new FrameLayout.LayoutParams(dp(64), dp(18), Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));\n    }\n\n    /** Вызывается при смене стиля мини-плеера. */\n    public void onStyle(boolean audio) {\n        audioStyle = audio;\n        final boolean show = audio && isEnabled(context);\n        miniHandle.setVisibility(show ? View.VISIBLE : View.GONE);\n        if (!show) {\n            collapseNow();\n        }\n        startSync();\n    }\n\n    private void startSync() {\n        if (audioStyle && !syncing) {\n            syncing = true;\n            AndroidUtilities.runOnUIThread(syncRun, 1000);\n        }\n    }\n\n    private void buzz() {\n        try {\n            if (ExteraConfig.getSlidePlayerHaptic()) {\n                hostFrame.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);\n            }\n        } catch (Throwable ignore) {\n        }\n    }\n\n    private void cancelAuto() {\n        AndroidUtilities.cancelRunOnUIThread(autoRun);\n    }\n\n    private void scheduleAuto() {\n        cancelAuto();\n        final int idx = ExteraConfig.getSlidePlayerAutoCollapse();\n        final long[] ms = {0L, 5000L, 10000L, 20000L};\n        if (attached && idx > 0 && idx < ms.length) {\n            AndroidUtilities.runOnUIThread(autoRun, ms[idx]);\n        }\n    }\n\n    private void openSettings() {\n        if (fragment == null) {\n            return;\n        }\n        collapseNow();\n        try {\n            new PlayerSettingsSheet(context, fragment, rp, new PlayerSettingsSheet.Delegate() {\n            }).show();\n        } catch (Throwable e) {\n            org.telegram.messenger.FileLog.e(e);\n        }\n    }\n\n    private int color(int key) {\n        return Theme.getColor(key, rp);\n    }\n\n    private FrameLayout getRoot() {\n        final View v = fragment != null ? fragment.getFragmentView() : null;\n        return v instanceof FrameLayout ? (FrameLayout) v : null;\n    }\n\n    // ------------------------------------------------------------ состояния\n\n    private void attach() {\n        if (attached) {\n            return;\n        }\n        final FrameLayout r = getRoot();\n        final int w = hostFrame.getWidth();\n        if (r == null || w <= 0) {\n            return;\n        }\n        rootView = r;\n        cardW = w;\n        cardH = dp(36 + 30 + (ExteraConfig.getSlidePlayerTimes() ? 20 : 0) + (ExteraConfig.getSlidePlayerCompact() ? 56 : 72));\n        build();\n\n        final int[] a = new int[2];\n        final int[] b = new int[2];\n        hostFrame.getLocationInWindow(a);\n        r.getLocationInWindow(b);\n\n        scrim = new View(context);\n        scrim.setOnClickListener(v -> animateTo(0f));\n        r.addView(scrim, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));\n\n        final FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(cardW, cardH, Gravity.TOP | Gravity.LEFT);\n        lp.leftMargin = a[0] - b[0];\n        lp.topMargin = a[1] - b[1] + hostFrame.getHeight() + dp(4);\n        r.addView(clipper, lp);\n\n        attached = true;\n        apply(progress);\n        update();\n        AndroidUtilities.runOnUIThread(poll, 250);\n    }\n\n    private void detach() {\n        AndroidUtilities.cancelRunOnUIThread(poll);\n        cancelAuto();\n        if (rootView != null) {\n            if (clipper != null) {\n                clipper.setClipBounds(null);\n                rootView.removeView(clipper);\n            }\n            if (scrim != null) {\n                rootView.removeView(scrim);\n            }\n        }\n        clipper = null;\n        card = null;\n        scrim = null;\n        rootView = null;\n        attached = false;\n        progress = 0f;\n    }\n\n    private void collapseNow() {\n        if (anim != null) {\n            anim.cancel();\n            anim = null;\n        }\n        if (attached) {\n            detach();\n        }\n        progress = 0f;\n    }\n\n    private void apply(float p) {\n        progress = p;\n        if (!attached || clipper == null) {\n            return;\n        }\n        clipRect.set(0, 0, cardW, Math.max(1, Math.round(cardH * p)));\n        clipper.setClipBounds(clipRect);\n        card.setTranslationY(-(1f - p) * cardH);\n        card.setAlpha(Math.min(1f, p * 2f));\n        if (scrim != null) {\n            scrim.setBackgroundColor(((int) (0x1A * p)) << 24);\n        }\n    }\n\n    private void animateTo(final float target) {\n        if (anim != null) {\n            anim.cancel();\n        }\n        if ((target > 0.5f) != (progress > 0.5f)) {\n            buzz();\n        }\n        final ValueAnimator va = ValueAnimator.ofFloat(progress, target);\n        anim = va;\n        va.setDuration(Math.max(140L, (long) (260 * Math.abs(target - progress)) + 80L));\n        va.setInterpolator(new DecelerateInterpolator(1.6f));\n        va.addUpdateListener(animation -> apply((float) animation.getAnimatedValue()));\n        va.addListener(new AnimatorListenerAdapter() {\n            private boolean canceled;\n\n            @Override\n            public void onAnimationCancel(Animator animation) {\n                canceled = true;\n            }\n\n            @Override\n            public void onAnimationEnd(Animator animation) {\n                if (!canceled && target <= 0f) {\n                    detach();\n                } else if (!canceled) {\n                    scheduleAuto();\n                }\n            }\n        });\n        va.start();\n    }\n\n    private void toggle() {\n        if (attached && progress > 0.5f) {\n            animateTo(0f);\n        } else {\n            attach();\n            if (attached) {\n                animateTo(1f);\n            }\n        }\n    }\n\n    // ------------------------------------------------------------- карточка\n\n    private void build() {\n        clipper = new FrameLayout(context);\n        card = new FrameLayout(context);\n\n        final GradientDrawable bg = new GradientDrawable();\n        bg.setColor(ColorUtils.setAlphaComponent(color(Theme.key_inappPlayerBackground), 0xFF));\n        bg.setCornerRadius(dp(22));\n        card.setBackground(bg);\n\n        final int primary = color(Theme.key_inappPlayerTitle);\n        final int secondary = color(Theme.key_inappPlayerPerformer);\n\n        final LinearLayout col = new LinearLayout(context);\n        col.setOrientation(LinearLayout.VERTICAL);\n        col.setPadding(dp(20), dp(14), dp(20), dp(18));\n\n        seek = new SeekView(context);\n        col.addView(seek, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(30)));\n\n        final FrameLayout times = new FrameLayout(context);\n        curTime = new TextView(context);\n        curTime.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);\n        curTime.setTextColor(secondary);\n        curTime.setText("0:00");\n        times.addView(curTime, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.LEFT | Gravity.CENTER_VERTICAL));\n        totalTime = new TextView(context);\n        totalTime.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);\n        totalTime.setTextColor(secondary);\n        totalTime.setText("0:00");\n        times.addView(totalTime, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.RIGHT | Gravity.CENTER_VERTICAL));\n        times.setVisibility(ExteraConfig.getSlidePlayerTimes() ? View.VISIBLE : View.GONE);\n        col.addView(times, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(20)));\n\n        final LinearLayout row = new LinearLayout(context);\n        row.setOrientation(LinearLayout.HORIZONTAL);\n        row.setGravity(Gravity.CENTER_VERTICAL);\n        repeatBtn = new IconView(context, K_REPEAT);\n        final IconView prev = new IconView(context, K_PREV);\n        playBtn = new IconView(context, K_PLAY);\n        final IconView next = new IconView(context, K_NEXT);\n        final IconView more = new IconView(context, K_MORE);\n        final IconView[] all = {repeatBtn, prev, playBtn, next, more};\n        for (IconView v : all) {\n            row.addView(v, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f));\n        }\n        repeatBtn.setVisibility(ExteraConfig.getSlidePlayerRepeat() ? View.VISIBLE : View.GONE);\n        prev.setVisibility(ExteraConfig.getSlidePlayerPrev() ? View.VISIBLE : View.GONE);\n        next.setVisibility(ExteraConfig.getSlidePlayerNext() ? View.VISIBLE : View.GONE);\n        more.setVisibility(ExteraConfig.getSlidePlayerMore() ? View.VISIBLE : View.GONE);\n        col.addView(row, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(ExteraConfig.getSlidePlayerCompact() ? 56 : 72)));\n\n        repeatBtn.setOnClickListener(v -> {\n            MediaController.getInstance().toggleRepeatMode();\n            update();\n        });\n        prev.setOnClickListener(v -> MediaController.getInstance().playPreviousMessage());\n        next.setOnClickListener(v -> MediaController.getInstance().playNextMessage());\n        playBtn.setOnClickListener(v -> {\n            final MediaController mc = MediaController.getInstance();\n            final MessageObject mo = mc.getPlayingMessageObject();\n            if (mo == null) {\n                return;\n            }\n            if (mc.isMessagePaused()) {\n                mc.playMessage(mo);\n            } else {\n                mc.pauseMessage(mo);\n            }\n            update();\n        });\n        more.setOnClickListener(v -> showMenu());\n\n        card.addView(col, new FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));\n\n        final HandleView cardHandle = new HandleView(context);\n        cardHandle.setOnTouchListener(new DragTouch());\n        card.addView(cardHandle, new FrameLayout.LayoutParams(dp(64), dp(18), Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));\n\n        clipper.addView(card, new FrameLayout.LayoutParams(cardW, cardH));\n    }\n\n    private void update() {\n        final MediaController mc = MediaController.getInstance();\n        final MessageObject mo = mc.getPlayingMessageObject();\n        if (mo == null || !hostFrame.isAttachedToWindow()) {\n            collapseNow();\n            return;\n        }\n        if (seek == null) {\n            return;\n        }\n        final int dur = Math.max(0, mo.getDuration());\n        if (!seek.dragging) {\n            seek.setProgress(mo.audioProgress);\n        }\n        final float shown = seek.dragging ? seek.progress : mo.audioProgress;\n        curTime.setText(fmt(Math.round(dur * shown)));\n        totalTime.setText(fmt(dur));\n        playBtn.setPaused(mc.isMessagePaused());\n        repeatBtn.setMode(mc.getRepeatMode());\n    }\n\n    private static String fmt(int s) {\n        if (s < 0) {\n            s = 0;\n        }\n        final int h = s / 3600;\n        final int m = (s % 3600) / 60;\n        final int sec = s % 60;\n        if (h > 0) {\n            return String.format(Locale.US, "%d:%02d:%02d", h, m, sec);\n        }\n        return String.format(Locale.US, "%d:%02d", m, sec);\n    }\n\n    private void showMenu() {\n        final MessageObject mo = MediaController.getInstance().getPlayingMessageObject();\n        final boolean music = mo != null && mo.isMusic();\n        final CharSequence[] items = new CharSequence[SPEEDS.length + 2];\n        for (int i = 0; i < SPEEDS.length; i++) {\n            items[i] = "Скорость ×" + SPEED_NAMES[i];\n        }\n        items[SPEEDS.length] = "Настройки выдвижного плеера";\n        items[SPEEDS.length + 1] = "Отключить выдвижной плеер";\n        final AlertDialog.Builder b = new AlertDialog.Builder(context, rp);\n        b.setTitle("Плеер");\n        b.setItems(items, (d, which) -> {\n            if (which < SPEEDS.length) {\n                MediaController.getInstance().setPlaybackSpeed(music, SPEEDS[which]);\n            } else if (which == SPEEDS.length) {\n                openSettings();\n            } else {\n                setEnabled(context, false);\n                miniHandle.setVisibility(View.GONE);\n                collapseNow();\n            }\n        });\n        final AlertDialog dialog = b.create();\n        if (fragment != null) {\n            fragment.showDialog(dialog);\n        } else {\n            dialog.show();\n        }\n    }\n\n    // ---------------------------------------------------------------- виды\n\n    private final class HandleView extends View {\n        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);\n        private final RectF r = new RectF();\n\n        HandleView(Context c) {\n            super(c);\n        }\n\n        @Override\n        protected void onAttachedToWindow() {\n            super.onAttachedToWindow();\n            startSync();\n        }\n\n        @Override\n        protected void onDraw(Canvas canvas) {\n            p.setColor(ColorUtils.setAlphaComponent(color(Theme.key_inappPlayerTitle), 0xA6));\n            final float w = dp(32);\n            final float h = dp(4);\n            final float cx = getWidth() / 2f;\n            final float cy = getHeight() - dp(6);\n            r.set(cx - w / 2f, cy - h / 2f, cx + w / 2f, cy + h / 2f);\n            canvas.drawRoundRect(r, h / 2f, h / 2f, p);\n        }\n    }\n\n    private final class SeekView extends View {\n        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);\n        private final RectF r = new RectF();\n        float progress;\n        boolean dragging;\n\n        SeekView(Context c) {\n            super(c);\n        }\n\n        void setProgress(float value) {\n            progress = Math.max(0f, Math.min(1f, value));\n            invalidate();\n        }\n\n        @Override\n        protected void onDraw(Canvas canvas) {\n            final int primary = color(Theme.key_inappPlayerTitle);\n            final float left = dp(4);\n            final float right = getWidth() - dp(4);\n            final float cy = getHeight() / 2f;\n            final float th = dp(4);\n            p.setColor(ColorUtils.setAlphaComponent(primary, 0x40));\n            r.set(left, cy - th / 2f, right, cy + th / 2f);\n            canvas.drawRoundRect(r, th / 2f, th / 2f, p);\n            final float x = left + (right - left) * progress;\n            p.setColor(primary);\n            r.set(left, cy - th / 2f, x, cy + th / 2f);\n            canvas.drawRoundRect(r, th / 2f, th / 2f, p);\n            canvas.drawCircle(x, cy, dp(dragging ? 8 : 6), p);\n        }\n\n        @Override\n        public boolean onTouchEvent(MotionEvent e) {\n            final float left = dp(4);\n            final float right = getWidth() - dp(4);\n            final float value = (e.getX() - left) / Math.max(1f, right - left);\n            switch (e.getActionMasked()) {\n                case MotionEvent.ACTION_DOWN:\n                    dragging = true;\n                    cancelAuto();\n                    getParent().requestDisallowInterceptTouchEvent(true);\n                    setProgress(value);\n                    return true;\n                case MotionEvent.ACTION_MOVE:\n                    setProgress(value);\n                    return true;\n                case MotionEvent.ACTION_UP:\n                case MotionEvent.ACTION_CANCEL:\n                    setProgress(value);\n                    dragging = false;\n                    scheduleAuto();\n                    if (e.getActionMasked() == MotionEvent.ACTION_UP) {\n                        final MediaController mc = MediaController.getInstance();\n                        final MessageObject mo = mc.getPlayingMessageObject();\n                        if (mo != null) {\n                            mc.seekToProgress(mo, progress);\n                        }\n                    }\n                    return true;\n                default:\n                    return true;\n            }\n        }\n    }\n\n    private final class IconView extends View {\n        private final int kind;\n        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);\n        private final Path path = new Path();\n        private final RectF r = new RectF();\n        private boolean paused = true;\n        private int mode;\n\n        IconView(Context c, int kind) {\n            super(c);\n            this.kind = kind;\n            setBackground(Theme.createSelectorDrawable(color(Theme.key_inappPlayerTitle) & 0x19ffffff, 1, dp(kind == K_PLAY ? 30 : 24)));\n        }\n\n        @Override\n        public boolean performClick() {\n            buzz();\n            scheduleAuto();\n            return super.performClick();\n        }\n\n        void setPaused(boolean value) {\n            if (paused != value) {\n                paused = value;\n                invalidate();\n            }\n        }\n\n        void setMode(int value) {\n            if (mode != value) {\n                mode = value;\n                invalidate();\n            }\n        }\n\n        @Override\n        protected void onDraw(Canvas canvas) {\n            final int primary = color(Theme.key_inappPlayerTitle);\n            final int dim = ColorUtils.setAlphaComponent(primary, 0x80);\n            final float cx = getWidth() / 2f;\n            final float cy = getHeight() / 2f;\n            p.setStyle(Paint.Style.FILL);\n            p.setColor(primary);\n            path.reset();\n            switch (kind) {\n                case K_PLAY:\n                    p.setColor(ColorUtils.setAlphaComponent(primary, 0x26));\n                    canvas.drawCircle(cx, cy, dp(30), p);\n                    p.setColor(primary);\n                    if (paused) {\n                        path.moveTo(cx - dp(7), cy - dp(11));\n                        path.lineTo(cx + dp(11), cy);\n                        path.lineTo(cx - dp(7), cy + dp(11));\n                        path.close();\n                        canvas.drawPath(path, p);\n                    } else {\n                        r.set(cx - dp(9), cy - dp(10), cx - dp(3), cy + dp(10));\n                        canvas.drawRoundRect(r, dp(1.5f), dp(1.5f), p);\n                        r.set(cx + dp(3), cy - dp(10), cx + dp(9), cy + dp(10));\n                        canvas.drawRoundRect(r, dp(1.5f), dp(1.5f), p);\n                    }\n                    break;\n                case K_PREV:\n                    r.set(cx - dp(11), cy - dp(9), cx - dp(8), cy + dp(9));\n                    canvas.drawRoundRect(r, dp(1), dp(1), p);\n                    path.moveTo(cx + dp(11), cy - dp(10));\n                    path.lineTo(cx - dp(5), cy);\n                    path.lineTo(cx + dp(11), cy + dp(10));\n                    path.close();\n                    canvas.drawPath(path, p);\n                    break;\n                case K_NEXT:\n                    r.set(cx + dp(8), cy - dp(9), cx + dp(11), cy + dp(9));\n                    canvas.drawRoundRect(r, dp(1), dp(1), p);\n                    path.moveTo(cx - dp(11), cy - dp(10));\n                    path.lineTo(cx + dp(5), cy);\n                    path.lineTo(cx - dp(11), cy + dp(10));\n                    path.close();\n                    canvas.drawPath(path, p);\n                    break;\n                case K_MORE:\n                    canvas.drawCircle(cx, cy - dp(7), dp(2), p);\n                    canvas.drawCircle(cx, cy, dp(2), p);\n                    canvas.drawCircle(cx, cy + dp(7), dp(2), p);\n                    break;\n                default:\n                    final int c = mode == 0 ? dim : primary;\n                    p.setColor(c);\n                    p.setStyle(Paint.Style.STROKE);\n                    p.setStrokeWidth(dp(2));\n                    r.set(cx - dp(11), cy - dp(7), cx + dp(11), cy + dp(7));\n                    canvas.drawRoundRect(r, dp(5), dp(5), p);\n                    p.setStyle(Paint.Style.FILL);\n                    path.moveTo(cx - dp(3), cy - dp(11));\n                    path.lineTo(cx + dp(4), cy - dp(7));\n                    path.lineTo(cx - dp(3), cy - dp(3));\n                    path.close();\n                    canvas.drawPath(path, p);\n                    if (mode == 2) {\n                        p.setTextSize(dp(10));\n                        p.setTextAlign(Paint.Align.CENTER);\n                        canvas.drawText("1", cx, cy + dp(3.5f), p);\n                    }\n                    break;\n            }\n        }\n    }\n\n    private final class DragTouch implements View.OnTouchListener {\n        private float downY;\n        private float startProgress;\n        private boolean dragging;\n        private VelocityTracker vt;\n\n        @Override\n        public boolean onTouch(View v, MotionEvent e) {\n            switch (e.getActionMasked()) {\n                case MotionEvent.ACTION_DOWN:\n                    if (!isEnabled(context)) {\n                        miniHandle.setVisibility(View.GONE);\n                        return false;\n                    }\n                    cancelAuto();\n                    downY = e.getRawY();\n                    startProgress = progress;\n                    dragging = false;\n                    if (vt != null) {\n                        vt.recycle();\n                    }\n                    vt = VelocityTracker.obtain();\n                    vt.addMovement(e);\n                    return true;\n                case MotionEvent.ACTION_MOVE: {\n                    if (vt == null) {\n                        return true;\n                    }\n                    vt.addMovement(e);\n                    final float dy = e.getRawY() - downY;\n                    if (!dragging && Math.abs(dy) > slop) {\n                        if (!attached && dy < 0) {\n                            return true;\n                        }\n                        dragging = true;\n                        if (anim != null) {\n                            anim.cancel();\n                            anim = null;\n                            startProgress = progress;\n                        }\n                        if (v.getParent() != null) {\n                            v.getParent().requestDisallowInterceptTouchEvent(true);\n                        }\n                        if (!attached) {\n                            attach();\n                        }\n                    }\n                    if (dragging && attached) {\n                        apply(Math.max(0f, Math.min(1f, startProgress + dy / cardH)));\n                    }\n                    return true;\n                }\n                case MotionEvent.ACTION_UP:\n                case MotionEvent.ACTION_CANCEL: {\n                    float vy = 0f;\n                    if (vt != null) {\n                        vt.addMovement(e);\n                        vt.computeCurrentVelocity(1000);\n                        vy = vt.getYVelocity();\n                        vt.recycle();\n                        vt = null;\n                    }\n                    if (!dragging) {\n                        if (e.getActionMasked() == MotionEvent.ACTION_UP) {\n                            toggle();\n                        }\n                        return true;\n                    }\n                    if (attached) {\n                        final boolean open = vy > 900f || (vy >= -900f && progress > 0.4f);\n                        animateTo(open ? 1f : 0f);\n                    }\n                    return true;\n                }\n                default:\n                    return true;\n            }\n        }\n    }\n}\n'

CONFIG_BLOCK = """var slidePlayerEnabled by BooleanPref(true)
var slidePlayerRepeat by BooleanPref(true)
var slidePlayerPrev by BooleanPref(true)
var slidePlayerNext by BooleanPref(true)
var slidePlayerMore by BooleanPref(true)
var slidePlayerTimes by BooleanPref(true)
var slidePlayerHaptic by BooleanPref(true)
var slidePlayerCompact by BooleanPref(false)
var slidePlayerAutoCollapse by IntegerPref(0)
"""

SHEET_IDS = """    private static final int ID_YANDEX_LOGOUT = 14;
    private static final int ID_SLIDE_ENABLED = 201;
    private static final int ID_SLIDE_REPEAT = 202;
    private static final int ID_SLIDE_PREV = 203;
    private static final int ID_SLIDE_NEXT = 204;
    private static final int ID_SLIDE_MORE = 205;
    private static final int ID_SLIDE_TIMES = 206;
    private static final int ID_SLIDE_HAPTIC = 207;
    private static final int ID_SLIDE_COMPACT = 208;
    private static final int ID_SLIDE_AUTO = 209;"""

SHEET_ITEMS = """        items.add(UItem.asShadow(getString(R.string.PlayerLyricsSubtitleInfo)));
        items.add(UItem.asHeader("Выдвижной плеер"));
        final boolean slide = ExteraConfig.getSlidePlayerEnabled();
        items.add(UItem.asCheck(ID_SLIDE_ENABLED, "Выдвижной плеер", "Полоска на мини-плеере: потяните вниз", true).setChecked(slide));
        if (slide) {
            items.add(UItem.asRoundCheckbox(ID_SLIDE_REPEAT, "Кнопка «Повтор»").setChecked(ExteraConfig.getSlidePlayerRepeat()).pad());
            items.add(UItem.asRoundCheckbox(ID_SLIDE_PREV, "Кнопка «Предыдущий трек»").setChecked(ExteraConfig.getSlidePlayerPrev()).pad());
            items.add(UItem.asRoundCheckbox(ID_SLIDE_NEXT, "Кнопка «Следующий трек»").setChecked(ExteraConfig.getSlidePlayerNext()).pad());
            items.add(UItem.asRoundCheckbox(ID_SLIDE_MORE, "Кнопка меню ⋮").setChecked(ExteraConfig.getSlidePlayerMore()).pad());
            items.add(UItem.asCheck(ID_SLIDE_TIMES, "Тайминги", "Текущее время и длительность трека", true).setChecked(ExteraConfig.getSlidePlayerTimes()));
            items.add(UItem.asCheck(ID_SLIDE_HAPTIC, "Вибрация", "При раскрытии, сворачивании и нажатиях", true).setChecked(ExteraConfig.getSlidePlayerHaptic()));
            items.add(UItem.asCheck(ID_SLIDE_COMPACT, "Компактная карточка", "Ниже ряд кнопок", true).setChecked(ExteraConfig.getSlidePlayerCompact()));
            items.add(UItem.asShadow(null));
            items.add(UItem.asHeader("Автосворачивание"));
            items.add(UItem.asSlideView(ID_SLIDE_AUTO, new String[]{"Выкл", "5 с", "10 с", "20 с"}, ExteraConfig.getSlidePlayerAutoCollapse(), index -> ExteraConfig.setSlidePlayerAutoCollapse(index)));
        }
        items.add(UItem.asShadow(null));"""

SHEET_CASES = """            case ID_SLIDE_ENABLED:
                ExteraConfig.setSlidePlayerEnabled(!ExteraConfig.getSlidePlayerEnabled());
                adapter.update(true);
                break;
            case ID_SLIDE_REPEAT:
                ExteraConfig.setSlidePlayerRepeat(!ExteraConfig.getSlidePlayerRepeat());
                adapter.update(true);
                break;
            case ID_SLIDE_PREV:
                ExteraConfig.setSlidePlayerPrev(!ExteraConfig.getSlidePlayerPrev());
                adapter.update(true);
                break;
            case ID_SLIDE_NEXT:
                ExteraConfig.setSlidePlayerNext(!ExteraConfig.getSlidePlayerNext());
                adapter.update(true);
                break;
            case ID_SLIDE_MORE:
                ExteraConfig.setSlidePlayerMore(!ExteraConfig.getSlidePlayerMore());
                adapter.update(true);
                break;
            case ID_SLIDE_TIMES: {
                final boolean enabled = !ExteraConfig.getSlidePlayerTimes();
                ExteraConfig.setSlidePlayerTimes(enabled);
                setChecked(view, enabled);
                break;
            }
            case ID_SLIDE_HAPTIC: {
                final boolean enabled = !ExteraConfig.getSlidePlayerHaptic();
                ExteraConfig.setSlidePlayerHaptic(enabled);
                setChecked(view, enabled);
                break;
            }
            case ID_SLIDE_COMPACT: {
                final boolean enabled = !ExteraConfig.getSlidePlayerCompact();
                ExteraConfig.setSlidePlayerCompact(enabled);
                setChecked(view, enabled);
                break;
            }
            case ID_LYRICS_ONLINE:"""


def find(name, must=None):
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in {".git", "build", ".gradle"}]
        if name in files:
            p = os.path.join(d, name)
            if must is None or must in p.replace(os.sep, "/"):
                return p
    return None


def load(p):
    with open(p, "r", encoding="utf-8", newline="") as f:
        t = f.read()
    return t.replace("\r\n", "\n"), "\r\n" in t


def save(p, t, crlf):
    if crlf:
        t = t.replace("\n", "\r\n")
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(t)


fcv = find("FragmentContextView.java")
cfg = find("ExteraConfig.kt")
sheet = find("PlayerSettingsSheet.java")
missing = [n for n, p in (("FragmentContextView.java", fcv), ("ExteraConfig.kt", cfg), ("PlayerSettingsSheet.java", sheet)) if not p]
if missing:
    sys.exit("ERROR: не найдены файлы: " + ", ".join(missing))

plan = []  # (path, text, crlf, label)
problems = []

# ---- FragmentContextView
t, crlf = load(fcv)
if "slidePlayer" in t:
    print("FragmentContextView: уже подключён, пропускаю")
else:
    FIELD = "    private ImageView playButton;\n"
    SIG = "private void updateStyle(@Style int style, boolean force) {"
    LP = "frameLayout.setLayoutParams(LayoutHelper.createFrame(LayoutHelper.MATCH_PARENT, getStyleHeight(), Gravity.TOP | Gravity.LEFT, 0, 0, 0, 0));"
    if t.count(FIELD) != 1:
        problems.append("FragmentContextView: поле playButton найдено %d раз (нужно 1)" % t.count(FIELD))
    si = t.find(SIG)
    if t.count(SIG) != 1:
        problems.append("FragmentContextView: метод updateStyle найден %d раз (нужно 1)" % t.count(SIG))
    li = t.find(LP, si) if si >= 0 else -1
    if li < 0 or li - si > 6000:
        problems.append("FragmentContextView: строка frameLayout.setLayoutParams в updateStyle не найдена")
    if not problems:
        hook = (LP + "\n        if (slidePlayer == null) {\n"
                "            slidePlayer = new SlidePlayer(frameLayout, fragment, resourcesProvider);\n"
                "        }\n        slidePlayer.onStyle(style == STYLE_AUDIO_PLAYER);")
        t = t[:li] + hook + t[li + len(LP):]
        t = t.replace(FIELD, FIELD + "    private SlidePlayer slidePlayer;\n", 1)
        plan.append((fcv, t, crlf, "FragmentContextView.java"))

# ---- ExteraConfig.kt
t, crlf = load(cfg)
if "slidePlayerEnabled" in t:
    print("ExteraConfig.kt: настройки уже есть, пропускаю")
else:
    A = "var textBlurStyle by EnumPref(TextBlurStyle.DOTS)\n"
    if t.count(A) != 1:
        problems.append("ExteraConfig.kt: строка textBlurStyle найдена %d раз (нужно 1)" % t.count(A))
    else:
        t = t.replace(A, A + CONFIG_BLOCK, 1)
        plan.append((cfg, t, crlf, "ExteraConfig.kt"))

# ---- PlayerSettingsSheet.java
t, crlf = load(sheet)
if "ID_SLIDE_ENABLED" in t:
    print("PlayerSettingsSheet.java: раздел уже есть, пропускаю")
else:
    A1 = "    private static final int ID_YANDEX_LOGOUT = 14;"
    A2 = "        items.add(UItem.asShadow(getString(R.string.PlayerLyricsSubtitleInfo)));"
    A3 = "            case ID_LYRICS_ONLINE:"
    for label, a in (("константы ID", A1), ("конец fillItems", A2), ("case ID_LYRICS_ONLINE", A3)):
        if t.count(a) != 1:
            problems.append("PlayerSettingsSheet: %s найдено %d раз (нужно 1)" % (label, t.count(a)))
    if not any(x.startswith("PlayerSettingsSheet") for x in problems):
        t = t.replace(A1, SHEET_IDS, 1)
        t = t.replace(A2, SHEET_ITEMS, 1)
        t = t.replace(A3, SHEET_CASES, 1)
        # слайдер автосворачивания: ничего больше не нужно, значение пишется в лямбде
        plan.append((sheet, t, crlf, "PlayerSettingsSheet.java"))

if problems:
    sys.exit("ERROR, ничего не изменено:\n" + "\n".join(problems))

for path, text, crlf, label in plan:
    save(path, text, crlf)
    print("patched:", label)

target = os.path.join(os.path.dirname(fcv), "SlidePlayer.java")
with open(target, "w", encoding="utf-8", newline="") as f:
    f.write(JAVA)
print("written:", os.path.relpath(target, ROOT))
