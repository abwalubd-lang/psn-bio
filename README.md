# مصمم بايو السوني

موقع ثابت لتصميم بايو PSN برموز السوني الخاصة. افتح `index.html` مباشرة، أو انشر المجلد على أي استضافة ثابتة مثل GitHub Pages.

رموز السوني أكواد Unicode من المنطقة الخاصة (Private Use Area)، وأشكالها موجودة في خط الجهاز فقط. الموقع فيه خط خاص (`symbols-font.css`) يرسم شكل كل رمز على نفس كوده، والنسخ ينسخ الكود الأصلي.

## تعديل الرموز

- `tools/codes.json`: كود كل رمز.
- `tools/build.py`: اسم كل رمز ورسمته. يولّد `symbols.js` و`symbols-font.css`، فلا تعدلهم باليد.

```
pip install fonttools brotli skia-pathops uharfbuzz
python3 tools/build.py مجلد_الخطوط
```

مجلد الخطوط فيه `NotoSansSC.ttf` و`NotoSansArabic.ttf` و`NotoSansThai.ttf` و`ThaiLooped.ttf` (وهو Noto Sans Thai Looped) من Google Fonts.

## المصادر

بعض الأشكال من Simple Icons (CC0) وMaterial Design Icons (Apache 2.0)، والحروف من Noto Sans (OFL). الشعارات ملك لأصحابها، والموقع غير تابع لسوني.

لتحويل صورة شفافة إلى رمز ملون: `python3 tools/trace.py صورة.png tools/art/ID.json` ثم أعد البناء (يحتاج `pillow` و`vtracer`).
