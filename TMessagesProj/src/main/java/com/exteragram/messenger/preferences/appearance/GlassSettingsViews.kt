package com.exteragram.messenger.preferences.appearance

import android.content.Context
import android.content.DialogInterface
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.SweepGradient
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.util.TypedValue
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import com.exteragram.messenger.glassOutlineColor
import com.exteragram.messenger.glassSheenSide
import org.telegram.messenger.AndroidUtilities
import org.telegram.messenger.LocaleController.getString
import org.telegram.messenger.R
import org.telegram.ui.ActionBar.AlertDialog
import org.telegram.ui.ActionBar.Theme
import org.telegram.ui.QrShare.QrGlass

private fun dpi(value: Float): Int = AndroidUtilities.dp(value)

private val GLASS_PRESETS = intArrayOf(
    0xFFFFFFFF.toInt(), 0xFFFF8FA3.toInt(), 0xFFFFC04D.toInt(),
    0xFF6FDF9C.toInt(), 0xFF5CBCFF.toInt(), 0xFFB08CFF.toInt()
)

private val GLASS_COLOR_NAMES = intArrayOf(
    R.string.GlassColorWhite, R.string.GlassColorPink, R.string.GlassColorOrange,
    R.string.GlassColorGreen, R.string.GlassColorBlue, R.string.GlassColorPurple
)

private fun glassHeader(context: Context, title: String, value: TextView): LinearLayout {
    val header = LinearLayout(context)
    header.orientation = LinearLayout.HORIZONTAL
    header.gravity = Gravity.CENTER_VERTICAL
    header.setPadding(dpi(21f), dpi(14f), dpi(21f), 0)
    val titleView = TextView(context)
    titleView.text = title
    titleView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText))
    titleView.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 16f)
    header.addView(titleView, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
    value.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlueText))
    value.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 15f)
    header.addView(value, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT))
    return header
}

/** Live preview: two glass "messages" drawn with the very same sheen / outline code as the real glass. */
class GlassPreviewCell(context: Context) : View(context) {
    private val bgPaint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val glowPaint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val strokePaint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val scene = RectF()
    private val bubble = RectF()
    private val clip = Path()

    init {
        textPaint.typeface = Typeface.DEFAULT_BOLD
        strokePaint.style = Paint.Style.STROKE
        strokePaint.strokeWidth = dpi(1.5f).toFloat()
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        setMeasuredDimension(View.MeasureSpec.getSize(widthMeasureSpec), dpi(150f))
    }

    override fun onDraw(canvas: Canvas) {
        val w = width.toFloat()
        val h = height.toFloat()
        scene.set(dpi(16f).toFloat(), dpi(8f).toFloat(), w - dpi(16f), h - dpi(8f))
        val radius = dpi(20f).toFloat()
        clip.rewind()
        clip.addRoundRect(scene, radius, radius, Path.Direction.CW)
        canvas.save()
        canvas.clipPath(clip)
        bgPaint.shader = LinearGradient(
            scene.left, scene.top, scene.right, scene.bottom,
            intArrayOf(0xFFB5755F.toInt(), 0xFF2D3A78.toInt(), 0xFF3B2F6E.toInt(), 0xFF7A4FB0.toInt()),
            null, Shader.TileMode.CLAMP
        )
        canvas.drawRect(scene, bgPaint)
        glowPaint.shader = RadialGradient(
            scene.right - scene.width() * 0.25f, scene.top + scene.height() * 0.3f, scene.width() * 0.35f,
            0x886C8BFF.toInt(), 0x006C8BFF, Shader.TileMode.CLAMP
        )
        canvas.drawRect(scene, glowPaint)
        canvas.restore()

        val bw = scene.width() * 0.64f
        val bh = dpi(44f).toFloat()
        drawBubble(canvas, scene.left + dpi(14f), scene.top + dpi(14f), bw, bh, getString(R.string.GlassPreviewText1))
        drawBubble(canvas, scene.right - dpi(14f) - bw, scene.top + dpi(14f) + bh + dpi(14f), bw, bh, getString(R.string.GlassPreviewText2))
    }

