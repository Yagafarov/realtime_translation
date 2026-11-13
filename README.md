# Gemini Live real vaqt tarjimon

Mikrofondagi nutqni real vaqtda tanlangan tilga tarjima qilib, dinamikda ovozli ijro etadi.

## O'rnatish (Python 3.11+)

```
py -3.10 -m venv venv
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Loyiha papkasida `.env` fayl yarating (`.env.example` dan nusxa oling):

```
GEMINI_API_KEY=kalitingiz
```


## GUI (tavsiya etiladi)

```
python gui.py
```

Minimalistik oyna: til tanlash, bitta tugma bilan boshlash/to'xtatish, mikrofon darajasi va holat
ko'rsatkichi. Qurilmalar, quloqchin rejimi va API kalit "Sozlamalar" ichida.
Kalit `GEMINI_API_KEY` dan avtomatik olinadi, diskka saqlanmaydi.

## Caption ekrani (konferensiya uchun)

Tarjima matni ikkinchi ekranda (proyektor/televizor) katta, zamonaviy shriftda ko'rsatiladi.

1. Ikkinchi ekranni ulang: `Win + P` -> **Kengaytirish (Extend)**.
2. `python gui.py` -> **Sozlamalar** -> "Caption ekrani (brauzerda)" ni belgilang -> **Boshlash**.
3. "Caption ekranini ochish" havolasini bosing (yoki `http://localhost:8765` ni oching).
4. Brauzer oynasini ikkinchi ekranga olib o'ting va `F11` (yoki ⛶) bilan to'liq ekran qiling.

Buyruq qatoridan: `python main.py --lang ru --captions`

Tinglovchilar telefonidan ko'rishi uchun: `--captions-lan` (GUI'da "Tarmoqdagi qurilmalar ham ko'rsin").
Dastur chiqargan `http://<IP>:8765` manzilini oching; qurilmalar bir Wi-Fi tarmog'ida bo'lishi kerak.
Windows xavfsizlik devori so'rasa, "Ruxsat berish" ni tanlang.

Sahifadagi tugmalar (sichqoncha harakatsiz bo'lsa yashirinadi): `A-` / `A+` shrift (yoki `-` / `+`),
`Mavzu` / `T` (qorong'i, och, yashil fon, shaffof), `C` tozalash, `F` to'liq ekran.
Yashil fon (chroma) va shaffof mavzu OBS/efir uchun mo'ljallangan.

Eslatma: matn modelning o'zidan olinadi. Agar model matn bermasa, tarjima oddiy ovozli rejimda
davom etadi va caption sahifasida shu haqda xabar chiqadi.

## Buyruq qatori


| Buyruq | Vazifasi |
|---|---|
| `python main.py` | inglizchaga tarjima (dinamik: aks-sado himoyasi yoqilgan) |
| `python main.py --lang ru` | boshqa til (ru, tr, de, ...) |
| `python main.py --headphones` | quloqchin bilan: to'xtovsiz gapirish mumkin |
| `python main.py --list-devices` | audio qurilmalar indekslari |
| `python main.py --input-device 1 --output-device 3` | qurilmani tanlash |
| `python main.py --debug` | server xabarlari va ovoz balandligini ko'rsatadi |

To'xtatish: `Ctrl+C`.

## Aks-sado himoyasi

Dinamikdan chiqqan tarjima mikrofonga qaytib kirsa, model uni qayta tarjima qiladi (takrorlanish).
Himoya yoqilgan rejimda tarjima ovozi chiqayotgan paytda mikrofon o'rniga sukunat yuboriladi.
Faqat haqiqiy ovoz hisobga olinadi (`--voice-threshold`, default 400), shuning uchun model
sukunat kadrlari yuborsa ham mikrofon bloklanib qolmaydi.
Eng yaxshi yechim: quloqchin + `--headphones`.

## Muammolar

- **Jim bo'lib qoldi:** `--debug` bilan ishga tushiring. `audio: ... rms=...` qatorlari chiqsa, server
  javob bermoqda (dinamik/qurilmani tekshiring). Hech narsa chiqmasa, server javob bermayapti.
- **Takrorlanish:** quloqchin taqing yoki `--mute-tail 0.8` ni sinang.
- **Tarjima o'tkazib yuborilyapti:** tarjima ovozi eshitilayotganda gapirmang yoki quloqchin bilan `--headphones` ishlating.
- **Aloqa uzilsa:** dastur 5 martagacha avtomatik qayta ulanadi.

## Tuzilishi

```
main.py                 buyruq qatori kirish nuqtasi
gui.py                  grafik interfeys (tkinter)
translator/config.py    sozlamalar, argumentlar
translator/audio.py     mikrofon va dinamik (PyAudio)
translator/echo.py      ovoz balandligi va aks-sado himoyasi
translator/session.py   Gemini Live sessiyasi, qayta ulanish
translator/captions.py caption serveri (HTTP + WebSocket)
translator/web/captions.html  caption sahifasi
```
