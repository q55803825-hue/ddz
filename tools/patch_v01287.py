from pathlib import Path
import sys
r=Path(sys.argv[1])

# 1) A failed/ambiguous Joker candidate must NOT suppress ordinary-rank recognition.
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

# 2) For mini bottom-card ranks, compare native and antialiased enlarged crops.
# Keep the original confidence and margin gates; do not weaken global or own-hand OCR.
f=r/'app/src/main/java/com/example/doudizhucounter/CardTemplateMatcher.kt'
s=f.read_text()
old='''        val candidate = normalize(glyph)
        // The first mini-card 8 has its own real-game glyph sample. Keep it
        // isolated from full-size hand templates; all other ranks retain the
        // previously verified template bank.
        val rankTemplates = templates.filter { it.rank !in setOf("大", "小", "8") } + bottomRankTemplates
        val scores = rankTemplates.map { template ->
            var score = similarity(candidate.pixels, template.normalized.pixels)
            if (template.rank == "3") score += if (candidate.holes == 0) 0.12f else -0.18f
            if (template.rank == "9") score += if (candidate.holes >= 1) 0.12f else -0.18f
            template to score
        }.groupBy { it.first.rank }.mapValues { (_, values) -> values.maxOf { it.second } }
            .toList().sortedByDescending { it.second }'''
new='''        val nativeCandidate = normalize(glyph)
        val enlarged = Bitmap.createScaledBitmap(glyph, (glyph.width * 3).coerceAtLeast(1),
            (glyph.height * 3).coerceAtLeast(1), true)
        val enlargedCandidate = try { normalize(enlarged) } finally { enlarged.recycle() }
        // Mini-card rank glyphs are only a few dozen pixels high. Compare both the
        // native crop and an antialiased 3x crop to reduce aliasing-related misses,
        // without changing the confidence/margin acceptance gates.
        val candidates = listOf(nativeCandidate, enlargedCandidate)
        // The first mini-card 8 has its own real-game glyph sample. Keep it
        // isolated from full-size hand templates; all other ranks retain the
        // previously verified template bank.
        val rankTemplates = templates.filter { it.rank !in setOf("大", "小", "8") } + bottomRankTemplates
        val scores = rankTemplates.map { template ->
            val score = candidates.maxOf { candidate ->
                var value = similarity(candidate.pixels, template.normalized.pixels)
                if (template.rank == "3") value += if (candidate.holes == 0) 0.12f else -0.18f
                if (template.rank == "9") value += if (candidate.holes >= 1) 0.12f else -0.18f
                value
            }
            template to score
        }.groupBy { it.first.rank }.mapValues { (_, values) -> values.maxOf { it.second } }
            .toList().sortedByDescending { it.second }'''
assert old in s, 'bottom rank matcher block not found'
s=s.replace(old,new,1)
f.write_text(s)

# 3) Bump both app-visible and internal version.
f=r/'app/build.gradle.kts'
s=f.read_text()
assert 'versionCode = 193' in s and 'versionName = "0.12.86"' in s
s=s.replace('versionCode = 193','versionCode = 194',1).replace('versionName = "0.12.86"','versionName = "0.12.87"',1)
f.write_text(s)
f=r/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'
s=f.read_text()
assert '斗地主记牌器 0.12.86' in s
f.write_text(s.replace('斗地主记牌器 0.12.86','斗地主记牌器 0.12.87',1))
(r/'CHANGELOG-v0.12.87.txt').write_text('斗地主记牌器 v0.12.87（versionCode 194）\\n- 修复底牌识别中“疑似王候选”误拦截普通点数的问题，只有王样板真正确认后才按大小王处理；避免草花4等普通牌被误屏蔽。\\n- 底牌普通点数同时比较原始小图与抗锯齿3倍放大图，保留原有置信度/分差门槛，重点改善小尺寸方块6等点数的漏识别。\\n- 仅调整底牌识别，不改变自己的手牌识别、上家/下家识别和大小王联动规则。\\n')
(r/'底牌点数识别修复说明-v0.12.87.txt').write_text('修复1：疑似竖排JOKER形态本身不再阻止普通点数识别。只有matchBottomJoker真正识别为大/小王时，才跳过普通点数识别。这样4♣等普通牌即使点数与花色靠近，也不会仅因疑似候选被直接丢弃。\\n修复2：底牌普通点数分别对原始ROI和抗锯齿3倍放大ROI评分，取每个点数模板的较高分；原有最低置信度0.52、分差0.02保持不变，不靠全面降低阈值猜牌。\\n版本0.12.87 / versionCode 194。\\n')
print('PATCH_OK')
