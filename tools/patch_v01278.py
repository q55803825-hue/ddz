#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
def replace(file,old,new):
 p=base/file; s=p.read_text(encoding='utf-8')
 if old not in s: raise SystemExit('missing expected block in '+file+': '+old[:90])
 p.write_text(s.replace(old,new,1),encoding='utf-8')

# Split the legacy single log into two isolated stores.
p=base/'CaptureService.kt'; s=p.read_text(encoding='utf-8')
a=s.index('    // The in-app log is reserved exclusively for the three bottom cards.')
b=s.index('    // Only the three bottom-card recognition results are written to this page.',a)
logger='''    // Bottom-card and opponent-card logs use independent stores and never mix.
    private fun appendRecognitionLog(preferenceName: String, message: String, maxLines: Int) {
        val prefs = getSharedPreferences(preferenceName, MODE_PRIVATE)
        val stamp = java.text.SimpleDateFormat("HH:mm:ss.SSS", java.util.Locale.US).format(java.util.Date())
        val old = prefs.getString("lines", "") ?: ""
        val lines = (old.lines().filter { it.isNotBlank() } + "$stamp  $message").takeLast(maxLines)
        prefs.edit().putString("lines", lines.joinToString("\\n")).apply()
    }
    private fun bottomRecognitionLog(message: String) = appendRecognitionLog("bottom_card_debug", message, 300)
    private fun opponentRecognitionLog(message: String) = appendRecognitionLog("opponent_debug", message, 500)

'''
s=s[:a]+logger+s[b:]
p.write_text(s,encoding='utf-8')

# Clear bottom log on the first detection of the three face-down cards.
replace('CaptureService.kt','''                if (cachedBottomBackVisible) {
                    bottomBackStableFrames++
                    if (!bottomBackLatched) {
                        resetForNewDealAtBidding()
                        bottomBackLatched = true
                    }
''','''                if (cachedBottomBackVisible) {
                    bottomBackStableFrames++
                    if (!bottomBackLatched) {
                        getSharedPreferences("bottom_card_debug", MODE_PRIVATE).edit().putString("lines", "").apply()
                        bottomRecognitionAttempt = 0
                        lastBottomRecognitionSignature = ""
                        bottomRecognitionLog("检测到底牌背面：已清空上一局底牌日志，等待翻开识别")
                        resetForNewDealAtBidding()
                        bottomBackLatched = true
                    }
''')
# Remove old shared-log clears (manual reset, capture start, and flip-up).
p=base/'CaptureService.kt'; s=p.read_text(encoding='utf-8')
s=s.replace('                getSharedPreferences("own_hand_debug", MODE_PRIVATE).edit().putString("lines", "").apply()\n','')
s=s.replace('            // 新一轮捕获开始时清除旧版本遗留的调试内容，之后只写识别日志。\n            getSharedPreferences("own_hand_debug", MODE_PRIVATE).edit().putString("lines", "").apply()\n','')
s=s.replace('                        getSharedPreferences("own_hand_debug", MODE_PRIVATE).edit().putString("lines", "").apply()\n','')
p.write_text(s,encoding='utf-8')

# Retry pending bottom recognition against a new captured frame every 500 ms.
replace('CaptureService.kt','''            val bottomScanPerformed = lastBottomScanAtUptimeMs == 0L || nowMs - lastBottomScanAtUptimeMs >= 2000L
''','''            val bottomScanIntervalMs = if (bottomRecognitionPending) 500L else 2000L
            val bottomScanPerformed = lastBottomScanAtUptimeMs == 0L || nowMs - lastBottomScanAtUptimeMs >= bottomScanIntervalMs
''')

