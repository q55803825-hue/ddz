from pathlib import Path
import sys
r=Path(sys.argv[1])

f=r/'app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt'
s=f.read_text()
old='''            // A likely stacked JOKER glyph must never fall through to ordinary J/9 matching.
            val rankMatch = if (jokerRank == null && !jokerCandidate) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }'''
new='''            // Only a positively matched Joker is a Joker. A merely tall/ambiguous
            // candidate (for example 4♣ whose rank and suit sit close together) must
            // still be allowed through the ordinary rank matcher.
            val rankMatch = if (jokerRank == null) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }'''
assert old in s, 'Joker candidate suppression block not found'
s=s.replace(old,new,1)
s=s.replace('''else -> if (jokerCandidate) "疑似竖排王字母但样板未能确认，禁止按普通点数识别" else "王牌样板未命中且普通点数未通过原有门槛"''',
'''else -> if (jokerCandidate) "疑似竖排王候选未命中；普通点数也未通过匹配门槛" else "王牌样板未命中且普通点数未通过原有门槛"''',1)
f.write_text(s)

f=r/'app/src/main/java/com/example/doudizhucounter/CardTemplateMatcher.kt'
s=f.read_text()
start=s.index('    fun matchBottomRank(')
end=s.index('    /** Bottom-card suit match', start)
new_method='''    fun matchBottomRank(glyph: Bitmap, minConfidence: Float = 0.52f, minMargin: Float = 0.02f): Match? {
        if (templates.isEmpty()) return null
        val nativeCandidate = normalize(glyph)
        val enlarged = Bitmap.createScaledBitmap(glyph, (glyph.width * 3).coerceAtLeast(1),
            (glyph.height * 3).coerceAtLeast(1), true)
        val enlargedCandidate = try { normalize(enlarged) } finally { enlarged.recycle() }
        // Mini-card rank glyphs are small: compare native and antialiased 3x crops.
        // Keep the original confidence and margin gates to avoid speculative guesses.
        val candidates = listOf(nativeCandidate, enlargedCandidate)
        val rankTemplates = templates.filter { it.rank !in setOf("大", "小", "8") } + bottomRankTemplates
        val scores = rankTemplates.map { template ->
            val score = candidates.maxOf { candidate ->
                var value = similarity(candidate.pixels, template.normalized.pixels)
                if (template.rank == "3") value += if (candidate.holes == 0) 0.12f else -0.18f
                if (template.rank == "9") value += if (candidate.holes >= 1) 0.12f else -0.18f
                value
            }
            template to score
        }.groupBy { it.first.rank }.mapValues { (_, variants) -> variants.maxOf { it.second } }
            .toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        val second = scores.getOrNull(1)?.second ?: 0f
        val margin = best.second - second
        if (best.second < minConfidence || margin < minMargin) return null
        return Match(best.first, best.second, margin)
    }

'''
s=s[:start]+new_method+s[end:]
f.write_text(s)

f=r/'app/build.gradle.kts'
s=f.read_text()
assert 'versionCode = 193' in s and 'versionName = "0.12.86"' in s
s=s.replace('versionCode = 193','versionCode = 194',1).replace('versionName = "0.12.86"','versionName = "0.12.87"',1)
f.write_text(s)
f=r/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'
s=f.read_text()
assert '斗地主记牌器 0.12.86' in s
f.write_text(s.replace('斗地主记牌器 0.12.86','斗地主记牌器 0.12.87',1))
(r/'CHANGELOG-v0.12.87.txt').write_text('斗地主记牌器 v0.12.87（versionCode 194）\\n- 修复底牌识别中疑似王候选误拦截普通点数的问题。\\n- 底牌普通点数同时比较原始小图与抗锯齿3倍放大图，保持原有置信度/分差门槛。\\n- 不改变自己的手牌识别、上家/下家识别和大小王联动规则。\\n')
(r/'底牌点数识别修复说明-v0.12.87.txt').write_text('只有王样板真正确认成大王或小王时才跳过普通点数识别；疑似竖排王候选未命中时仍允许普通点数匹配，避免4♣等普通牌被拦截。普通底牌点数同时比较原始ROI与抗锯齿3倍ROI，仍保持原有最低置信度0.52、分差0.02。版本0.12.87 / versionCode 194。\\n')
print('PATCH_OK')
