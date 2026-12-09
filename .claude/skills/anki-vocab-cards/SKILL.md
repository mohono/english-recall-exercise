---
name: anki-vocab-cards
description: Build Anki vocabulary flashcards from a drill's explained words. For each word/expression in an exercise (e.g. a TED-Ed drill) it creates one card in the "IELTS Vocab" deck — front = Persian meaning, back = headword + the video sentence (highlighted) + its Persian + a single-sense, context-only explanation + two NEW examples (each with Persian and a native Anki TTS play button). Use whenever the user names an exercise/video and asks to "create its Anki flashcards", "کارت انکی بساز", "make anki cards for <drill>", or "ادامهٔ انکی". The work is one command pair per drill; only the examples need writing.
---

# کارت‌های واژگان — Anki

از واژه‌ها و عبارت‌های **توضیح‌داده‌شدهٔ هر تمرین** (فایل `data/<مجموعه>/<id>.js`) کارت انکی می‌سازد و در دستۀ **`IELTS Vocab`** می‌گذارد. برعکس `teded-vocab-drill` که فایل تمرین می‌سازد، این اسکیل هیچ فایلی در مخزن نمی‌نویسد؛ خروجی‌اش مستقیم در Anki (و پایگاه Anki) ذخیره می‌شود، پس **بعد از ساختن کارت‌ها چیزی برای کامیت نیست.** تنها چیزی که در مخزن می‌ماند همین اسکیل و `scripts/anki_vocab.py` است.

## ۰. پیش‌نیاز

- Anki باز باشد و افزونۀ **AnkiConnect** روی `http://localhost:8765` جواب دهد. بررسی:
  `curl -s http://localhost:8765 -X POST -d '{"action":"version","v":6}'` → باید `6` چاپ کند.
- **هرگز `anki --version` نزن**؛ یک نمونهٔ رقیب بالا می‌آورد و Anki فعلی را می‌بندد. اگر Anki بسته شده، با `nohup anki &` دوباره باز کن و چند ثانیه صبر کن.
- API این AnkiConnect غیراستاندارد است: پارامترها داخل پوششۀ `params` می‌روند، `addModel`/`updateModelFields`/حذفِ نوت‌تایپ **وجود ندارد**، و `addNote` شکل `{note:{fields, modelName, deckName}}` می‌خواهد. همهٔ این‌ها درون `scripts/anki_vocab.py` مدیریت شده‌اند؛ تو فقط زیردستورها را اجرا می‌کنی.

## ۱. اسکریپت

`scripts/anki_vocab.py` سه زیرداد دارد (آرگومان تمرین همیشه `<مجموعه>/<id>` است، با یا بدون `.js`):

```bash
python3 scripts/anki_vocab.py ensure-model                 # نوت‌تایپ/دسکت/قالب: ساخت یا نوسازی (idempotent)
python3 scripts/anki_vocab.py list   teded/002-Is-salt-...  # JSON واژه‌هایی که هنوز کارت ندارند، با متن و تعریف
python3 scripts/anki_vocab.py add    teded/002-Is-salt-... /tmp/cards.json   # ساختن کارت‌ها از فایل مثال‌ها
```

مدل و قالب از پیش در Anki هست (`IELTS Vocab`)؛ با تغییر خواستهٔ ظاهر، همان را ویرایش کن و `ensure-model` را دوباره بزن.

## ۲. جریان کار وقتی کاربر یک ویدیو/تمرین را صدا می‌زند

1. **شناسهٔ تمرین** را پیدا کن. کاربر معمولاً شماره می‌دهد («ویدیوی ۵»). در `data/<مجموعه>/` فایل `<NNN>-<slug>` را پیدا کن؛ آرگومان = `teded/005-<slug>`. شمارهٔ سه‌رقمی = همان «ویدیوی N».
2. `ensure-model` (یک‌بار در جلسه کافی است؛ بی‌خطر تکرار می‌شود).
3. `list <drill>`. خروجی JSON می‌دهد: برای هر واژه، `w` (کلید دقیق)، `sentence` (انگلیسی همان واحد)، `sentence_fa`، `meaning_fa`، `definition` (`m`)، `more`. اگر `todo: 0` بود، همه کارت دارند؛ به کاربر بگو.
4. **برای هر واژۀ باقی‌مانده دو مثال تازه بنویس** (بخش ۳). فایل `/tmp/cards.json` را بساز و با `add <drill> /tmp/cards.json` اجرا کن. برای حجم زیاد، دسته‌های ~۲۸تایی بساز و هر دسته را جدا `add` کن تا خطاها محدود بمانند.
5. `list` را دوباره بزن؛ تا `todo` صفر نشده، ادامه بده.
6. خلاصه بده: چند کارت اضافه شد، کدام واژه‌ها `hl` یدویی خواستند.

## ۳. قواعد مثال‌ها (مهم‌ترین و تنها کار دستی)

قالب `cards.json` — هر کلید، همان `w` از خروجی `list`:

