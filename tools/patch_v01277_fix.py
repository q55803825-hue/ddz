#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
def rep(file,old,new):
 p=base/file; s=p.read_text(encoding='utf-8')
 if old not in s: raise SystemExit('missing expected source block: '+file)
 p.write_text(s.replace(old,new,1),encoding='utf-8')
# Third slot must use the same 2048x930 coordinate system as slots 1 and 2.
rep('CardImageRecognizer.kt',
'''                 floatArrayOf(332f/1830f,74f/830f,372f/1830f,116f/830f),
                 floatArrayOf(340f/2048f,34f/930f,370f/2048f,116f/830f))''',
'''                 floatArrayOf(344f/2048f,64f/930f,365f/2048f,84f/930f),
                 floatArrayOf(340f/2048f,34f/930f,370f/2048f,84f/930f))''')
# Strict bottom-only Joker match; leave general hand/opponent Joker logic unchanged.
rep('CardTemplateMatcher.kt',
'''        val tight=Bitmap.createBitmap(glyph,minX,minY,bw,bh)
        return try{matchJoker(tight)}finally{tight.recycle()}
    }
''',
'''        val tight=Bitmap.createBitmap(glyph,minX,minY,bw,bh)
        return try {
            val candidate = normalize(tight)
            val jokerTemplates = templates.filter { it.rank == "大" || it.rank == "小" }
            val scores = jokerTemplates.groupBy { it.rank }.mapValues { (_, variants) ->
                variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
            }.toList().sortedByDescending { it.second }
            val best = scores.firstOrNull() ?: return null
            val second = scores.getOrNull(1)?.second ?: 0f
            if (best.second < 0.62f || best.second - second < 0.08f) return null
            when {
                candidate.redRatio >= 0.25f -> "大"
                candidate.redRatio < 0.08f -> "小"
                else -> null
            }
        } finally { tight.recycle() }
    }
''')
# The in-app log must never accept legacy opponent scan/ledger diagnostics.
rep('CaptureService.kt',
'''    private fun bottomRecognitionLog(message: String) {
        val prefs = getSharedPreferences("own_hand_debug", MODE_PRIVATE)''',
'''    private fun bottomRecognitionLog(message: String) {
        if (!(message.startsWith("第") || message.startsWith("三张底牌") || message.startsWith("底牌未") || message.startsWith("本次未取得"))) return
        val prefs = getSharedPreferences("own_hand_debug", MODE_PRIVATE)''')
print('applied v0.12.77 bottom-card false-Joker and third-slot fixes')
