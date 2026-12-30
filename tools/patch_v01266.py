from pathlib import Path
import sys
root = Path(sys.argv[1])
base = root / 'app/src/main/java/com/example/doudizhucounter'
recognizer = base / 'CardImageRecognizer.kt'
gradle = root / 'app/build.gradle.kts'
main = base / 'MainActivity.kt'
r = recognizer.read_text(encoding='utf-8')
old = '''        return try {
            val found = recognizeSuitsWithPositions(strip, 0.06f, 0.58f)
            if (found.size == 1) found.single().suit else null
        } finally {
            strip.recycle()
        }
    }

    fun recognizeSuitsWithPositions(source: Bitmap, minCenterYFraction: Float = 0.34f, maxHeightFraction: Float = 0.48f): List<SuitDetection> {
'''
new = '''        return try {
            // Same dedicated bottom-card suit bank as the three original bottom cards.
            // Isolate the glyph, enlarge it 3x, then compare; do not use the unrelated small suit bank.
            val found = recognizeSuitsWithPositions(strip, 0.06f, 0.58f, useBottomTemplates = true)
            if (found.size == 1) found.single().suit else null
        } finally {
            strip.recycle()
        }
    }

    fun recognizeSuitsWithPositions(
        source: Bitmap,
        minCenterYFraction: Float = 0.34f,
        maxHeightFraction: Float = 0.48f,
        useBottomTemplates: Boolean = false
    ): List<SuitDetection> {
'''
if old not in r: raise SystemExit('recognizeSuitBelowRank call/signature anchor missing')
r = r.replace(old, new, 1)
r = r.replace('mapNotNull { component -> classifySuitShape(component)?.let { SuitDetection(component.rect.centerX(), it) } }',
              'mapNotNull { component -> classifySuitShape(component, useBottomTemplates)?.let { SuitDetection(component.rect.centerX(), it) } }', 1)
old2 = '''    private fun classifySuitShape(c: Component): String? {
        val w = c.rect.width(); val h = c.rect.height()
        if (w < 5 || h < 6) return null
        val bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val pixels = IntArray(w * h) { i ->
            when (c.pixels[i]) {
                2 -> Color.RED
                1 -> Color.BLACK
                else -> Color.WHITE
            }
        }
        bitmap.setPixels(pixels, 0, w, 0, 0, w, h)
        return try { matcher.matchSuit(bitmap) } finally { bitmap.recycle() }
    }
'''
new2 = '''    private fun classifySuitShape(c: Component, useBottomTemplates: Boolean = false): String? {
        val w = c.rect.width(); val h = c.rect.height()
        if (w < 5 || h < 6) return null
        val bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val pixels = IntArray(w * h) { i ->
            when (c.pixels[i]) {
                2 -> Color.RED
                1 -> Color.BLACK
                else -> Color.WHITE
            }
        }
        bitmap.setPixels(pixels, 0, w, 0, 0, w, h)
        if (!useBottomTemplates) return try { matcher.matchSuit(bitmap) } finally { bitmap.recycle() }
        val enlarged = Bitmap.createScaledBitmap(bitmap, w * 3, h * 3, true)
        bitmap.recycle()
        return try { matcher.matchBottomSuit(enlarged) } finally { enlarged.recycle() }
    }
'''
if old2 not in r: raise SystemExit('classifySuitShape anchor missing')
r = r.replace(old2, new2, 1)
recognizer.write_text(r, encoding='utf-8')
g = gradle.read_text(encoding='utf-8')
if 'versionName = "0.12.64"' not in g or 'versionCode = 171' not in g:
    raise SystemExit('Unexpected v0.12.64 baseline')
g = g.replace('versionName = "0.12.64"', 'versionName = "0.12.66"', 1).replace('versionCode = 171', 'versionCode = 173', 1)
gradle.write_text(g, encoding='utf-8')
m = main.read_text(encoding='utf-8')
if '0.12.64' not in m: raise SystemExit('MainActivity v0.12.64 label missing')
main.write_text(m.replace('0.12.64', '0.12.66', 1), encoding='utf-8')
assert 'useBottomTemplates = true' in r and 'matcher.matchBottomSuit(enlarged)' in r
print('Patched v0.12.66: opponent suit glyph is isolated, enlarged 3x, and compared with the same bottom_suit_templates bank used for original bottom cards; all other OCR paths remain unchanged.')

# v0.12.66 build trigger