# Send all opponent diagnostics to the opponent-only log.
p=base/'CaptureService.kt'; s=p.read_text(encoding='utf-8')
s=s.replace('bottomRecognitionLog(scanSummary)','opponentRecognitionLog(scanSummary)')
s=s.replace('bottomRecognitionLog("${sideName}进入底牌匹配记账：新增点数=${delta.joinToString(",")};对应花色=${deltaSuits.joinToString(",") { it.ifBlank { "?" } }};待追踪身份=${bottomBefore.joinToString { (it.suit ?: "") + it.rank }}")','opponentRecognitionLog("${sideName}进入底牌匹配记账：新增点数=${delta.joinToString(",")};对应花色=${deltaSuits.joinToString(",") { it.ifBlank { "?" } }};待追踪身份=${bottomBefore.joinToString { (it.suit ?: "") + it.rank }}")')
s=s.replace('bottomRecognitionLog("${sideName}打出底牌点数候选：$cards；连续3帧稳定确认；本次新增牌=${delta.joinToString("")}")','opponentRecognitionLog("${sideName}打出底牌点数候选：$cards；连续3帧稳定确认；本次新增牌=${delta.joinToString("")}")')
s=s.replace('actions.forEach { bottomRecognitionLog("${sideName}处理结果：$it") }','actions.forEach { opponentRecognitionLog("${sideName}处理结果：$it") }')
s=s.replace('bottomRecognitionLog("${sideName}处理结果：已记账，但没有可确认的底牌花色匹配；未高绿")','opponentRecognitionLog("${sideName}处理结果：已记账，但没有可确认的底牌花色匹配；未高绿")')
s=s.replace('bottomRecognitionLog("${sideName}处理结果：新增出牌未通过记账校验；未消耗底牌身份、未高绿")','opponentRecognitionLog("${sideName}处理结果：新增出牌未通过记账校验；未消耗底牌身份、未高绿")')
s=s.replace('bottomRecognitionLog("${sideName}花色扫描中止：点数检测数量与点数列表不一致；检测数=${ranks.size}；点数数=${rankValues.size}")','opponentRecognitionLog("${sideName}花色扫描中止：点数检测数量与点数列表不一致；检测数=${ranks.size}；点数数=${rankValues.size}")')
s=s.replace('bottomRecognitionLog("${sideName}点数${rank.rank}命中待追踪底牌点数：中心X=${rank.centerX}；最近邻间距=$nearestGap；花色裁剪半宽=$halfWidth；结果=${suit ?: "未识别"}")','opponentRecognitionLog("${sideName}点数${rank.rank}命中待追踪底牌点数：中心X=${rank.centerX}；最近邻间距=$nearestGap；花色裁剪半宽=$halfWidth；结果=${suit ?: "未识别"}")')
s=s.replace('detail.forEach { bottomRecognitionLog("$sideName${rank.rank}花色步骤：$it") }','detail.forEach { opponentRecognitionLog("$sideName${rank.rank}花色步骤：$it") }')
p.write_text(s,encoding='utf-8')

# Decode every screen frame with explicit rowStride/pixelStride. The old padded-copy
# path relied on buffer position and row padding, which can yield blank/corrupt rows.
replace('CaptureService.kt','''    private fun imageToBitmap(image: Image): Bitmap {
        val p=image.planes[0]; val rowPadding=p.rowStride-p.pixelStride*image.width
        val padded=Bitmap.createBitmap(image.width+rowPadding/p.pixelStride,image.height,Bitmap.Config.ARGB_8888)
        padded.copyPixelsFromBuffer(p.buffer); val result=Bitmap.createBitmap(padded,0,0,image.width,image.height); padded.recycle(); return result
    }
''','''    private fun imageToBitmap(image: Image): Bitmap {
        val plane = image.planes[0]
        val buffer = plane.buffer.duplicate()
        val width = image.width
        val height = image.height
        val rowStride = plane.rowStride
        val pixelStride = plane.pixelStride
        require(pixelStride >= 4 && rowStride >= width * pixelStride) {
            "屏幕帧像素布局异常：pixelStride=$pixelStride,rowStride=$rowStride,width=$width"
        }
        val required = (height - 1) * rowStride + (width - 1) * pixelStride + 4
        require(buffer.limit() >= required) {
            "屏幕帧缓冲区长度不足：limit=${buffer.limit()},required=$required"
        }
        val pixels = IntArray(width * height)
        for (y in 0 until height) {
            val row = y * rowStride
            for (x in 0 until width) {
                val offset = row + x * pixelStride
                val r = buffer.get(offset).toInt() and 0xff
                val g = buffer.get(offset + 1).toInt() and 0xff
                val b = buffer.get(offset + 2).toInt() and 0xff
                val a = buffer.get(offset + 3).toInt() and 0xff
                pixels[y * width + x] = Color.argb(a, r, g, b)
            }
        }
        return Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888).also {
            it.setPixels(pixels, 0, width, 0, 0, width, height)
        }
    }
''')

