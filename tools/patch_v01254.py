from pathlib import Path
import sys, base64

root=Path(sys.argv[1])
base=root/'app/src/main/java/com/example/doudizhucounter'
assets=root/'app/src/main/assets/card_templates'
assets.mkdir(parents=True,exist_ok=True)

# Add a red 3 template cropped from the user's actual A♥ 3♥ Q♠ gameplay screenshot.
(assets/'3_bottom_real_01.png').write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAACQAAAA0BAMAAAAQ+IcwAAABCGlDQ1BJQ0MgUHJvZmlsZQAAeJxjYGA8wQAELAYMDLl5JUVB7k4KEZFRCuwPGBiBEAwSk4sLGHADoKpv1yBqL+viUYcLcKakFicD6Q9ArFIEtBxopAiQLZIOYWuA2EkQtg2IXV5SUAJkB4DYRSFBzkB2CpCtkY7ETkJiJxcUgdT3ANk2uTmlyQh3M/Ck5oUGA2kOIJZhKGYIYnBncAL5H6IkfxEDg8VXBgbmCQixpJkMDNtbGRgkbiHEVBYwMPC3MDBsO48QQ4RJQWJRIliIBYiZ0tIYGD4tZ2DgjWRgEL7AwMAVDQsIHG5TALvNnSEfCNMZchhSgSKeDHkMyQx6QJYRgwGDIYMZAKbWPz9HbOBQAAAAMFBMVEXw2NbfoaKrV1qdLTLMa2ybOUXsxLvvucKgQT3Je4O4h4e3eoLOgn66hnn52Nf35eR+1W3pAAACjklEQVR42kWRsW8cVRDGfzMb74kY7b13FBiQ7T1T0CBrj+tJkz4RUhoqp0lBQ5ImUiSEJRepEPF/YAqo7w+gQUqTwsriJhLF+R0uMMXtvl10iX2n3UexB5lmpJ/mG803H/0QQkgcjx6SFC6EEKTvofIjgOALMXCDarfCgiV4OyiMRzGVe0RkQcbY9BykP9v55+MeXYWynRmlrc2a3LciGlC/ZQV0t3zMBPOJpEZZYWA757s9j7zhK7RCYnZzHpAPwZiJU2ClUD5502CIJUbBmCyPE9vzeWAFlQK47HqGnzeAWaEAbdSjUvwZQIdk+nTXJEAKJAoxZM8Vh2sdbKCwhAuhgDQDlij4BS2IwQAelPPN5eIOiaFe71aT3p4sTwL4YTQjbCcDSMSefW5Ngb19NN77LUGA+5PuOV/4UM+bWoGf73EPGDv89kaNAMRf//K+gZGr5qVLpdPIT0fZFD560dadIQCmEBac8Q41ZQqR7EO0Ji9/+PXyPfn7rVz9P/XXg/Khpx3LgVP6XYKvDp4F7JdmguBb6pRQfXjz6EdDVV9Jv/wzjZfg/dCMKsqylDAbASUkZ8e/V4T+K+0PxdoTA/A8h/gi1toYsqc9qBO4y6pdqdzEzt4CGADMRHkmkAHgOAEOlEOzvrbe6LoagBxgZ8m7aEPvuvQ4NIO0Q3tbWJPwWQvkXvEpee4LpP5mLfTdooGrOMlAQ6yhBxkmSYphdAEN1+quAlMjuvWp2ceR+lYT730kh7JJ5PbR18HdgBB25scWiJTtW/Nainp0fDhuchjDKWVTS+I+MDbKpsDeae8yTAcK51w1p3WKNlzS1ggFAyud9W+/9y5FoGBr8798XZ2iMOCPslzcvbMoGyfAv9/XE66qwp4xAAAAAElFTkSuQmCC'))

rec=base/'CardImageRecognizer.kt'
s=rec.read_text()
old='''        val slots = listOf(
            Slot(floatArrayOf(278f/2048f,34f/930f,305f/2048f,64f/930f),
                 floatArrayOf(282f/2048f,64f/930f,300f/2048f,82f/930f)),
            Slot(floatArrayOf(311f/2048f,34f/930f,337f/2048f,64f/930f),
                 floatArrayOf(313f/2048f,64f/930f,332f/2048f,82f/930f)),
            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(343f/2048f,66f/930f,365f/2048f,84f/930f))
        )'''
new='''        // Recalibrated against the user's 2048x930 screenshot crop (source crop origin x=276,y=30,
        // magnified 3x for inspection). The old boxes drifted left: slot 2 clipped the 3 and
        // slot 3 clipped the Q. Rank glyphs and small suit pips now have separate tight boxes.
        val slots = listOf(
            Slot(floatArrayOf(282f/2048f,38f/930f,313f/2048f,75f/930f),
                 floatArrayOf(284f/2048f,73f/930f,309f/2048f,98f/930f)),
            Slot(floatArrayOf(326f/2048f,38f/930f,353f/2048f,75f/930f),
                 floatArrayOf(327f/2048f,73f/930f,352f/2048f,98f/930f)),
            Slot(floatArrayOf(371f/2048f,38f/930f,403f/2048f,75f/930f),
                 floatArrayOf(374f/2048f,73f/930f,399f/2048f,98f/930f))
        )'''
if old not in s: raise SystemExit('old calibrated slots not found')
s=s.replace(old,new,1)
s=s.replace('matcher.match(rankBitmap,0.52f,0.02f)','matcher.match(rankBitmap,0.66f,0.05f)',1)
rec.write_text(s)

gradle=root/'app/build.gradle.kts'
g=gradle.read_text()
if 'versionName = "0.12.53"' not in g or 'versionCode = 160' not in g:
    raise SystemExit('Unexpected baseline version in app/build.gradle.kts')
g=g.replace('versionName = "0.12.53"','versionName = "0.12.54"',1).replace('versionCode = 160','versionCode = 161',1)
gradle.write_text(g)

main=base/'MainActivity.kt'
m=main.read_text()
if '斗地主记牌器 0.12.53' not in m: raise SystemExit('Visible version label not found')
main.write_text(m.replace('斗地主记牌器 0.12.53','斗地主记牌器 0.12.54',1))
print('Patched v0.12.54: corrected rank/suit crop boxes, real red 3 template, stricter rank threshold')
