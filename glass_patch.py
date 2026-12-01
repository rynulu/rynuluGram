#!/usr/bin/env python3
"""Glass settings: outline color, sheen side and width, live preview.
Adds them to Settings > Appearance > "Blur options" and wires them into QrGlass
(the sheen and outline of every glass control). Safe to run twice.
Run from the repository root."""
import os
import re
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
        n = text.count(anchor)
        if n != 1:
            sys.exit("ERROR: anchor found %d times (need 1) in %s:\n%s" % (n, path, anchor))
        text = text.replace(anchor, repl, 1)
    if crlf:
        text = text.replace("\n", "\r\n")
    write(path, text)
    print("patched: " + os.path.relpath(path, ROOT))


def package_of(path):
    m = re.search(r"^package\s+([\w.]+)", read(path), re.M)
    if not m:
        sys.exit("ERROR: no package line in " + path)
    return m.group(1)


VIEWS_KT = r'''package __ACT_PKG__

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
'''

SHEEN_BLOCK = r'''    // ---- sheen side / width (settings): 0 left, 1 right, 2 top (the stock look), 3 bottom; width 0..100% of SHEEN_DP.
    // Left / right: the same ramp turned sideways and sheared into a diagonal strip along the edge.

    private static final int SIDE_LEFT = 0, SIDE_RIGHT = 1, SIDE_TOP = 2, SIDE_BOTTOM = 3;
    private static Bitmap sheenRampH;
    private static BitmapShader sheenShaderH;

    private static Bitmap sheenRampH() {
        if (sheenRampH == null) {
            final int n = 64;
            final int[] px = new int[n];
            for (int j = 0; j < n; j++) px[j] = ((int) (0x40 * (1f - (j + 0.5f) / n) + 0.5f) << 24) | 0xFFFFFF;
            sheenRampH = Bitmap.createBitmap(px, n, 1, Bitmap.Config.ARGB_8888);
        }
        return sheenRampH;
    }

    private static int sheenSide() {
        final int side = ExteraConfig.getGlassSheenSide();
        return side < SIDE_LEFT || side > SIDE_BOTTOM ? SIDE_TOP : side;
    }

    private static float sheenSize() {
        final int pct = Math.max(0, Math.min(100, ExteraConfig.getGlassSheenWidth()));
        return dpf2(SHEEN_DP) * pct / 100f;
    }

    /** x shift per unit of y for the diagonal strip: the lean stays small compared to the strip itself. */
    private static float sheenSkew(float size, float halfHeight) {
        return -Math.min(0.35f, size * 0.4f / Math.max(1f, halfHeight));
    }

    /** The sheen along the chosen edge of r, inside the caller's clip of the glass shape. */
    static void drawSheen(Canvas c, RectF r, boolean light, float alpha) {
        if (ExteraConfig.getGlassOutlineStyle() != GlassOutlineStyle.GLARE) return;
        final float size = sheenSize();
        if (size < 0.5f) return;
        final int side = sheenSide();
        final float hw = r.width() / 2f, hh = r.height() / 2f;
        sheenPaint.setAlpha(sheenAlpha(light, alpha));
        final int save = c.save();
        c.translate(r.centerX(), r.centerY());
        if (side == SIDE_LEFT || side == SIDE_RIGHT) {
            c.skew(sheenSkew(size, hh), 0f);
            if (side == SIDE_RIGHT) c.scale(-1f, 1f);
            sheenDst.set(-hw, -hh, -hw + Math.min(r.width(), size), hh);
            c.drawBitmap(sheenRampH(), null, sheenDst, sheenPaint);
        } else {
            if (side == SIDE_BOTTOM) c.scale(1f, -1f);
            sheenDst.set(-hw, -hh, hw, -hh + Math.min(r.height(), size));
            c.drawBitmap(sheenRamp(), null, sheenDst, sheenPaint);
        }
        c.restoreToCount(save);
    }

    /** The sheen of a rounded rect without a clip: the ramp as a shader of the rounded rect itself. */
    public static void drawSheenRound(Canvas c, RectF r, float radius, boolean light, float alpha) {
        if (ExteraConfig.getGlassOutlineStyle() != GlassOutlineStyle.GLARE) return;
        final float size = sheenSize();
        if (size < 0.5f) return;
        final int side = sheenSide();
        if (side == SIDE_LEFT || side == SIDE_RIGHT) {
            final Bitmap ramp = sheenRampH();
            if (sheenShaderH == null) {
                sheenShaderH = new BitmapShader(ramp, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP);
            }
            final float sx = Math.min(r.width(), size) / ramp.getWidth();
            final float sy = r.height() / ramp.getHeight();
            if (side == SIDE_LEFT) {
                sheenMatrix.setScale(sx, sy);
                sheenMatrix.postTranslate(r.left, r.top);
            } else {
                sheenMatrix.setScale(-sx, sy);
                sheenMatrix.postTranslate(r.right, r.top);
            }
            sheenMatrix.postSkew(sheenSkew(size, r.height() / 2f), 0f, r.centerX(), r.centerY());
            sheenShaderH.setLocalMatrix(sheenMatrix);
            sheenRoundPaint.setShader(sheenShaderH);
        } else {
            final Bitmap ramp = sheenRamp();
            if (sheenShader == null) {
                sheenShader = new BitmapShader(ramp, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP); // below the ramp: 0
            }
            final float sx = r.width() / ramp.getWidth();
            final float sy = Math.min(r.height(), size) / ramp.getHeight();
            if (side == SIDE_TOP) {
                sheenMatrix.setScale(sx, sy);
                sheenMatrix.postTranslate(r.left, r.top);
            } else {
                sheenMatrix.setScale(sx, -sy);
                sheenMatrix.postTranslate(r.left, r.bottom);
            }
            sheenShader.setLocalMatrix(sheenMatrix);
            sheenRoundPaint.setShader(sheenShader);
        }
        sheenRoundPaint.setAlpha(sheenAlpha(light, alpha));
        c.drawRoundRect(r, radius, radius, sheenRoundPaint);
    }

'''

