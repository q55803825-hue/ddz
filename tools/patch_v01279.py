#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
def replace(file,old,new):
 p=base/file; s=p.read_text(encoding='utf-8')
 if old not in s: raise SystemExit('missing expected block in '+file+': '+old[:100])
 p.write_text(s.replace(old,new,1),encoding='utf-8')
p=base/'CaptureService.kt'; s=p.read_text(encoding='utf-8')
start=s.index('    private fun logBottomRecognitionProgress() {')
end=s.index('\n    override fun onCreate()',start)
new='''    private fun logBottomRecognitionProgress() {
        val detections = cachedBottomDetections.sortedBy { it.slot }
        val allConfirmed = detections.size == 3 && detections.all {
            it.rank != null && ((it.rank == "大" || it.rank == "小") || it.suit != null)
        }
        val signature = detections.joinToString("|") { "${it.slot}:${it.rank}:${it.suit}" }
        if (signature == lastBottomRecognitionSignature) return
        lastBottomRecognitionSignature = signature
        if (detections.isEmpty()) {
            bottomRecognitionLog("底牌未识别，等待下一帧重试")
            return
        }
        detections.forEach { card ->
            val identity = when (card.rank) {
                "大" -> "大王"
                "小" -> "小王"
                null -> "未识别"
                else -> if (card.suit == null) "${card.rank}（花色未识别）" else "${card.suit}${card.rank}"
            }
            bottomRecognitionLog("第${card.slot}张底牌：$identity")
        }
        bottomRecognitionLog(if (allConfirmed) "三张底牌识别成功" else "底牌未全部识别，等待下一帧重试")
    }

    // Reject only obviously unusable capture frames; never replace a confirmed result.
    private var lastInvalidBottomFrameReason = ""
    private fun invalidBottomFrameReason(bitmap: Bitmap): String? {
        if (bitmap.width < 100 || bitmap.height < 100) return "截图尺寸异常，跳过"
        val pixel = IntArray(1)
        var sampled = 0; var black = 0; var white = 0
        val stepX = (bitmap.width / 80).coerceAtLeast(1)
        val stepY = (bitmap.height / 45).coerceAtLeast(1)
        for (y in 0 until bitmap.height step stepY) for (x in 0 until bitmap.width step stepX) {
            bitmap.getPixels(pixel, 0, 1, x, y, 1, 1)
            val c = pixel[0]
            val lum = (Color.red(c) + Color.green(c) + Color.blue(c)) / 3
            sampled++
            if (lum <= 3) black++
            if (lum >= 252) white++
        }
        if (sampled > 0 && black.toFloat() / sampled >= 0.995f) return "截图画面全黑，跳过"
        if (sampled > 0 && white.toFloat() / sampled >= 0.995f) return "截图画面全白，跳过"
        val boxes = listOf(intArrayOf(278,34,305,84), intArrayOf(311,34,337,84), intArrayOf(340,34,370,84))
        var allFlat = true
        for (box in boxes) {
            val left=(bitmap.width*box[0]/2048f).toInt().coerceIn(0,bitmap.width-1)
            val top=(bitmap.height*box[1]/930f).toInt().coerceIn(0,bitmap.height-1)
            val right=(bitmap.width*box[2]/2048f).toInt().coerceIn(left+1,bitmap.width)
            val bottom=(bitmap.height*box[3]/930f).toInt().coerceIn(top+1,bitmap.height)
            val crop=Bitmap.createBitmap(bitmap,left,top,right-left,bottom-top)
            try {
                val data=IntArray(crop.width*crop.height)
                crop.getPixels(data,0,crop.width,0,0,crop.width,crop.height)
                var minLum=255; var maxLum=0
                for(c in data) {
                    val lum=(Color.red(c)+Color.green(c)+Color.blue(c))/3
                    minLum=minOf(minLum,lum); maxLum=maxOf(maxLum,lum)
                }
                if(maxLum-minLum>4) allFlat=false
            } finally { crop.recycle() }
        }
        if(allFlat) return "底牌区域没有有效图像，跳过"
        return null
    }
'''
s=s[:start]+new+s[end:]
p.write_text(s,encoding='utf-8')
replace('CaptureService.kt','''            val full = imageToBitmap(image); image.close()
''','''            val full = try { imageToBitmap(image) } catch (_: Exception) {
                try { image.close() } catch (_: Exception) {}
                val reason = "截图数据异常，跳过"
                if (reason != lastInvalidBottomFrameReason) bottomRecognitionLog("无效：$reason")
                lastInvalidBottomFrameReason = reason
                return
            }
            image.close()
''')
replace('CaptureService.kt','''            if (bottomScanPerformed) {
                lastBottomScanAtUptimeMs = nowMs
''','''            if (bottomScanPerformed) {
                lastBottomScanAtUptimeMs = nowMs
                val invalidReason = invalidBottomFrameReason(full)
                if (invalidReason != null) {
                    if (invalidReason != lastInvalidBottomFrameReason) bottomRecognitionLog("无效：$invalidReason")
                    lastInvalidBottomFrameReason = invalidReason
                } else {
                    lastInvalidBottomFrameReason = ""
''')
replace('CaptureService.kt','''                }
            }
            val bottomNow = cachedBottomRanks
''','''                }
                }
            }
            val bottomNow = cachedBottomRanks
''')
replace('CaptureService.kt','''        val buffer = plane.buffer.duplicate()
''','''        val buffer = plane.buffer.duplicate().slice()
''')
p=root/'app/build.gradle.kts'; s=p.read_text(encoding='utf-8')
if 'versionCode = 185' not in s or 'versionName = "0.12.78"' not in s: raise SystemExit('Gradle baseline mismatch')
p.write_text(s.replace('versionCode = 185','versionCode = 186').replace('versionName = "0.12.78"','versionName = "0.12.79"'),encoding='utf-8')
p=base/'MainActivity.kt'; s=p.read_text(encoding='utf-8')
if '斗地主记牌器 0.12.78' not in s: raise SystemExit('visible version mismatch')
p.write_text(s.replace('斗地主记牌器 0.12.78','斗地主记牌器 0.12.79'),encoding='utf-8')
(root/'CHANGELOG-v0.12.79.txt').write_text('''斗地主记牌器 v0.12.79（versionCode 186）

- 底牌日志只显示简短中文识别结果，不显示ROI、像素统计、置信度、模板分数、阈值或内部诊断。
- 无效帧只显示“无效：原因，跳过”：截图全黑、全白、底牌区域无有效图像、截图尺寸异常或截图数据异常。
- 无效帧不清除已确认的底牌身份、不覆盖有效结果、不进行新一轮底牌记账。
- 仅在三张底牌区域均无纹理时判为区域无效，避免单张牌面偏白或偏暗导致误跳过。
- 帧转换尊重缓冲区当前position、rowStride和pixelStride；转换异常安全跳过。
- 不降低识别阈值，不改自己的手牌及上下家识别样板/行为。
- APP显示版本与versionName同步为0.12.79，versionCode递增为186。
''',encoding='utf-8')
