#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
# The v0.12.77 baseline already contains two separate SharedPreferences channels,
# the opponent diagnostic routing, fresh-frame retry cadence, and raw ROI pixel stats.
cap=(base/'CaptureService.kt').read_text(encoding='utf-8')
rec=(base/'CardImageRecognizer.kt').read_text(encoding='utf-8')
required=[
 'bottom_card_debug','opponent_debug','bottomRecognitionLog(message: String)',
 'opponentRecognitionLog(message: String)','bottomScanIntervalMs = if (bottomRecognitionPending) 500L',
 'opponentRecognitionLog(scanSummary)'
]
for token in required:
 if token not in cap: raise SystemExit('v0.12.77 baseline missing required split-log logic: '+token)
for token in ['本帧截图=', '原始花色ROI=', 'rawDark', 'rawRed']:
 if token not in rec: raise SystemExit('v0.12.77 baseline missing raw-frame diagnostic: '+token)

p=base/'MainActivity.kt'; s=p.read_text(encoding='utf-8')
if '斗地主记牌器 0.12.77' not in s: raise SystemExit('MainActivity version baseline mismatch')
s=s.replace('斗地主记牌器 0.12.77','斗地主记牌器 0.12.78')
s=s.replace('日志只显示上家、下家打出与三张底牌点数相同的牌，以及花色识别、底牌精确匹配、记账、底牌身份消耗和高绿执行结果；其他日志不显示，可查看、复制和清空。','日志分为两个独立页面：底牌日志在检测到底牌背面时清空，只记录三张底牌识别与重试；上下家日志只记录上家/下家打出底牌相同点数时的定位、花色识别、记账、底牌身份消耗和高亮处理流程。')
start=s.index('        val debugLog = Button(this).apply {')
end=s.index('\n\n        // Landscape dashboard:', start)
new='''        fun makeLogButton(buttonText: String, dialogTitle: String, preferenceName: String): Button = Button(this).apply {
            text = buttonText
            setOnClickListener {
                val prefs = getSharedPreferences(preferenceName, MODE_PRIVATE)
                val body = TextView(this@MainActivity).apply {
                    text = prefs.getString("lines", "")?.ifBlank { "暂无${dialogTitle}。请先开启屏幕捕获并进入一局游戏。" }
                    textSize = 13f
                    setPadding(20, 12, 20, 12)
                    setTextIsSelectable(true)
                }
                val scroll = ScrollView(this@MainActivity).apply { addView(body) }
                AlertDialog.Builder(this@MainActivity)
                    .setTitle(dialogTitle)
                    .setView(scroll)
                    .setNegativeButton("关闭", null)
                    .setNeutralButton("复制日志") { _, _ ->
                        val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        clipboard.setPrimaryClip(ClipData.newPlainText(dialogTitle, prefs.getString("lines", "") ?: ""))
                        Toast.makeText(this@MainActivity, "${dialogTitle}已复制", Toast.LENGTH_SHORT).show()
                    }
                    .setPositiveButton("清空日志") { _, _ -> prefs.edit().putString("lines", "").apply() }
                    .show()
            }
        }
        val bottomLog = makeLogButton("④ 底牌识别日志", "底牌日志", "bottom_card_debug")
        val opponentLog = makeLogButton("⑤ 上下家识别日志", "上下家日志", "opponent_debug")
'''
s=s[:start]+new+s[end:]
s=s.replace('''            addView(debugLog, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f).apply { bottomMargin = 6 })
            addView(copyLog, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))''','''            addView(bottomLog, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f).apply { bottomMargin = 6 })
            addView(opponentLog, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))''')
p.write_text(s,encoding='utf-8')
p=root/'app/build.gradle.kts'; s=p.read_text(encoding='utf-8')
if 'versionCode = 184' not in s or 'versionName = "0.12.77"' not in s: raise SystemExit('Gradle baseline mismatch')
s=s.replace('versionCode = 184','versionCode = 185').replace('versionName = "0.12.77"','versionName = "0.12.78"')
p.write_text(s,encoding='utf-8')
(root/'CHANGELOG-v0.12.78.txt').write_text('''斗地主记牌器 v0.12.78（versionCode 185）

- 主界面拆分为“底牌识别日志”和“上下家识别日志”两个独立按钮。
- 两类日志分别保存、查看、复制和清空，互不混写。
- 每次检测到底牌背面（新一局底牌扣着）时清空上一局底牌日志，并记录本局开始；翻开后记录三张底牌识别、失败原因和重试结果。
- 上下家日志只在出牌点数命中待追踪底牌点数时记录，包含点数位置、花色ROI、像素、模板分数、阈值、记账、身份消耗和高亮结果。
- 底牌识别未全部确认时每500ms分析一张新捕获帧；不复用上一帧Bitmap。非待确认时仍每2秒检测底牌背面。
- 底牌日志增加截图尺寸及原始花色ROI暗/红/亮像素统计，便于定位“首轮有像素、后续为0”的问题。
- 不降低任何识别阈值；有效像素不足时继续拒绝猜测。
- APP显示版本/versionName同步0.12.78，versionCode递增至185。
''',encoding='utf-8')
print('patched v0.12.78 UI and version')
