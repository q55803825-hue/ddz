from pathlib import Path
import sys
root=Path(sys.argv[1])
base=root/'app/src/main/java/com/example/doudizhucounter'
rec=base/'CardImageRecognizer.kt'; counter=base/'CardCounter.kt'; capture=base/'CaptureService.kt'; gradle=root/'app/build.gradle.kts'

# The previous extractor discarded 9px-wide glyphs inside a 34px crop
# (20% early gate, then 8px late gate). Widen only this bottom-suit path.
s=rec.read_text(encoding='utf-8')
old='if (points.size < 8 || bw < 3 || bh < 5 || bw > w * 0.20f || bh > h * 0.85f) continue'
new='if (points.size < 8 || bw < 3 || bh < 5 || bw > w * 0.55f || bh > h * 0.85f) continue'
if old not in s: raise SystemExit('bottom suit component extraction width gate not found')
s=s.replace(old,new,1)
old='val maxW = (source.width * 0.16f).toInt().coerceAtLeast(8)'
new='val maxW = (source.width * 0.45f).toInt().coerceAtLeast(10)'
if old not in s: raise SystemExit('bottom suit component filter width gate not found')
s=s.replace(old,new,1)
needle='''        if (source.width < 2 || source.height < 2) return null to listOf("原始出牌区域尺寸无效=${source.width}x${source.height}")'''
replacement=needle+'''
        if (rankCenterX < 8 || rankCenterX > source.width - 8) return null to listOf("点数中心X=${rankCenterX}过于贴近识别区域边缘，跳过花色裁剪，避免截取相邻区域")'''
if needle not in s: raise SystemExit('suit crop edge guard anchor not found')
s=s.replace(needle,replacement,1)
rec.write_text(s,encoding='utf-8')

# Green means same rank as a bottom card but a different recognized suit.
# Blue means exact bottom-card rank+suit identity.
s=counter.read_text(encoding='utf-8')
old='data class HistoryPlay(val ranks: List<String>, val highlighted: Set<Int> = emptySet()) {'
new='data class HistoryPlay(val ranks: List<String>, val highlighted: Set<Int> = emptySet(), val blueHighlighted: Set<Int> = emptySet()) {'
if old not in s: raise SystemExit('HistoryPlay declaration not found')
s=s.replace(old,new,1)
old='''        val highlighted = mutableSetOf<Int>()
        val actions = mutableListOf<String>()'''
new='''        val highlighted = mutableSetOf<Int>() // green: same rank, different suit
        val blueHighlighted = mutableSetOf<Int>() // blue: exact bottom-card identity
        val actions = mutableListOf<String>()'''
if old not in s: raise SystemExit('highlight sets not found')
s=s.replace(old,new,1)
old='''                        highlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                        actions.add("识别为$suit$rank；与底牌身份${exact.suit}${exact.rank}精确匹配；已正常记账；已消耗该底牌身份；出牌记录第${index+1}张已设置高绿")
                    } else actions.add("识别为$suit$rank；与待追踪底牌候选${candidates.joinToString("、") { it.suit + it.rank }}花色不一致；已正常记账；未消耗底牌身份、未高绿")'''
new='''                        blueHighlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                        actions.add("识别为$suit$rank；与底牌身份${exact.suit}${exact.rank}点数和花色都一致；已正常记账；已消耗该底牌身份；出牌记录第${index+1}张设置高蓝")
                    } else {
                        highlighted.add(index)
                        actions.add("识别为$suit$rank；点数与底牌候选一致但花色不一致；已正常记账；未消耗底牌身份；出牌记录第${index+1}张设置高绿")
                    }'''
if old not in s: raise SystemExit('bottom-card match logic block not found')
s=s.replace(old,new,1)
s=s.replace('''        val entry = HistoryPlay(ranks.toList(), highlighted)''','''        val entry = HistoryPlay(ranks.toList(), highlighted, blueHighlighted)''',1)
s=s.replace('未消耗底牌身份、未高绿','未消耗底牌身份、暂不高亮（花色未知）')
counter.write_text(s,encoding='utf-8')

# Render independent green and blue spans in opponent play history.
s=capture.read_text(encoding='utf-8')
old='''                play.highlighted.forEach { index ->
                    if (index in play.ranks.indices) {
                        styled.setSpan(android.text.style.ForegroundColorSpan(0xFF00FF00.toInt()), index, index + 1,
                            android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                    }
                }'''
new='''                play.highlighted.forEach { index ->
                    if (index in play.ranks.indices) styled.setSpan(
                        android.text.style.ForegroundColorSpan(0xFF39FF14.toInt()), index, index + 1,
                        android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                }
                play.blueHighlighted.forEach { index ->
                    if (index in play.ranks.indices) styled.setSpan(
                        android.text.style.ForegroundColorSpan(0xFF2196F3.toInt()), index, index + 1,
                        android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                }'''
if old not in s: raise SystemExit('history color renderer not found')
s=s.replace(old,new,1)
capture.write_text(s,encoding='utf-8')

s=gradle.read_text(encoding='utf-8')
if 'versionName = "0.12.67"' not in s or 'versionCode = 174' not in s: raise SystemExit('unexpected version baseline')
s=s.replace('versionName = "0.12.67"','versionName = "0.12.68"',1).replace('versionCode = 174','versionCode = 175',1)
gradle.write_text(s,encoding='utf-8')
print('Applied v0.12.68 suit-component and green/blue history changes.')
