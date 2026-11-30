package com.exteragram.messenger.preferences.chats

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView
import com.exteragram.messenger.TextBlurStyle
import org.telegram.messenger.AndroidUtilities
import org.telegram.messenger.LocaleController.getString
import org.telegram.messenger.R
import org.telegram.ui.ActionBar.Theme
import org.telegram.ui.Components.spoilers.SpoilerEffect

private fun dpi(value: Float): Int = AndroidUtilities.dp(value)

/** Card for the bottom sheet: title, live preview and four style buttons. */
class TextBlurSheetView(
    context: Context,
    private val currentStyle: () -> TextBlurStyle,
    private val onSelected: (TextBlurStyle) -> Unit
) : LinearLayout(context) {

    private val preview = PreviewView(context)
    private val chips = ArrayList<Pair<TextBlurStyle, TextView>>()

    init {
        orientation = LinearLayout.VERTICAL
        setPadding(dpi(20f), dpi(16f), dpi(20f), dpi(24f))

        val title = TextView(context)
        title.text = getString(R.string.TextBlurTitle)
        title.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText))
        title.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 18f)
        title.typeface = Typeface.DEFAULT_BOLD
        addView(title, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))

        val previewParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dpi(110f))
        previewParams.topMargin = dpi(14f)
        addView(preview, previewParams)

        val row = LinearLayout(context)
        row.orientation = LinearLayout.HORIZONTAL
        val options = listOf(
            TextBlurStyle.DOTS to getString(R.string.TextBlurDots),
            TextBlurStyle.MOSAIC to getString(R.string.TextBlurMosaic),
            TextBlurStyle.SOFT to getString(R.string.TextBlurSoft),
            TextBlurStyle.LINES to getString(R.string.TextBlurLines)
        )
        options.forEachIndexed { index, option ->
            val style = option.first
            val chip = TextView(context)
            chip.text = option.second
            chip.gravity = Gravity.CENTER
            chip.maxLines = 1
            chip.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13f)
            chip.typeface = Typeface.DEFAULT_BOLD
            chip.setPadding(dpi(2f), dpi(10f), dpi(2f), dpi(10f))
            chip.setOnClickListener { select(style) }
            val lp = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
            if (index > 0) lp.leftMargin = dpi(6f)
            row.addView(chip, lp)
            chips.add(Pair(style, chip))
        }
        val rowParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        rowParams.topMargin = dpi(16f)
        addView(row, rowParams)

        updateChips()
    }

    private fun select(style: TextBlurStyle) {
        if (style == currentStyle()) return
        onSelected(style)
        updateChips()
        preview.invalidate()
    }

    private fun updateChips() {
        val accent = Theme.getColor(Theme.key_featuredStickers_addButton)
        val onAccent = Theme.getColor(Theme.key_featuredStickers_buttonText)
        val selected = currentStyle()
        for (entry in chips) {
            val chip = entry.second
            val bg = GradientDrawable()
            bg.cornerRadius = dpi(22f).toFloat()
            if (entry.first == selected) {
                bg.setColor(accent)
                chip.setTextColor(onAccent)
            } else {
                bg.setColor(Color.TRANSPARENT)
                bg.setStroke(dpi(1.5f), accent)
                chip.setTextColor(accent)
            }
            chip.background = bg
        }
    }

    private class PreviewView(context: Context) : View(context) {
        private val effect = SpoilerEffect()
        private val bgPaint = Paint(Paint.ANTI_ALIAS_FLAG)
        private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG)
        private val rect = RectF()

        init {
            textPaint.typeface = Typeface.DEFAULT_BOLD
            effect.setParentView(this)
        }

        override fun onDraw(canvas: Canvas) {
            val w = width.toFloat()
            val h = height.toFloat()
            bgPaint.color = Theme.getColor(Theme.key_windowBackgroundGray)
            rect.set(0f, 0f, w, h)
            val radius = dpi(16f).toFloat()
            canvas.drawRoundRect(rect, radius, radius, bgPaint)

            val textColor = Theme.getColor(Theme.key_windowBackgroundWhiteBlackText)
            textPaint.color = textColor
            textPaint.textSize = dpi(18f).toFloat()
            val pad = dpi(16f)
            canvas.drawText("tgk", pad.toFloat(), h * 0.40f, textPaint)

            val top = (h * 0.52f).toInt()
            effect.setBounds(pad, top, width - pad, top + dpi(34f))
            effect.setColor(textColor)
            effect.draw(canvas)
        }
    }
}