    private fun drawBubble(canvas: Canvas, left: Float, top: Float, width: Float, height: Float, text: String) {
        bubble.set(left, top, left + width, top + height)
        val r = dpi(16f).toFloat()
        fillPaint.color = QrGlass.controlFill()
        canvas.drawRoundRect(bubble, r, r, fillPaint)
        QrGlass.drawSheenRound(canvas, bubble, r, true, 1f)
        if (!QrGlass.drawRim(canvas, bubble, r, QrGlass.RIM_BIG, 1f)) {
            strokePaint.color = (glassOutlineColor or 0xFF000000.toInt()) and 0x99FFFFFF.toInt()
            canvas.drawRoundRect(bubble, r, r, strokePaint)
        }
        textPaint.color = 0xFFFFFFFF.toInt()
        textPaint.textSize = dpi(15f).toFloat()
        canvas.drawText(text, bubble.left + dpi(14f), bubble.centerY() + textPaint.textSize * 0.35f, textPaint)
    }
}

/** Outline color: six presets and a custom one chosen on a small palette. */
class GlassColorCell(context: Context, private val onChanged: () -> Unit) : LinearLayout(context) {
    private val valueText = TextView(context)
    private val row = SwatchRow(context) { index -> pick(index) }

    init {
        orientation = LinearLayout.VERTICAL
        setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite))
        addView(glassHeader(context, getString(R.string.GlassOutlineColor), valueText),
            LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        addView(row, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dpi(64f)))
        refresh()
    }

    private fun refresh() {
        val color = glassOutlineColor or 0xFF000000.toInt()
        val index = GLASS_PRESETS.indexOf(color)
        row.selectedIndex = if (index >= 0) index else 6
        row.customColor = color
        valueText.text = if (index >= 0) getString(GLASS_COLOR_NAMES[index]) else String.format("#%06X", color and 0xFFFFFF)
        row.invalidate()
    }

    private fun pick(index: Int) {
        if (index in 0..5) {
            glassOutlineColor = GLASS_PRESETS[index]
            refresh()
            onChanged()
        } else {
            showCustomDialog()
        }
    }

    private fun showCustomDialog() {
        val ctx = context
        val hsv = FloatArray(3)
        Color.colorToHSV(glassOutlineColor or 0xFF000000.toInt(), hsv)
        val content = LinearLayout(ctx)
        content.orientation = LinearLayout.VERTICAL
        content.setPadding(dpi(24f), dpi(8f), dpi(24f), dpi(8f))
        val swatch = View(ctx)
        val swatchBg = GradientDrawable()
        swatchBg.cornerRadius = dpi(12f).toFloat()
        swatch.background = swatchBg
        content.addView(swatch, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dpi(48f)))
        val update = { swatchBg.setColor(Color.HSVToColor(hsv)) }
        update()

        fun seek(labelRes: Int, max: Int, start: Int, change: (Int) -> Unit) {
            val label = TextView(ctx)
            label.text = getString(labelRes)
            label.setTextColor(Theme.getColor(Theme.key_dialogTextBlack))
            label.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 14f)
            val labelParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            labelParams.topMargin = dpi(12f)
            content.addView(label, labelParams)
            val bar = SeekBar(ctx)
            bar.max = max
            bar.progress = start
            bar.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(seekBar: SeekBar?, progress: Int, fromUser: Boolean) {
                    change(progress)
                    update()
                }

                override fun onStartTrackingTouch(seekBar: SeekBar?) {}
                override fun onStopTrackingTouch(seekBar: SeekBar?) {}
            })
            content.addView(bar, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        }

        seek(R.string.GlassColorHue, 360, hsv[0].toInt()) { hsv[0] = it.toFloat().coerceIn(0f, 359f) }
        seek(R.string.GlassColorSaturation, 100, (hsv[1] * 100f).toInt()) { hsv[1] = it / 100f }
        seek(R.string.GlassColorBrightness, 100, (hsv[2] * 100f).toInt()) { hsv[2] = it / 100f }

        AlertDialog.Builder(ctx)
            .setTitle(getString(R.string.GlassColorCustom))
            .setView(content)
            .setPositiveButton(getString(R.string.OK), DialogInterface.OnClickListener { _, _ ->
                glassOutlineColor = Color.HSVToColor(hsv)
                refresh()
                onChanged()
            })
            .setNegativeButton(getString(R.string.Cancel), DialogInterface.OnClickListener { _, _ -> })
            .show()
    }
}