# Add original crop statistics so the log can distinguish a blank ROI from a
# template-normalization/threshold failure.
replace('CardImageRecognizer.kt','''        val diagnostics = mutableListOf<String>()
        val detections = slots.mapIndexed { index, slot ->
''','''        val diagnostics = mutableListOf<String>()
        diagnostics.add("本帧截图=${full.width}x${full.height};底牌识别输入Bitmap是否已回收=${full.isRecycled}")
        val detections = slots.mapIndexed { index, slot ->
''')
replace('CardImageRecognizer.kt','''                val suitBitmap=cropBox(slot.suit)
                val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap, suitBitmap.width*3, suitBitmap.height*3, true)
                suitBitmap.recycle()
                try {
                    val result = matcher.matchBottomSuitWithDiagnostics(enlargedSuit)
                    suitDetail = result.second
                    result.first
                } finally { enlargedSuit.recycle() }
''','''                val suitBitmap=cropBox(slot.suit)
                val rawPixels = IntArray(suitBitmap.width * suitBitmap.height)
                suitBitmap.getPixels(rawPixels, 0, suitBitmap.width, 0, 0, suitBitmap.width, suitBitmap.height)
                var rawDark = 0; var rawRed = 0; var rawBright = 0
                rawPixels.forEach { c ->
                    val rr = android.graphics.Color.red(c); val gg = android.graphics.Color.green(c); val bb = android.graphics.Color.blue(c)
                    val lum = (rr + gg + bb) / 3
                    if (lum < 150) rawDark++
                    if (rr > 95 && rr > gg * 1.28f && rr > bb * 1.20f) rawRed++
                    if (lum > 220) rawBright++
                }
                val rawSummary = "原始花色ROI=${suitBitmap.width}x${suitBitmap.height};暗像素=$rawDark;红像素=$rawRed;亮像素=$rawBright;总像素=${rawPixels.size}"
                val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap, suitBitmap.width*3, suitBitmap.height*3, true)
                suitBitmap.recycle()
                try {
                    val result = matcher.matchBottomSuitWithDiagnostics(enlargedSuit)
                    suitDetail = "$rawSummary;${result.second}"
                    result.first
                } finally { enlargedSuit.recycle() }
''')

# Two independent buttons/dialogs with independent copy and clear actions.
p=base/'MainActivity.kt'; s=p.read_text(encoding='utf-8')
if '斗地主记牌器 0.12.77' not in s: raise SystemExit('MainActivity version baseline mismatch')
s=s.replace('斗地主记牌器 0.12.77','斗地主记牌器 0.12.78')
s=s.replace('日志只显示上家、下家打出与三张底牌点数相同的牌，以及花色识别、底牌精确匹配、记账、底牌身份消耗和高绿执行结果；其他日志不显示，可查看、复制和清空。','日志分为两个独立页面：底牌日志在检测到底牌背面时清空，只记录三张底牌识别与重试；上下家日志只记录上家/下家打出底牌相同点数时的定位、花色识别、记账、底牌身份消耗和高亮处理流程。')
start=s.index('        val debugLog = Button(this).apply {')
end=s.index('        // Landscape dashboard:', start)
buttons='''        fun makeLogButton(buttonText: String, dialogTitle: String, preferenceName: String): Button = Button(this).apply {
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
s=s[:start]+buttons+s[end:]
s=s.replace('''            addView(debugLog, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f).apply { bottomMargin = 6 })
            addView(copyLog, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))''','''            addView(bottomLog, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f).apply { bottomMargin = 6 })
            addView(opponentLog, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))''')
p.write_text(s,encoding='utf-8')

# Increment both user-visible and package versions.
p=root/'app/build.gradle.kts'; s=p.read_text(encoding='utf-8')
if 'versionCode = 184' not in s or 'versionName = "0.12.77"' not in s: raise SystemExit('Gradle baseline mismatch')
s=s.replace('versionCode = 184','versionCode = 185').replace('versionName = "0.12.77"','versionName = "0.12.78"')
p.write_text(s,encoding='utf-8')
(root/'CHANGELOG-v0.12.78.txt').write_text('''斗地主记牌器 v0.12.78（versionCode 185）

- 主界面拆分为“底牌识别日志”和“上下家识别日志”两个独立按钮。
- 两类日志分别保存、查看、复制和清空，互不混写。
- 每次检测到底牌背面（新一局底牌扣着）时清空上一局底牌日志，并记录本局开始；翻开后记录三张底牌识别、失败原因和重试结果。
- 上下家日志只在出牌点数命中待追踪底牌点数时记录，包含点数位置、花色ROI、像素、模板分数、阈值、记账、身份消耗和高亮结果。
- 底牌识别未全部确认时每500ms分析一张新捕获帧；非待确认时仍每2秒检测底牌背面。
- 屏幕帧解码按rowStride/pixelStride逐像素读取；底牌日志增加截图尺寸及原始花色ROI暗/红/亮像素统计，便于定位连续0像素问题。
- 不降低任何识别阈值；有效像素不足时继续拒绝猜测。
- APP显示版本/versionName同步0.12.78，versionCode递增至185。
''',encoding='utf-8')
print('patched v0.12.78')
