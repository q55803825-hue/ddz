#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
def sub(file, old, new):
 p=base/file; s=p.read_text(encoding='utf-8')
 if old not in s: raise SystemExit('source block missing: '+file)
 p.write_text(s.replace(old,new,1),encoding='utf-8')

sub('CardImageRecognizer.kt', '''        data class Slot(val rank: FloatArray, val suit: FloatArray)
        val slots = listOf(
            Slot(floatArrayOf(278f/2048f,34f/930f,305f/2048f,64f/930f),
                 floatArrayOf(282f/2048f,64f/930f,300f/2048f,82f/930f)),
            Slot(floatArrayOf(311f/2048f,34f/930f,337f/2048f,64f/930f),
                 floatArrayOf(313f/2048f,64f/930f,332f/2048f,82f/930f)),
            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(332f/1830f,74f/830f,372f/1830f,116f/830f))
        )
''','''        data class Slot(val rank: FloatArray, val suit: FloatArray, val joker: FloatArray)
        val slots = listOf(
            Slot(floatArrayOf(278f/2048f,34f/930f,305f/2048f,64f/930f),
                 floatArrayOf(282f/2048f,64f/930f,300f/2048f,82f/930f),
                 floatArrayOf(278f/2048f,34f/930f,305f/2048f,82f/930f)),
            Slot(floatArrayOf(311f/2048f,34f/930f,337f/2048f,64f/930f),
                 floatArrayOf(313f/2048f,64f/930f,332f/2048f,82f/930f),
                 floatArrayOf(311f/2048f,34f/930f,337f/2048f,82f/930f)),
            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(332f/1830f,74f/830f,372f/1830f,116f/830f),
                 floatArrayOf(340f/2048f,34f/930f,370f/2048f,116f/830f))
        )
''')
sub('CardImageRecognizer.kt', '''            val rankBitmap=cropBox(slot.rank)
            val rankMatch=try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            val suitBitmap=cropBox(slot.suit)
            val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap, suitBitmap.width*3, suitBitmap.height*3, true)
            suitBitmap.recycle()
            val suit=try { matcher.matchBottomSuit(enlargedSuit) } finally { enlargedSuit.recycle() }
            BottomCardDetection(index+1,rankMatch?.rank,suit,rankMatch?.confidence ?: 0f)
''','''            val rankBitmap=cropBox(slot.rank)
            // Mini-card JOKER is a vertical word extending through the rank/suit strip.
            val jokerBitmap=cropBox(slot.joker)
            val jokerRank = try { matcher.matchBottomJoker(jokerBitmap) } finally { jokerBitmap.recycle() }
            val rankMatch = if (jokerRank == null) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }
            val rank = jokerRank ?: rankMatch?.rank
            val suit = if (rank == "大" || rank == "小") null else {
                val suitBitmap=cropBox(slot.suit)
                val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap, suitBitmap.width*3, suitBitmap.height*3, true)
                suitBitmap.recycle()
                try { matcher.matchBottomSuit(enlargedSuit) } finally { enlargedSuit.recycle() }
            }
            BottomCardDetection(index+1,rank,suit,rankMatch?.confidence ?: if (jokerRank != null) 1f else 0f)
''')
sub('CardTemplateMatcher.kt', '''    /** Dedicated big/small joker matching; ordinary rank templates are excluded. */
    fun matchJoker(glyph: Bitmap): String? {
''','''    /** Bottom-card Joker matcher: require a narrow, tall, ink-bearing vertical word. */
    fun matchBottomJoker(glyph: Bitmap): String? {
        if (glyph.width < 5 || glyph.height < 8) return null
        val px=IntArray(glyph.width*glyph.height)
        glyph.getPixels(px,0,glyph.width,0,0,glyph.width,glyph.height)
        val border=mutableListOf<Int>()
        for(x in 0 until glyph.width){border.add(px[x]);border.add(px[(glyph.height-1)*glyph.width+x])}
        for(y in 0 until glyph.height){border.add(px[y*glyph.width]);border.add(px[y*glyph.width+glyph.width-1])}
        val bg=border.map{(Color.red(it)+Color.green(it)+Color.blue(it))/3}.sorted().let{it[it.size/2]}
        fun ink(c:Int):Boolean {
            val r=Color.red(c);val g=Color.green(c);val b=Color.blue(c);val lum=(r+g+b)/3
            return kotlin.math.abs(lum-bg)>48 || (r>95 && r>g*1.28 && r>b*1.20)
        }
        var minX=glyph.width;var minY=glyph.height;var maxX=-1;var maxY=-1;var count=0
        for(y in 0 until glyph.height) for(x in 0 until glyph.width) if(ink(px[y*glyph.width+x])){
            minX=minOf(minX,x);minY=minOf(minY,y);maxX=maxOf(maxX,x);maxY=maxOf(maxY,y);count++
        }
        if(count<20 || maxX<minX || maxY<minY) return null
        val bw=maxX-minX+1;val bh=maxY-minY+1
        if(bh.toFloat()/bw.coerceAtLeast(1)<1.5f) return null
        val tight=Bitmap.createBitmap(glyph,minX,minY,bw,bh)
        return try{matchJoker(tight)}finally{tight.recycle()}
    }

    /** Dedicated big/small joker matching; ordinary rank templates are excluded. */
    fun matchJoker(glyph: Bitmap): String? {
''')
sub('CardCounter.kt','data class TrackedBottomCard(val rank: String, val suit: String)','data class TrackedBottomCard(val rank: String, val suit: String?)')
sub('CardCounter.kt','''            if (candidates.isNotEmpty()) {
                val suit = detectedSuits.getOrNull(index).orEmpty()
                if (suit.isBlank()) {
                    actions.add("识别到点数$rank；对应底牌候选=${candidates.joinToString("、") { it.suit + it.rank }}；花色未识别，未消耗底牌身份、暂不高亮（花色未知）")
                } else {
                    val trackedIndex = trackedBottomCards.indexOfFirst { it.rank == rank && it.suit == suit }
                    if (trackedIndex >= 0) {
                        val exact = trackedBottomCards[trackedIndex]
                        blueHighlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                        actions.add("识别为$suit$rank；与底牌身份${exact.suit}${exact.rank}点数和花色都一致；已正常记账；已消耗该底牌身份；出牌记录第${index+1}张设置高蓝")
                    } else {
                        highlighted.add(index)
                        actions.add("识别为$suit$rank；点数与底牌候选一致但花色不一致；已正常记账；未消耗底牌身份；出牌记录第${index+1}张设置高绿")
                    }
                }
            }
''','''            if (candidates.isNotEmpty()) {
                val suit = detectedSuits.getOrNull(index).orEmpty()
                if (rank == "大" || rank == "小") {
                    val trackedIndex = trackedBottomCards.indexOfFirst { it.rank == rank && it.suit == null }
                    if (trackedIndex >= 0) {
                        blueHighlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                        actions.add("识别为${rank}王；与底牌${rank}王身份完全一致；已正常记账并消耗该底牌身份；出牌记录第${index+1}张设置高蓝")
                    }
                } else if (suit.isBlank()) {
                    actions.add("识别到点数$rank；对应底牌候选=${candidates.joinToString("、") { (it.suit ?: "") + it.rank }}；花色未识别，未消耗底牌身份、暂不高亮（花色未知）")
                } else {
                    val trackedIndex = trackedBottomCards.indexOfFirst { it.rank == rank && it.suit == suit }
                    if (trackedIndex >= 0) {
                        val exact = trackedBottomCards[trackedIndex]
                        blueHighlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                        actions.add("识别为$suit$rank；与底牌身份${exact.suit}${exact.rank}点数和花色都一致；已正常记账；已消耗该底牌身份；出牌记录第${index+1}张设置高蓝")
                    } else {
                        highlighted.add(index)
                        actions.add("识别为$suit$rank；点数与底牌候选一致但花色不一致；已正常记账；未消耗底牌身份；出牌记录第${index+1}张设置高绿")
                    }
                }
            }
''')
sub('CaptureService.kt','private var cachedBottomSuits: List<String> = emptyList()','private var cachedBottomSuits: List<String?> = emptyList()')
sub('CaptureService.kt','''                        val allConfirmed = cachedBottomDetections.size == 3 &&
                            cachedBottomDetections.all { it.rank != null && it.suit != null }
                        cachedBottomRanks = if (allConfirmed) cachedBottomDetections.sortedBy { it.slot }.map { it.rank!! } else emptyList()
                        cachedBottomSuits = if (allConfirmed) cachedBottomDetections.sortedBy { it.slot }.map { it.suit!! } else emptyList()
''','''                        val allConfirmed = cachedBottomDetections.size == 3 &&
                            cachedBottomDetections.all { it.rank != null && ((it.rank == "大" || it.rank == "小") || it.suit != null) }
                        cachedBottomRanks = if (allConfirmed) cachedBottomDetections.sortedBy { it.slot }.map { it.rank!! } else emptyList()
                        cachedBottomSuits = if (allConfirmed) cachedBottomDetections.sortedBy { it.slot }.map { it.suit } else emptyList()
''')
sub('CaptureService.kt','TrackedBottomCard(it.rank!!, it.suit!!)','TrackedBottomCard(it.rank!!, it.suit)')
p=base/'CaptureService.kt'; s=p.read_text(encoding='utf-8').replace('it.suit + it.rank','(it.suit ?: "") + it.rank'); p.write_text(s,encoding='utf-8')
p=base/'MainActivity.kt';s=p.read_text(encoding='utf-8')
if '斗地主记牌器 0.12.75' not in s: raise SystemExit('MainActivity version mismatch')
p.write_text(s.replace('斗地主记牌器 0.12.75','斗地主记牌器 0.12.76'),encoding='utf-8')
p=root/'app/build.gradle.kts';s=p.read_text(encoding='utf-8')
if 'versionCode = 182' not in s or 'versionName = "0.12.75"' not in s: raise SystemExit('Gradle baseline mismatch')
p.write_text(s.replace('versionCode = 182','versionCode = 183').replace('versionName = "0.12.75"','versionName = "0.12.76"'),encoding='utf-8')
(root/'CHANGELOG-v0.12.76.txt').write_text('''斗地主记牌器 v0.12.76（versionCode 183）

- 修复底牌中包含大小王时无法完成三张底牌确认的问题。
- 底牌识别增加覆盖纵向 JOKER 字母条的独立裁剪区，复用大王/小王模板和红/黑区分；王不进行花色识别。
- 普通底牌继续使用原有点数与四花色识别阈值和确认流程。
- 底牌身份模型允许王的花色为空；上家/下家打出相同的大王或小王时，按王的唯一身份精确匹配、高蓝并消耗底牌身份。
- 不改自己的手牌大小王识别，不改上下家大小王识别，不改普通牌识别和四花色模板。
- APP显示版本与versionName同步为0.12.76，versionCode递增为183。
''',encoding='utf-8')
print('patched bottom Joker recognition and tracking; v0.12.76 / code 183')