internal class SwatchRow(context: Context, private val onPick: (Int) -> Unit) : View(context) {
    var selectedIndex = 0
    var customColor = Color.WHITE
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val diameter = dpi(36f).toFloat()

    private fun slotX(index: Int): Float {
        val pad = dpi(21f).toFloat()
        val gap = ((width - 2 * pad - 7 * diameter) / 6f).coerceAtLeast(dpi(4f).toFloat())
        return pad + diameter / 2f + index * (diameter + gap)
    }

    override fun onDraw(canvas: Canvas) {
        val cy = height / 2f
        val radius = diameter / 2f
        val accent = Theme.getColor(Theme.key_featuredStickers_addButton)
        for (i in 0..6) {
            val cx = slotX(i)
            paint.shader = null
            paint.style = Paint.Style.FILL
            if (i < 6) {
                paint.color = GLASS_PRESETS[i]
                canvas.drawCircle(cx, cy, radius, paint)
                paint.style = Paint.Style.STROKE
                paint.strokeWidth = dpi(1f).toFloat()
                paint.color = 0x33000000
                canvas.drawCircle(cx, cy, radius, paint)
            } else {
                if (selectedIndex == 6) {
                    paint.color = customColor
                    canvas.drawCircle(cx, cy, radius, paint)
                } else {
                    val rainbow = intArrayOf(
                        0xFFFF4D4D.toInt(), 0xFFFFD84D.toInt(), 0xFF5CE08A.toInt(),
                        0xFF4DB8FF.toInt(), 0xFFB36BFF.toInt(), 0xFFFF4D4D.toInt()
                    )
                    paint.shader = SweepGradient(cx, cy, rainbow, null)
                    canvas.drawCircle(cx, cy, radius, paint)
                    paint.shader = null
                }
                paint.style = Paint.Style.STROKE
                paint.strokeWidth = dpi(2f).toFloat()
                paint.strokeCap = Paint.Cap.ROUND
                paint.color = if (selectedIndex == 6) 0xFFFFFFFF.toInt() else 0xFF1B1B1B.toInt()
                val arm = radius * 0.38f
                canvas.drawLine(cx - arm, cy, cx + arm, cy, paint)
                canvas.drawLine(cx, cy - arm, cx, cy + arm, paint)
            }
            if (i == selectedIndex) {
                paint.style = Paint.Style.STROKE
                paint.strokeWidth = dpi(2.5f).toFloat()
                paint.color = accent
                canvas.drawCircle(cx, cy, radius + dpi(4f), paint)
            }
        }
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (event.actionMasked == MotionEvent.ACTION_UP) {
            for (i in 0..6) {
                if (Math.abs(event.x - slotX(i)) <= diameter / 2f + dpi(6f)) {
                    onPick(i)
                    break
                }
            }
        }
        return true
    }
}

/** Sheen side: four tiles, each with a mini preview of where the sheen goes. */
class GlassSideCell(context: Context, private val onChanged: () -> Unit) : LinearLayout(context) {
    private val valueText = TextView(context)
    private val tiles = ArrayList<SideTile>()
    private val names = arrayOf(
        getString(R.string.GlassSideLeft), getString(R.string.GlassSideRight),
        getString(R.string.GlassSideTop), getString(R.string.GlassSideBottom)
    )

