from pathlib import Path
import sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
matcher=base/'CardTemplateMatcher.kt'; s=matcher.read_text()
anchor='    /** Match one isolated suit glyph against four real-game suit samples. */\n'
method='''    /** Bottom-card-only rank matcher. It reuses proven hand-rank glyph templates,\n     * but has its own scoring gate and never changes the general hand/opponent OCR.\n     * 3 is an open glyph; 9 has one enclosed counter in the calibrated mini-card font. */\n    fun matchBottomRank(glyph: Bitmap, minConfidence: Float = 0.52f, minMargin: Float = 0.02f): Match? {\n        if (templates.isEmpty()) return null\n        val candidate = normalize(glyph)\n        val rankTemplates = templates.filter { it.rank !in setOf("大", "小") }\n        val scores = rankTemplates.map { template ->\n            var score = similarity(candidate.pixels, template.normalized.pixels)\n            if (template.rank == "3") score += if (candidate.holes == 0) 0.12f else -0.18f\n            if (template.rank == "9") score += if (candidate.holes >= 1) 0.12f else -0.18f\n            template to score\n        }.groupBy { it.first.rank }.mapValues { (_, variants) -> variants.maxOf { it.second } }\n            .toList().sortedByDescending { it.second }\n        val best = scores.firstOrNull() ?: return null\n        val second = scores.getOrNull(1)?.second ?: 0f\n        val margin = best.second - second\n        if (best.second < minConfidence || margin < minMargin) return null\n        return Match(best.first, best.second, margin)\n    }\n\n    /** Bottom-card-only suit entry point; kept separate from other OCR call sites. */\n    fun matchBottomSuit(glyph: Bitmap): String? = matchSuit(glyph, 0.01f, true)\n\n'''
if anchor not in s: raise SystemExit('matcher anchor missing')
s=s.replace(anchor,method+anchor,1); matcher.write_text(s)
rec=base/'CardImageRecognizer.kt'; s=rec.read_text()
if 'matcher.match(rankBitmap,0.52f,0.02f)' not in s: raise SystemExit('bottom rank call missing')
s=s.replace('matcher.match(rankBitmap,0.52f,0.02f)','matcher.matchBottomRank(rankBitmap,0.52f,0.02f)',1)
s=s.replace('matcher.matchSuit(suitBitmap,0.01f,true)','matcher.matchBottomSuit(suitBitmap)',1)
rec.write_text(s)
g=root/'app/build.gradle.kts'; t=g.read_text()
if 'versionName = "0.12.53"' not in t or 'versionCode = 160' not in t: raise SystemExit('wrong baseline version')
t=t.replace('versionCode = 160','versionCode = 163',1).replace('versionName = "0.12.53"','versionName = "0.12.56"',1); g.write_text(t)
m=base/'MainActivity.kt'; t=m.read_text()
if '斗地主记牌器 0.12.53' not in t: raise SystemExit('version label mismatch')
m.write_text(t.replace('斗地主记牌器 0.12.53','斗地主记牌器 0.12.56',1))
print('v0.12.56 bottom-only rank/suit entry points added; general OCR unchanged')
