#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1])
base=root/'app/src/main/java/com/example/doudizhucounter'
p=base/'CardTemplateMatcher.kt'; s=p.read_text(encoding='utf-8')
s=s.replace('    private val bottomRankTemplates: List<Template>\n','    private val bottomRankTemplates: List<Template>\n    private val bottomJokerTemplates: List<Template>\n',1)
needle='require(opponentJokerTemplates.any { it.rank == "大" } && opponentJokerTemplates.any { it.rank == "小" }) {\n    "Opponent Joker sample bank incomplete"\n}\n'
insert=needle+'''        val bottomJokerNames = context.assets.list("bottom_joker_templates")?.filter { it.endsWith(".png") } ?: emptyList()
        bottomJokerTemplates = bottomJokerNames.mapNotNull { name ->
            val rank = name.substringBefore('.')
            if (rank !in setOf("大", "小")) return@mapNotNull null
            try {
                val bitmap = context.assets.open("bottom_joker_templates/$name").use { android.graphics.BitmapFactory.decodeStream(it) } ?: return@mapNotNull null
                val normalized = normalize(bitmap); bitmap.recycle()
                if (normalized.pixels.count { it != 0 } < 20) null else Template(rank, normalized)
            } catch (_: Exception) { null }
        }
        require(bottomJokerTemplates.any { it.rank == "大" } && bottomJokerTemplates.any { it.rank == "小" }) {
            "Bottom-card Joker sample bank incomplete"
        }
'''
if needle not in s: raise SystemExit('missing opponent init')
s=s.replace(needle,insert,1)
start=s.index('    /** Bottom-card Joker matcher:')
end=s.index('    /** Dedicated big/small joker matching;',start)
method='''    /** Bottom-card-only Joker templates cropped from the user's two confirmed repository screenshots. */
    fun matchBottomJoker(glyph: Bitmap): String? {
        if (glyph.width < 5 || glyph.height < 12) return null
        val candidate = normalize(glyph)
        if (candidate.pixels.count { it != 0 } < 20) return null
        val scores = bottomJokerTemplates.groupBy { it.rank }.mapValues { (_, variants) ->
            variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
        }
        val big = scores["大"] ?: 0f
        val small = scores["小"] ?: 0f
        val winner = if (big >= small) "大" else "小"
        val best = maxOf(big, small)
        val second = minOf(big, small)
        if (best < 0.48f || best - second < 0.035f) return null
        // The confirmed samples encode the same rule: coloured/red vertical letters = big;
        // monochrome black/white vertical letters = small. Never borrow opponent templates.
        return when {
            winner == "大" && candidate.redRatio >= 0.18f -> "大"
            winner == "小" && candidate.redRatio <= 0.10f -> "小"
            else -> null
        }
    }

    /** Conservative shape gate: several separated ink bands indicate stacked J-O-K-E-R letters. */
    fun isBottomJokerCandidate(glyph: Bitmap): Boolean {
        if (glyph.width < 5 || glyph.height < 18) return false
        val px = IntArray(glyph.width * glyph.height)
        glyph.getPixels(px, 0, glyph.width, 0, 0, glyph.width, glyph.height)
        val active = BooleanArray(glyph.height)
        for (y in 0 until glyph.height) {
            var count = 0
            for (x in 0 until glyph.width) {
                val c = px[y * glyph.width + x]
                val r = Color.red(c); val g = Color.green(c); val b = Color.blue(c)
                val lum = (r + g + b) / 3
                if (lum < 150 || (r > 95 && r > g * 1.28f && r > b * 1.20f)) count++
            }
            active[y] = count >= 1
        }
        var bands = 0; var inBand = false
        for (y in active.indices) {
            if (active[y] && !inBand) { bands++; inBand = true }
            if (!active[y]) inBand = false
        }
        return bands >= 3 && glyph.height.toFloat() / glyph.width.coerceAtLeast(1) >= 1.35f
    }

'''
s=s[:start]+method+s[end:]
p.write_text(s,encoding='utf-8')

p=base/'CardImageRecognizer.kt'; s=p.read_text(encoding='utf-8')
old='''            val jokerRank = try { matcher.matchBottomJoker(jokerBitmap) } finally { jokerBitmap.recycle() }
            val rankMatch = if (jokerRank == null) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }
'''
new='''            val jokerCandidate = matcher.isBottomJokerCandidate(jokerBitmap)
            val jokerRank = try { matcher.matchBottomJoker(jokerBitmap) } finally { jokerBitmap.recycle() }
            // A likely stacked JOKER glyph must never fall through to ordinary J/9 matching.
            val rankMatch = if (jokerRank == null && !jokerCandidate) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }
'''
if old not in s: raise SystemExit('missing bottom fallback')
s=s.replace(old,new,1)
s=s.replace('''                else -> "王牌模板未命中且普通点数未通过0.520置信度/0.020分差门槛"
''','''                else -> if (jokerCandidate) "疑似竖排王字母但样板未能确认，禁止按普通点数识别" else "王牌样板未命中且普通点数未通过原有门槛"
''',1)
p.write_text(s,encoding='utf-8')

p=root/'app/build.gradle.kts'; s=p.read_text(encoding='utf-8')
if 'versionName = "0.12.79"' not in s or 'versionCode = 186' not in s: raise SystemExit('version baseline mismatch')
p.write_text(s.replace('versionName = "0.12.79"','versionName = "0.12.80"').replace('versionCode = 186','versionCode = 187'),encoding='utf-8')
p=base/'MainActivity.kt'; s=p.read_text(encoding='utf-8')
if '斗地主记牌器 0.12.79' not in s: raise SystemExit('visible version baseline mismatch')
p.write_text(s.replace('斗地主记牌器 0.12.79','斗地主记牌器 0.12.80'),encoding='utf-8')
(root/'CHANGELOG-v0.12.80.txt').write_text('''斗地主记牌器 v0.12.80（versionCode 187）
- 底牌大小王使用独立 bottom_joker_templates 样板库，样板从仓库确认的小王/大王原图左侧竖排 JOKER 字母裁剪。
- 底牌王识别不复用 card_templates 或 opponent_joker_templates。
- 对疑似竖排 JOKER 字形，若专用样板无法确认则保持未识别，不再回退为普通 J/9。
- 普通点数原有 0.520 置信度、0.020 分差门槛保持不变。
- 仅修改底牌识别；手牌、上下家识别路径和样板不变。
- APP显示版本0.12.80，versionCode 187。
''',encoding='utf-8')