    init {
        orientation = LinearLayout.VERTICAL
        setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite))
        addView(glassHeader(context, getString(R.string.GlassSheenSide), valueText),
            LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        val row = LinearLayout(context)
        row.orientation = LinearLayout.HORIZONTAL
        row.setPadding(dpi(16f), dpi(10f), dpi(16f), dpi(14f))
        for (side in 0..3) {
            val tile = SideTile(context, side, names[side])
            tile.setOnClickListener { select(side) }
            val lp = LinearLayout.LayoutParams(0, dpi(74f), 1f)
            if (side > 0) lp.leftMargin = dpi(8f)
            row.addView(tile, lp)
            tiles.add(tile)
        }
        addView(row, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        refresh()
    }

    private fun current() = glassSheenSide.coerceIn(0, 3)

    private fun refresh() {
        val side = current()
        for (tile in tiles) tile.tileSelected = tile.side == side
        valueText.text = names[side]
    }

    private fun select(side: Int) {
        if (current() == side) return
        glassSheenSide = side
        refresh()
        onChanged()
    }
}

internal class SideTile(context: Context, val side: Int, private val label: String) : View(context) {
    var tileSelected = false
        set(value) {
            field = value
            invalidate()
        }
    private val tile = RectF()
    private val mini = RectF()
    private val clip = Path()
    private val band = Path()
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val text = Paint(Paint.ANTI_ALIAS_FLAG)

    init {
        text.typeface = Typeface.DEFAULT_BOLD
        text.textAlign = Paint.Align.CENTER
    }

    override fun onDraw(canvas: Canvas) {
        val w = width.toFloat()
        val h = height.toFloat()
        val accent = Theme.getColor(Theme.key_featuredStickers_addButton)
        val textColor = Theme.getColor(Theme.key_windowBackgroundWhiteBlackText)
        val base = if (tileSelected) 0xFFFFFF else (textColor and 0xFFFFFF)

        tile.set(0f, 0f, w, h)
        paint.shader = null
        paint.color = if (tileSelected) accent else (base or 0x14000000)
        val cr = dpi(14f).toFloat()
        canvas.drawRoundRect(tile, cr, cr, paint)

        mini.set(dpi(12f).toFloat(), dpi(10f).toFloat(), w - dpi(12f), dpi(44f).toFloat())
        val r = dpi(7f).toFloat()
        paint.color = if (tileSelected) 0x4DFFFFFF else (base or 0x1F000000)
        canvas.drawRoundRect(mini, r, r, paint)

        clip.rewind()
        clip.addRoundRect(mini, r, r, Path.Direction.CW)
        canvas.save()
        canvas.clipPath(clip)
        val hi = (0xCC shl 24) or base
        val lo = base
        val bandW = mini.width() * 0.42f
        val bandH = mini.height() * 0.6f
        when (side) {
            2 -> {
                paint.shader = LinearGradient(0f, mini.top, 0f, mini.top + bandH, hi, lo, Shader.TileMode.CLAMP)
                canvas.drawRect(mini.left, mini.top, mini.right, mini.top + bandH, paint)
            }
            3 -> {
                paint.shader = LinearGradient(0f, mini.bottom, 0f, mini.bottom - bandH, hi, lo, Shader.TileMode.CLAMP)
                canvas.drawRect(mini.left, mini.bottom - bandH, mini.right, mini.bottom, paint)
            }
            else -> {
                val left = side == 0
                val x0 = if (left) mini.left else mini.right
                val dir = if (left) 1f else -1f
                val sk = mini.height() * 0.3f
                paint.shader = LinearGradient(x0, 0f, x0 + dir * bandW, 0f, hi, lo, Shader.TileMode.CLAMP)
                band.rewind()
                band.moveTo(x0 + sk, mini.top)
                band.lineTo(x0 + dir * bandW + sk, mini.top)
                band.lineTo(x0 + dir * bandW - sk, mini.bottom)
                band.lineTo(x0 - sk, mini.bottom)
                band.close()
                canvas.drawPath(band, paint)
            }
        }
        paint.shader = null
        canvas.restore()

        text.color = if (tileSelected) 0xFFFFFFFF.toInt() else textColor
        text.textSize = dpi(12f).toFloat()
        canvas.drawText(label, w / 2f, h - dpi(10f).toFloat(), text)
    }
}