STRINGS_EN = """    <string name="GlassPreviewText1">Sheen and outline, like this</string>
    <string name="GlassPreviewText2">Looks expensive</string>
    <string name="GlassOutlineColor">Outline color</string>
    <string name="GlassColorWhite">White</string>
    <string name="GlassColorPink">Pink</string>
    <string name="GlassColorOrange">Orange</string>
    <string name="GlassColorGreen">Green</string>
    <string name="GlassColorBlue">Blue</string>
    <string name="GlassColorPurple">Purple</string>
    <string name="GlassColorCustom">Custom color</string>
    <string name="GlassColorHue">Hue</string>
    <string name="GlassColorSaturation">Saturation</string>
    <string name="GlassColorBrightness">Brightness</string>
    <string name="GlassSheenSide">Sheen side</string>
    <string name="GlassSideLeft">Left</string>
    <string name="GlassSideRight">Right</string>
    <string name="GlassSideTop">Top</string>
    <string name="GlassSideBottom">Bottom</string>
    <string name="GlassSheenWidth">Sheen width</string>
"""

STRINGS_RU = """    <string name="GlassPreviewText1">Блик и контур — вот так</string>
    <string name="GlassPreviewText2">Выглядит дорого</string>
    <string name="GlassOutlineColor">Цвет контура</string>
    <string name="GlassColorWhite">Белый</string>
    <string name="GlassColorPink">Розовый</string>
    <string name="GlassColorOrange">Оранжевый</string>
    <string name="GlassColorGreen">Зелёный</string>
    <string name="GlassColorBlue">Голубой</string>
    <string name="GlassColorPurple">Фиолетовый</string>
    <string name="GlassColorCustom">Свой цвет</string>
    <string name="GlassColorHue">Оттенок</string>
    <string name="GlassColorSaturation">Насыщенность</string>
    <string name="GlassColorBrightness">Яркость</string>
    <string name="GlassSheenSide">Сторона блика</string>
    <string name="GlassSideLeft">Слева</string>
    <string name="GlassSideRight">Справа</string>
    <string name="GlassSideTop">Сверху</string>
    <string name="GlassSideBottom">Снизу</string>
    <string name="GlassSheenWidth">Ширина блика</string>
"""


def replace_between(path, marker, start, end, new_text):
    text = read(path)
    if marker in text:
        print("skip (already patched): " + os.path.relpath(path, ROOT))
        return
    crlf = "\r\n" in text
    if crlf:
        text = text.replace("\r\n", "\n")
    if text.count(start) != 1 or text.count(end) != 1:
        sys.exit("ERROR: cannot find the sheen block in " + path)
    i = text.index(start)
    j = text.index(end)
    if j < i:
        sys.exit("ERROR: sheen block markers are in the wrong order in " + path)
    text = text[:i] + new_text + text[j:]
    if crlf:
        text = text.replace("\n", "\r\n")
    write(path, text)
    print("patched: " + os.path.relpath(path, ROOT))


