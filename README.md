# MD Körgiç

Windows uçun reklamasiz Markdown körgiç: `.md` faylni çiroyli körinişda oçadi. Fayl özgarsa, oyna özi yangilanadi.

Sahifasi va yuklab oliş: [asqotar.uz/ilova/md-korgich](https://asqotar.uz/ilova/md-korgich/)

<img src="docs/ekran-oyna.png" width="700" alt="Ekran rasmi">

## Imkoniyatlar

- Sarlavhalar, röyxatlar, jadvallar, çizilgan matn, vazifa röyxatlari (`- [x]`), izohlar (sahifa oxirida), ta'rif röyxatlari, kod bloklari (til böyiça rangli), iqtibos, rasm.
- Formulalar (LaTeX): satr içida `$E=mc^2$`, alohida satrda `$$ ... $$` (KaTeX). Sxemalar: ` ```mermaid ` bloki (Mermaid, `flowchart`, `sequenceDiagram` va boşqalar); mavzu özgarsa sxema qayta çiziladi. Ikkalasi ham internetsiz işlaydi, kutubxonalar faqat kerak bölganda yuklanadi. Pul belgisi («$5 va $10») formula hisoblanmaydi.
- Ustki YAML qismi (`---` ichidagi sarlavha va boşqa maydonlar) körsatilmaydi.
- Mundarija paneli (`Ctrl+B`): sarlavhalar böyiça ötiş, hozirgi bölim belgilanib turadi.
- Matn böyiça qidiruv (`Ctrl+F`): barça moslik belgilanadi, `Enter` / `Shift+Enter` yoki `F3` bilan keyingisiga ötiladi, `Esc` yopadi.
- Yoruğ va qoronği mavzu (`Ctrl+D`); dastlab Windows sozlamasiga qaraydi, tanlovingiz eslab qolinadi.
- Fayl oçiş: `Ctrl+O`, fayl oynaga tortib taşlanadi yoki faylni öng tugma bilan bosib «Birga oçiş» → «MD Körgiç».
- Fayl özgarsa, oyna özi yangilanadi va sahifadagi joyingiz saqlanadi. Matn muharririda yozib turganda yonida körib turişga qulay.
- Hujjat papkasi içidagi rasmlar (`png`, `jpg`, `gif`, `webp`, `bmp`, `ico`, `avif`, `svg`; 30 MB gaça) hujjatning özida körsatiladi. Papkadan taşqaridagi yö'llar (`..\rasm.png`, `C:\...`) va boşqa fayl turlari öqilmaydi. `svg` rasmdagi animatsiya işlaydi, skript işlamaydi. `.md` fayllarga olib boruvçi nisbiy havolalar ham şu oynada oçiladi, `http`, `https`, `mailto` havolalari esa brauzerda.
- Faylning matni UTF-8, UTF-16 (BOM belgisi bilan), bölmasa Windows-1251 yoki 1252 deb o'qiladi.
- Xavfsizlik: oynaga dasturning öz sahifasidan boşqa heç narsa yuklanmaydi, tarmoqdagi (`\\server\...`) rasm va hujjat yöllariga murojaat qilinmaydi. Hujjatdagi `script`, `iframe`, `form`, `style`, `noscript`, `template`, `foreignObject`, `area` kabi teglar, `on...` atributlari va `javascript:` havolalari olib tashlanadi. Tozalangan HTML qayta matnga aylantirilmaydi, tugunlar bevosita köçiriladi. Sahifa içida `fetch` va forma yuborişni Content-Security-Policy to'sadi. Inline SVG animatsiyasi (`animate`, `animateTransform`, `set`) saqlanadi, lekin `href` yoki hodisa atributini özgartirmoqçi bölganlari öçiriladi; `<use>` faqat sahifa içidagi `#id` bilan qoladi.

## Örnatiş

`MdKorgich.exe` ni oçing. Birinçi işga tuşişda dastur örnatişni taklif qiladi. «Ha» desangiz:

- dastur `%LOCALAPPDATA%\Programs\MdKorgich` papkasiga nusxalanadi, administrator huquqi söralmaydi;
- `.md` va `.markdown` fayl uçun dastur «Birga oçiş» röyxatida, «Qaysi dastur bilan oçiş» oynasida va Windows'ning «Standart ilovalar» sozlamasida körinadi. Öng tugma menyusiga alohida band qöşilmaydi;
- Başlat menyusiga yorliq qöşiladi;
- Windows sozlamalarida («Ilovalar» bölimi) olib tashlaş yozuvi paydo böladi.

«Yöq» desangiz, dastur örnatilmasdan işlayveradi. Bu savol faqat bir marta söraladi.

Yangilaş: yangi `MdKorgich.exe` ni oçing. Kompyuterda eski versiya örnatilgan bölsa, dastur uni yangilaşni taklif qiladi.

Buyruq qatoridan: `MdKorgich.exe --install` va `MdKorgich.exe --uninstall` (`--quiet` qöşilsa, xabar oynasi çiqmaydi). Olib tashlaş reyestr yozuvlarini, yorliqni va dastur papkasini öçiradi; `%LOCALAPPDATA%\MdKorgich` (mavzu va mundarija tanlovi) qoladi.

`.md` faylni ikki marta bosib oçiş uçun Windows buni özingiz belgilaşingizni talab qiladi: faylni öng tugma bilan bosing, «Birga oçiş» → «Boşqa ilovani tanlaş» → «MD Körgiç», «Doim» katakçasini yoqing. Yoki Windows sozlamalarida «Standart ilovalar» → `.md` ni tanlang.

Dastur raqamli imzolanmagan. Internetdan yuklab olinganda Windows «Windows protected your PC» oynasini körsatişi mumkin: «More info», keyin «Run anyway».

## Talablar

- Windows 10 va undan yangisi. Dastur Microsoft Edge WebView2 ni işlatadi (Windows 11 da ham, yangilangan Windows 10 da ham odatda bor).
- Windows 10 da sinalgan. Windows 11 da, 32 bitli Windows da va katta (bir necha MB) hujjatlarda sinalmagan.

## Yiğiş

```
python -m venv .venv
.venv\Scripts\activate
build.bat
```

`build.bat` boğliqliklarni (`requirements.txt`) va PyInstaller'ni örnatadi, `dist\MdKorgich.exe` ni yiğadi. Yiğmasdan işga tuşiriş: `python md_korgich.py sinov.md`.

Fayllar: `md_korgich.py` — dastur va oyna; `ornatish.py` — örnatiş va olib tashlaş; `test_md_korgich.py` — xavfsizlik va örnatiş testlari (`python -m unittest`); `sinov.md` — barcha imkoniyatlarni körsatadigan misol (xavfsizlik sinovi bilan); `ikonka.svg` va `mdkorgich.ico` — ikonka.

## Maxfiylik

Dasturning özi internetga ulanmaydi va heç narsa yubormaydi. Yagona istisno: hujjatning özida `http` yoki `https` manzilli rasm bölsa (masalan, README'dagi nişon), uni körsatiş uçun şu manzilga so'rov ketadi, xuddi brauzerdagidek. Internetsiz körmoqçi bölsangiz, hujjatdagi rasmlarni faylga köçiring. Mavzu va mundarija tanlovi kompyuteringizdagi `%LOCALAPPDATA%\MdKorgich` papkasida turadi.

## Litsenziya

Hippocratic License 3.0 (modullar: Copyleft, Military Activities) va muallifning qöşimça şartlari: `LICENSE`, özbekça tuşuntirişi `LICENSE-uz.md`. Bu oçiq manba (open source) litsenziyasi emas, çunki işlatiş sohasini çeklaydi. Uçinçi tomon kutubxonalari: `NOTICE.md`.
