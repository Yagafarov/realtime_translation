# 🎙️ SamDU Live Real Vaqt Tarjimon

> Mikrofondagi jonli nutqni real vaqtda tanlangan xorijiy tilga tarjima qilib, dinamikda ovozli yangratadi va ikkinchi ekranga (proyektor/televizor) zamonaviy subtitr (caption) ko'rinishida chiqaradi.


---
![SamDU Live Real Vaqt Tarjimon](./banner.png)

### Yuklab olish

[GitHub Releases](https://github.com/Yagafarov/realtime_translation/releases/)

## ✨ Asosiy Imkoniyatlar

- ⚡ **O'ta tezkor tarjima:** Real vaqt rejimida uzluksiz ovozli tarjima.
- 🎛️ **Zamonaviy Admin Panel (Tkinter):**
  - **Mute / Unmute:** Mikrofonni bir zumda o'chirish/yoqish (`Space` yoki `M` tugmasi bilan).
  - **Live Preview:** Jonli tarjima matnini admin panelida kuzatish va bitta tugma bilan nusxalash.
  - **Caption boshqaruvi:** Brauzerdagi subtitrlarni masofadan tozalash (`Clear`) va havolani nusxalash.
  - **Seans Taymeri:** Sessiya qancha davom etayotganini aniq hisoblab borish (`⏱ 00:12:45`).
  - **VU-Meter:** Mikrofon signali darajasini foizda ko'rib turish.
- 📽️ **Jonli Subtitr Ekrani (Captions):**
  - Yangi qator va so'zlarning silliq, estetik animatsiya bilan chiqishi.
  - OBS / efir uchun shaffof va yashil fon (chroma) rejimlari.
  - **Anti-Sleep (Wake Lock):** 5 daqiqalik sukutda ekran o'chib qolmasligi va miltillamasligi uchun Screen Wake Lock himoyasi.
- 🔄 **Uzluksiz Seans Yangilanishi:**  API Live ulanishi 5 daqiqada tugaganda ham 0 kechikish bilan, statusni miltillatmasdan darhol uzluksiz qayta ulanadi.
- 🛡️ **Aks-sado Himoyasi (Echo Gate):** Dinamikdan chiqqan ovoz qayta mikrofonga tushib takrorlanishining oldini oladi.

---

## 🚀 O'rnatish

Tizim talabi: **Python 3.10 yoki 3.11+**

```bash
# 1. Virtual muhit yaratish va faollashtirish
python -m venv venv

# Windows:
venv\Scripts\activate

# Linux / macOS:
source venv/bin/activate

# 2. Kutubxonalarni o'rnatish
pip install -r requirements.txt
```

### API Kalitni sozlash

Loyiha papkasida `.env` fayl yarating (yoki `.env.example` nusxasini oling):

```env
API_KEY=sizning_api_kalitingiz
```
*(Kalitni bevosita dastur ichida, admin panelidan ham kiritish mumkin).*

---

## 🖥️ Admin Panel (GUI)

Tavsiya etilgan ishga tushirish usuli:

```bash
python gui.py
```

### Admin Panel imkoniyatlari:

| Vazifa | Amali / Tugmasi |
|---|---|
| **Boshlash / To'xtatish** | `▶ Boshlash` / `⏹ To'xtatish` tugmasi |
| **Mikrofonni o'chirish** | `🎤 Mikrofon: Ochiq` -> `🔇 Mikrofon: O'CHIQLIK` yoki **`Space`** / **`M`** |
| **Subtitrlarni tozalash** | `🗑 Tozalash` tugmasi (ikkinchi ekrandagi matnni darhol o'chiradi) |
| **Matnni nusxalash** | `📋 Nusxalash` (jonli yig'ilgan tarjima matnini buferga oladi) |
| **API kalitni ko'rish** | `Ko'rsatish / Yashirish` havolasi |

---

## 📽️ Subtitr (Caption) Ekrani — Katta Ekranlar Uchun

Konferensiyalar, darslar, taqdimotlar yoki OBS jonli efirlari uchun tarjima matnini proyektor yoki ikkinchi ekranga chiqarish:

1. **Ikkinchi ekranni ulang:** `Win + P` -> **Kengaytirish (Extend)**.
2. `python gui.py` ni oching -> **"Caption ekrani"** belgilanganligini tekshiring -> **Boshlash** ni bosing.
3. **`🌐 Ochish`** tugmasi orqali brauzerda subtitr oynasini oching (yoki `http://localhost:8765`).
4. Oynani ikkinchi ekranga suring va **`F11`** (yoki `⛶`) bilan to'liq ekran qiling.

### Boshqa qurilmalar (Wi-Fi orqali):
Tinglovchilar o'z telefonlarida ko'rishi uchun admin panelida **"Wi-Fi / LAN"** katakchasini belgilang. Dastur chiqaradigan `http://<LOKAL_IP>:8765` manzilini ularga bering (qurilmalar bir xil Wi-Fi tarmog'ida bo'lishi kerak).

### Subtitr sahifasidagi tugmalar:
- **`A-` / `A+`** (yoki `-` / `+`): Shrift hajmini o'zgartirish.
- **`Mavzu`** (yoki `T`): Qorong'i, och, yashil fon (chroma) va shaffof mavzular.
- **`Tozalash`** (yoki `C`): Matnlarni tozalash.
- **`To'liq ekran`** (yoki `F`): To'liq ekranga o'tish / chiqish.

---

## ⌨️ Buyruq Qatori (CLI)

Grafik interfeyssiz, to'g'ridan-to'g'ri terminal orqali ishlatish:

```bash
# Standart: ingliz tiliga tarjima (dinamik orqali)
python main.py

# Boshqa tilga tarjima (masalan: rus tili)
python main.py --lang ru

# Quloqchin bilan (aks-sado himoyasi o'chadi, uzluksiz gapirish mumkin)
python main.py --headphones

# Subtitr ekrani bilan birga ishga tushirish
python main.py --lang en --captions

# Tarmoqdagi (Wi-Fi) boshqa qurilmalar ko'rishi uchun
python main.py --captions --captions-lan

# Audio qurilmalar ro'yxatini ko'rish
python main.py --list-devices

# Muayyan audio qurilmalarni tanlash
python main.py --input-device 1 --output-device 3

# Nosozliklarni qidirish (debug)
python main.py --debug
```

---

## 🎧 Aks-sado Himoyasi (Echo Gate)

- Agar tarjima ovozi dinamikda yangrasa, u qayta mikrofonga kirishi va model o'z ovozini qayta tarjima qilishi (cheksiz takrorlanish) mumkin.
- Standart rejimda dastur dinamikdan ovoz chiqayotgan paytda mikrofon oqimiga avtomatik ravishda sukunat kiritadi.
- **Eng yaxshi tajriba:** Spiker yoki foydalanuvchi quloqchin taqib, **"Quloqchin"** (`--headphones`) rejimini yoqsa, to'xtovsiz va erkin gapirish mumkin.

---

## 📁 Loyiha Tuzilishi

```
├── gui.py                  # Zamonaviy Admin Panel (Tkinter grafik interfeysi)
├── main.py                 # Konsol (CLI) kirish nuqtasi
├── requirements.txt        # Kerakli Python kutubxonalari ro'yxati
├── .env.example            # Sozlamalar va API kalit namunasi
├── .gitignore              # Git uchun e'tiborga olinmaydigan fayllar
└── translator/
    ├── audio.py            # Mikrofon va dinamik boshqaruvi (PyAudio)
    ├── echo.py             # Aks-sado himoyasi (Echo Gate & RMS)
    ├── session.py          # SamDU Live seansi va uzluksiz qayta ulanish
    ├── captions.py         # Subtitr serveri (HTTP + WebSocket)
    ├── config.py           # Dastur sozlamalari va argumentlar
    ├── env.py              # .env faylini xavfsiz o'quvchi
    └── web/
        └── captions.html   # Subtitrlar uchun chiroyli veb-sahifa (Wake Lock, animatsiyalar)
```

---

## ❓ Ko'p Uchraydigan Savollar

1. **Model ovozi eshitilmayapti:**
   - Dinamik tanlovingiz to'g'riligini sozlamalardan tekshiring.
   - `--debug` parametri orqali serverdan audio paketlar kelayotganini ko'ring.
2. **Ekran o'chib qolyapti:**
   - Brauzerda subtitr oynasini ochiq qoldiring. Saytga o'rnatilgan **Screen Wake Lock** Windows-ning ekranni o'chirib qo'yishiga yo'l qo'ymaydi.
3. **Takrorlanish kuzatilsa:**
   - Dinamik ovozini biroz pasaytiring yoki quloqchin rejimiga o'ting.