def main():
    config = find_one("ExteraConfig.kt")
    appearance = find_one("AppearancePreferencesActivity.kt")
    glass = find_one("QrGlass.java")
    xml_en = find_one("extera.xml", parent="values", must_contain="src/main/res/")
    xml_ru = find_one("extera.xml", parent="values-ru", must_contain="src/main/res/")

    act_pkg = package_of(appearance)
    views_path = os.path.join(os.path.dirname(appearance), "GlassSettingsViews.kt")
    write(views_path, VIEWS_KT.replace("__ACT_PKG__", act_pkg))
    print("written: " + os.path.relpath(views_path, ROOT))

    patch(config, "glassSheenSide", [
        ("var glassMessageMenu by BooleanPref(true)",
         "var glassMessageMenu by BooleanPref(true)\n"
         "var glassOutlineColor by IntegerPref(-1)\n"
         "var glassSheenSide by IntegerPref(2)\n"
         "var glassSheenWidth by IntegerPref(100)"),
    ])

    replace_between(
        glass, "sheenRampH",
        "    /** The sheen over the top of r, inside the caller's clip of the glass shape. */",
        "    // ---- the outline (rounded rects, Android 10+)",
        SHEEN_BLOCK)
    patch(glass, "rimBakedColor", [
        ("    private static int rimVersion = -1;",
         "    private static int rimVersion = -1;\n"
         "    private static int rimBakedColor = 0xFFFFFFFF;\n\n"
         "    /** The outline's color from the settings (opaque). */\n"
         "    private static int rimColor() {\n"
         "        return ExteraConfig.getGlassOutlineColor() | 0xFF000000;\n"
         "    }"),
        ("if (rimVersion == RimTune.version) return;\n        rimVersion = RimTune.version;",
         "final int rimColor = rimColor();\n"
         "        if (rimVersion == RimTune.version && rimBakedColor == rimColor) return;\n"
         "        rimVersion = RimTune.version;\n"
         "        rimBakedColor = rimColor;"),
        ("white.setColor(Color.WHITE);", "white.setColor(rimColor());"),
    ])

    patch(appearance, "GLASS_SHEEN_SIDE", [
        ("NEW_PLAYER_STYLE;",
         "NEW_PLAYER_STYLE,\n        GLASS_PREVIEW,\n        GLASS_OUTLINE_COLOR,\n        GLASS_SHEEN_SIDE,\n        GLASS_SHEEN_WIDTH;"),
        ("    private var fabShapeCell: FabShapeCell? = null",
         "    private var fabShapeCell: FabShapeCell? = null\n"
         "    private var glassPreviewCell: GlassPreviewCell? = null\n"
         "    private var glassColorCell: GlassColorCell? = null\n"
         "    private var glassSideCell: GlassSideCell? = null"),
        ("        fabShapeCell = object : FabShapeCell(context) {",
         "        glassPreviewCell = GlassPreviewCell(context)\n"
         "        glassColorCell = GlassColorCell(context) { glassPreviewCell?.invalidate() }\n"
         "        glassSideCell = GlassSideCell(context) { glassPreviewCell?.invalidate() }\n"
         "        fabShapeCell = object : FabShapeCell(context) {"),
        ("        items.add(UItem.asHeader(getString(R.string.BlurOptions)))",
         "        items.add(UItem.asHeader(getString(R.string.BlurOptions)))\n"
         "        items.add(UItem.asCustom(AppearanceItem.GLASS_PREVIEW.id, glassPreviewCell))"),
        ('value = glassOutlineStyles[glassOutlineStyle.ordinal], linkAlias = "glassOutlineStyle"))',
         'value = glassOutlineStyles[glassOutlineStyle.ordinal], linkAlias = "glassOutlineStyle"))\n'
         "        items.add(UItem.asCustom(AppearanceItem.GLASS_OUTLINE_COLOR.id, glassColorCell))\n"
         "        items.add(UItem.asCustom(AppearanceItem.GLASS_SHEEN_SIDE.id, glassSideCell))\n"
         "        items.add(createGlassSheenWidthItem())"),
        ("    private fun createSectionRadiusSliderItem(): UItem {",
         "    private fun createGlassSheenWidthItem(): UItem {\n"
         "        val item = UItem.asIntSlideView(1, 0, glassSheenWidth.coerceIn(0, 100), 100, this::formatGlassPercent) { value ->\n"
         "            glassSheenWidth = value\n"
         "            glassPreviewCell?.invalidate()\n"
         "        }\n"
         "        item.id = AppearanceItem.GLASS_SHEEN_WIDTH.id\n"
         "        item.text = getString(R.string.GlassSheenWidth)\n"
         "        return item\n"
         "    }\n\n"
         "    private fun formatGlassPercent(value: Int): CharSequence = \"$value%\"\n\n"
         "    private fun createSectionRadiusSliderItem(): UItem {"),
    ])

    patch(xml_en, "GlassSheenWidth", [("</resources>", STRINGS_EN + "</resources>")])
    patch(xml_ru, "GlassSheenWidth", [("</resources>", STRINGS_RU + "</resources>")])
    print("done")


if __name__ == "__main__":
    main()
