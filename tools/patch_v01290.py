from pathlib import Path
root=Path("baseline/project")
p=root/"app/src/main/java/com/example/doudizhucounter/CaptureService.kt"
s=p.read_text()
old='''            val jokerNoBottom = isJoker && state.jokerNoBottomGreen && count == 1
            val ordinaryFour = !isJoker && count == 4
            val tint = when {
                jokerLinked || ordinaryFour -> 0xFF2196F3.toInt()
                jokerNoBottom -> 0xFF39FF14.toInt()
                else -> Color.WHITE
            }'''
new='''            val jokerNoBottom = isJoker && state.jokerNoBottomGreen && count == 1
            val ordinaryBottomFour = !isJoker && count == 4 && rank in state.trackedBottomRanks
            val ordinaryNonBottomFour = !isJoker && count == 4 && rank !in state.trackedBottomRanks
            val tint = when {
                jokerLinked || ordinaryBottomFour -> 0xFF2196F3.toInt()
                jokerNoBottom || ordinaryNonBottomFour -> 0xFF39FF14.toInt()
                else -> Color.WHITE
            }'''
if old not in s: raise SystemExit("PATCH FAILED: ordinary rank tint block not found")
p.write_text(s.replace(old,new,1))
g=root/"app/build.gradle.kts"
s=g.read_text()
if 'versionName = "0.12.89"' not in s or 'versionCode = 196' not in s: raise SystemExit("PATCH FAILED: expected v0.12.89 baseline")
g.write_text(s.replace('versionName = "0.12.89"','versionName = "0.12.90"',1).replace('versionCode = 196','versionCode = 197',1))
m=root/"app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
s=m.read_text()
if "斗地主记牌器 0.12.89" not in s: raise SystemExit("PATCH FAILED: app label")
m.write_text(s.replace("斗地主记牌器 0.12.89","斗地主记牌器 0.12.90",1))
(root/"CHANGELOG-v0.12.90.txt").write_text(
"斗地主记牌器 v0.12.90（versionCode 197）\n"
"- 仍以 v0.12.85 完整源码为唯一基础，叠加已验证的大小王联动修复。\n"
"- 普通牌余牌恰好4张：该点数在底牌中则高蓝；该点数不在底牌中则高绿。\n"
"- 大小王颜色规则保持 v0.12.89：底牌有王两行高蓝，无王两行高绿，任意上/下家出王后两行高白。\n"
"- 王出牌记录颜色继续按底牌王身份区分。\n")
print("PATCH_OK v0.12.90")