```json
{
  "invasive": {
    "ex1": ["Kudzu is an invasive plant that has taken over the American South.",
            "کودزو گیاهی مهاجم است که بخش‌های وسیعی از جنوب آمریکا را در برگرفته است."],
    "ex2": ["The lionfish is an invasive species in the Caribbean Sea.",
            "ماهی شیری گونه‌ای مهاجم در دریای کارائیب است."]
  },
  "to bury": {
    "hl": "long <span class=\"hl\">buried</span> in the earth after ancient seas evaporated.",
    "ex1": ["The dog loves to bury its bones.", "سگ عاشقِ زیرخاک‌کردن استخوان‌هایش است."],
    "ex2": ["They buried the old pipes.", "لوله‌های قدیمی را دفن کردند."]
  }
}
```

- **فقط همان معنای متن ویدیو.** توضیح (`Explanation`) خودکار از `m` و `more` ساخته می‌شود و یک‌معناست؛ پس مثال‌ها هم باید **همان معنا** را داشته باشند و نه معنای دیگر واژه (برای `trample` مثالِ «له‌کردن زیر پا»، نه «پایمال‌کردنِ حقوق»؛ برای `note` معنای «ته‌مزه»، نه «یادداشت»).
- **معنی‌ها را تکرار نکن.** `sentence` در کارت هست؛ مثال‌ها باید **زمینهٔ تازه** و مستقل باشند، نه بازنویسی همان جملهٔ ویدیو.
- **فارسی باید بومی و روان باشد**، نه ترجمه‌لغظی (بک‌سلاش). این خطِ قرمز همیشگیِ کاربر است؛ اگر ترجمه‌ای کِلیشه‌ای/ترجمه‌ای به‌نظرت رسید، بازنویسی‌اش کن.
- دو مثال، دو خطِ مجزای انگلیسی+فارسی؛ لازم نیست به ویدیو ربط داشته باشند.
- **هایلایت (اختیاری):** اسکریت خودکار واژه را در جملهٔ ویدیو هایلایت می‌کند. اگر در ته‌جمع `add`، واژه‌ای در «no auto-highlight» آمد (فعل‌های بی‌قاعده مثل `bury→buried`، یا عبارتی که با همان کلمه شروع می‌شود مثل `as for`، یا کلمه‌ای کوتاه‌تر از ۳ حرف مثل `up`)، با کلید `hl` همان جملۀ ویدیو را کامل بده و خودت `<span class="hl">…</span>` را دور واژهٔ درست بگذار. بقیه را رها کن؛ بدون هایلایت هم کارت سالم است.
- **توضیح سفارشی (اختیاری):** برای اصطلاحاتی که با `m` خام، توضیح‌شان خشک درمی‌آید، با کلید `expl` متن انگلیسیِ کامل‌تر بنویس. برای اکثر واژه‌ها لازم نیست.

## ۴. بازبینی و پاک‌سازی

- تعداد کل: `list` (باید `todo: 0`).
- اگر کاربر ظاهر/معنایی را خواست عوض شود: نوت را با `updateNoteFields` درست کن (`{"note":{"id":<noteId>,"fields":{…}}}`) یا کل کارت را دوباره بساز (حذفِ `findNotes`/`deleteNotes` بعد `add`).
- **دست به `app/` نزن.** این اسکیل فقط به Anki و `scripts/anki_vocab.py` کار دارد.

## ۵. کارتِ مدل و ظاهر (مرجع، برای ویرایش)

نوت‌تایپ `IELTS Vocab`، فیلدها به این ترتیب:
`Meaning_FA, Word_EN, Sentences_EN, Sentence_FA, Explanation, Ex1_EN, Ex1_FA, Ex2_EN, Ex2_FA, Source`

- **Front:** `{{Meaning_FA}}` راست‌چین + سرنخ انگلیسی چپ‌چین.
- **Back:** سرِواژهٔ گرادیانی + دکمۀ `{{tts:en_US:Word_EN}}`؛ «In the video» (یک بار، با `{{tts:en_US:Sentences_EN}}` + فارسی)؛ «What it means here»؛ «Examples ۱ و ۲» (هر کدام `{{tts:en_US:ExN_EN}}` + فارسی)؛ و در پایین `{{Source}}` (نام ویدیو).
- صوت از TTS داخلیِ خود Anki است (`en_US`) — آفلاین و روی دسکتاپ و موبایل کار می‌کند؛ هیچ فایل MP3 لازم نیست.

## ۶. آنچه نباید بکنی

- چندمعنایی ننویس؛ توضیح و مثال‌ها باید تک‌معنا و مطابق ویدیو باشند.
- مثال از خودِ جملهٔ ویدیو نساز.
- `anki --version` نزن؛ کارت‌ها را در فایل متنی در مخزن کامیت نکن (جایشان Anki است).
- اگر AnkiConnect جواب نداد، **بایست و بگو**، نه اینکه حدس بزنی کارت ساخته شد.
