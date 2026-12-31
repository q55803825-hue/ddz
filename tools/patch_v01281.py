#!/usr/bin/env python3
"""Patch v0.12.80 into v0.12.81; only bottom-card Joker handling changes."""
from pathlib import Path
import sys
root = Path(sys.argv[1]).resolve()

gradle = root / 'app/build.gradle.kts'
s = gradle.read_text()
if 'versionCode = 187' not in s or 'versionName = "0.12.80"' not in s:
    raise SystemExit('Expected exact v0.12.80 version metadata before patch')
gradle.write_text(s.replace('versionCode = 187', 'versionCode = 188').replace('versionName = "0.12.80"', 'versionName = "0.12.81"'))

main = root / 'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'
s = main.read_text()
if '斗地主记牌器 0.12.80' not in s:
    raise SystemExit('Expected in-app version label 0.12.80')
main.write_text(s.replace('斗地主记牌器 0.12.80', '斗地主记牌器 0.12.81', 1))

rec = root / 'app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt'
s = rec.read_text()
old = '''            Slot(floatArrayOf(311f/2048f,34f/930f,337f/2048f,64f/930f),
                 floatArrayOf(313f/2048f,64f/930f,332f/2048f,82f/930f),
                 floatArrayOf(311f/2048f,34f/930f,337f/2048f,82f/930f)),
            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(344f/2048f,64f/930f,365f/2048f,84f/930f),
                 floatArrayOf(340f/2048f,34f/930f,370f/2048f,84f/930f))'''
new = '''            // Slot 2 small Joker: isolate the black vertical JOKER strip from adjacent artwork.
            Slot(floatArrayOf(311f/2048f,34f/930f,337f/2048f,64f/930f),
                 floatArrayOf(313f/2048f,64f/930f,332f/2048f,82f/930f),
                 floatArrayOf(311f/2048f,34f/930f,326f/2048f,124f/930f)),
            // Slot 3 big Joker: isolate the red vertical JOKER strip.
            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(344f/2048f,64f/930f,365f/2048f,84f/930f),
                 floatArrayOf(343f/2048f,34f/930f,361f/2048f,124f/930f))'''
if old not in s:
    raise SystemExit('Bottom-card slot block did not match expected v0.12.80 source')
rec.write_text(s.replace(old, new, 1))
s = rec.read_text()
old_first_joker = 'floatArrayOf(278f/2048f,34f/930f,305f/2048f,82f/930f)'
new_first_joker = 'floatArrayOf(278f/2048f,34f/930f,293f/2048f,124f/930f)'
if old_first_joker not in s:
    raise SystemExit('First bottom-card Joker ROI did not match expected v0.12.80 source')
rec.write_text(s.replace(old_first_joker, new_first_joker, 1))
s = rec.read_text()

s = rec.read_text()
old_joker_call = 'val jokerRank = try { matcher.matchBottomJoker(jokerBitmap) } finally { jokerBitmap.recycle() }'
new_joker_call = 'val jokerRank = try { if (jokerCandidate) matcher.matchBottomJoker(jokerBitmap) else null } finally { jokerBitmap.recycle() }'
if old_joker_call not in s:
    raise SystemExit('Bottom Joker match call did not match expected v0.12.80 source')
rec.write_text(s.replace(old_joker_call, new_joker_call, 1))

matcher = root / 'app/src/main/java/com/example/doudizhucounter/CardTemplateMatcher.kt'
s = matcher.read_text()
start = s.index('    /** Conservative shape gate: several separated ink bands indicate stacked J-O-K-E-R letters. */')
end = s.index('\n    /** Dedicated big/small joker matching;', start)
replacement = '''    /**
     * Bottom-card-only stacked JOKER gate. The five printed letters can touch at
     * mini-card resolution, so counting separated horizontal bands is unreliable.
     * Require a dense, very tall ink bounding box occupying most of the dedicated
     * narrow vertical-letter ROI. A normal J plus its suit pip is much shorter.
     */
    fun isBottomJokerCandidate(glyph: Bitmap): Boolean {
        if (glyph.width < 5 || glyph.height < 30) return false
        val px = IntArray(glyph.width * glyph.height)
        glyph.getPixels(px, 0, glyph.width, 0, 0, glyph.width, glyph.height)
        var minX = glyph.width; var minY = glyph.height
        var maxX = -1; var maxY = -1; var inkCount = 0
        for (y in 0 until glyph.height) for (x in 0 until glyph.width) {
            val c = px[y * glyph.width + x]
            val r = Color.red(c); val g = Color.green(c); val b = Color.blue(c)
            val lum = (r + g + b) / 3
            if (lum < 150 || (r > 95 && r > g * 1.28f && r > b * 1.20f)) {
                inkCount++
                minX = minOf(minX, x); minY = minOf(minY, y)
                maxX = maxOf(maxX, x); maxY = maxOf(maxY, y)
            }
        }
        if (maxX < minX || maxY < minY || inkCount < 70) return false
        val inkWidth = maxX - minX + 1
        val inkHeight = maxY - minY + 1
        if (inkHeight < glyph.height * 0.68f ||
            inkHeight.toFloat() / inkWidth.coerceAtLeast(1) < 3.0f) return false
        // A narrow crop can also contain a tall ordinary rank-plus-suit pair (e.g. 4♣).
        // Require coarse whole-word template resemblance before suppressing rank fallback.
        val candidate = normalize(glyph)
        val bestTemplateScore = bottomJokerTemplates.maxOfOrNull {
            similarity(candidate.pixels, it.normalized.pixels)
        } ?: return false
        return bestTemplateScore >= 0.55f
    }
'''
matcher.write_text(s[:start] + replacement + s[end:])

(root / 'CHANGELOG-v0.12.81.txt').write_text('''斗地主记牌器 v0.12.81（versionCode 188）
- 修正底牌大小王专用样板裁剪：从仓库确认的小王/大王原图中准确裁出左侧竖排 JOKER 字母；小王黑白字母、大王彩色字母。
- 扩大底牌专用竖排 JOKER ROI，覆盖完整五个字母；各位置使用窄区域，排除相邻普通牌图案。
- 改用竖排字母实际墨迹边界判断疑似王，不再依赖会把相连字母合并成单条的分段数。
- 疑似王样板不能确认时仍保持未识别，不回退为普通 J/9；普通点数阈值不降低。
- 仅修改底牌大小王样板、底牌 Joker ROI 与候选判断；自己的手牌、上下家识别及其样板不变。
- APP 显示版本 0.12.81，versionCode 188。
''')

g = gradle.read_text(); m = main.read_text(); r = rec.read_text(); c = matcher.read_text()
assert 'versionCode = 188' in g and 'versionName = "0.12.81"' in g
assert '斗地主记牌器 0.12.81' in m
assert 'floatArrayOf(278f/2048f,34f/930f,293f/2048f,124f/930f)' in r
assert 'floatArrayOf(311f/2048f,34f/930f,326f/2048f,124f/930f)' in r
assert 'floatArrayOf(343f/2048f,34f/930f,361f/2048f,124f/930f)' in r
assert r.count('Slot(floatArrayOf(') == 3
assert 'bestTemplateScore >= 0.55f' in c
print('Patched v0.12.81: bottom Joker only; own-hand and opponent recognition paths untouched.')
