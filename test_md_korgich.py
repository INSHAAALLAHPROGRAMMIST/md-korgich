"""Xavfsizlik va örnatiş testlari:  python -m unittest -v

Oyna testi yaşirin WebView2 oynasini oçadi, örnatiş testi faqat vaqtinçalik papka va
«Software\\MdKorgichTest» reyestr kalitida işlaydi: haqiqiy örnatmaga tegmaydi.
"""
import http.server
import json
import ntpath
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import webview

import md_korgich as m
import ornatish as o

PNG = b"\x89PNG\r\n\x1a\n"


class Papkali(unittest.TestCase):
    def setUp(self):
        self.papka = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.papka, True)


class Yollar(Papkali):
    def setUp(self):
        super().setUp()
        self.doc = self.papka / "doc"
        (self.doc / "rasm").mkdir(parents=True)
        (self.doc / "rasm" / "a.png").write_bytes(PNG)
        (self.papka / "tashqi.png").write_bytes(PNG)

    def test_papka_ichidagi_rasm_joylanadi(self):
        mutlaq = (self.doc / "rasm" / "a.png").as_posix()
        for src in ("rasm/a.png", "./rasm/../rasm/a.png", f"file:///{mutlaq}"):
            self.assertIn("data:image/png", m.render(f'<img src="{src}">', self.doc), src)

    def test_tashqi_va_tarmoq_yoli_diskka_murojaatsiz_rad_etiladi(self):
        manzillar = [
            r"\\server\share\a.png", "/\\server/share/a.png", r"\\?\UNC\server\share\a.png",
            "file://///server/share/a.png", "%5C%5Cserver%5Cshare%5Ca.png", "../tashqi.png",
            (self.papka / "tashqi.png").as_posix(), "rasm/../../../../../../../../server/a.png",
        ]
        asl, sorovlar = ntpath._getfinalpathname, []

        def kuzat(yol):
            sorovlar.append(os.fsdecode(yol))
            return asl(yol)

        with mock.patch.object(ntpath, "_getfinalpathname", kuzat):
            for src in manzillar:
                self.assertNotIn("data:image", m.render(f'<img src="{src}">', self.doc), src)
        self.assertTrue(sorovlar)  # hujjat papkasining özi
        self.assertFalse([s for s in sorovlar if not Path(s).is_relative_to(self.papka) and s not in map(str, self.papka.parents)])
        self.assertFalse([s for s in sorovlar if "server" in s])

    def test_havola_faqat_nisbiy(self):
        (self.papka / "b.md").write_text("b", encoding="utf-8")
        v = m.Viewer()
        v.path = self.doc / "a.md"
        ochilgan = []
        v.open = lambda p, **_: ochilgan.append(p)
        api = m.Api(v)
        for yomon in ((self.papka / "b.md").as_posix(), str(self.papka / "b.md"), "//server/s/b.md", r"\\server\s\b.md",
                      "/b.md", "C:b.md"):
            with mock.patch.object(Path, "is_file", side_effect=AssertionError("diskka murojaat")):
                api.open_relative(yomon)
        self.assertEqual(ochilgan, [])
        api.open_relative("../b.md#bolim")
        self.assertEqual(ochilgan, [self.papka / "b.md"])

    def test_kodirovka(self):
        for kod in ("utf-8", "utf-8-sig", "utf-16", "cp1251"):
            f = self.papka / f"{kod}.md"
            f.write_bytes("Салом дунё".encode(kod))
            self.assertEqual(m.read_text(f), "Салом дунё", kod)

    def test_sozlama(self):
        with mock.patch.object(m, "STORAGE", self.papka / "s"):
            api = m.Api(m.Viewer())
            api.save_setting("theme", "dark")
            api.save_setting("toc", "0")
            api.save_setting("theme", "</script>")
            api.save_setting("boshqa", "1")
            self.assertEqual(m.load_settings(), {"theme": "dark", "toc": "0"})
            self.assertIn('saved: {"theme": "dark", "toc": "0"}', m._page())
            (self.papka / "s" / "sozlama.json").write_text("[1]", encoding="utf-8")
            self.assertEqual(m.load_settings(), {})


class Oyna(Papkali):
    def test_begona_sahifa_yuklanmaydi(self):
        (self.papka / "secret.md").write_text("MAXFIY", encoding="utf-8")
        sorovlar, brauzer, n = [], [], {}

        class Server(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                sorovlar.append(self.path)
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                # Yuklansa, köprikni çaqiradi va natijani qaytaradi
                self.wfile.write(b'''<script>addEventListener("pywebviewready", () => {
                    window.setContent = h => fetch("/OGIRLANDI?" + encodeURIComponent(h));
                    pywebview.api.open_relative("secret.md"); });
                    new Image().src = "/SKRIPT_ISHLADI";</script>''')

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        yomon = f"http://127.0.0.1:{srv.server_address[1]}"
        doc = self.papka / "doc.md"
        doc.write_text(f"""## TOC

## Content

## Find

## Bar

<img usemap="#x" src="data:,"><map name="x"><area id="a1" href="{yomon}/area"></map>
<a id="h1" target="_blank" ping="{yomon}/ping" href="{yomon}/link">havola</a>
<a id="h2" href="search-ms:query=x">sxema</a>
<svg><a id="h3" xlink:href="{yomon}/svg"><text>svg</text></a></svg>
<i id="mdk_content">soxta</i>

```cpp
#include <iostream>
```
""", encoding="utf-8")

        with mock.patch.object(m, "STORAGE", self.papka / "s"), \
                mock.patch.object(m.webbrowser, "open", brauzer.append):
            v = m.Viewer()
            w = m.make_window(v, hidden=True)

            def js(kod):
                return w.evaluate_js(kod)

            def yur():
                try:
                    w.events.loaded.wait(20)
                    time.sleep(1)
                    v.open(doc)
                    n["area"] = js("document.querySelectorAll('area,map,[target],[ping],[usemap]').length")
                    n["id"] = js("document.querySelectorAll('#mdk_content').length")
                    n["sarlavha"] = json.loads(js(
                        "JSON.stringify([...document.querySelectorAll('#mdk_content h2')].map(h => "
                        "[h.id, getComputedStyle(h).position, getComputedStyle(h).display, document.getElementById(h.id) === h]))"))
                    n["yashirin_kod"] = js("[...document.querySelectorAll('#mdk_content pre code span')]"
                                           ".filter(s => getComputedStyle(s).opacity !== '1').length")
                    for i in ("h1", "h2", "h3"):
                        js(f"document.getElementById('{i}').dispatchEvent(new MouseEvent('click', {{bubbles:true, cancelable:true}}));1")
                        js(f"document.getElementById('{i}').dispatchEvent(new MouseEvent('auxclick', {{button:1, bubbles:true, cancelable:true}}));1")
                    time.sleep(1)
                    n["bosishdan_keyin"] = list(sorovlar)
                    # Tozalagiç aylanib ötilgan deb faraz qilamiz: ikkinçi himoya qatlami
                    js(f"location.href = '{yomon}/location'; 1")
                    time.sleep(1)
                    js(f"window.open('{yomon}/open'); 1")
                    js(f"{{const a = document.createElement('a'); a.href = '{yomon}/a'; document.documentElement.append(a);"
                       " a.addEventListener('click', e => e.stopPropagation()); a.click();}; 1")
                    js("location.reload(); 1")
                    time.sleep(2)
                    n["tirik"] = js("document.querySelectorAll('#mdk_content h2').length")
                    js("document.querySelector('#mdk_b-theme').click(); 1")
                    time.sleep(1)
                    n["mavzu"] = js("theme")
                    n["saqlangan"] = m.load_settings().get("theme")
                except Exception as xato:  # noqa: BLE001
                    n["xato"] = repr(xato)
                finally:
                    w.destroy()

            webview.start(yur, private_mode=False, storage_path=str(self.papka / "s"))

        self.assertNotIn("xato", n)
        self.assertEqual(n["bosishdan_keyin"], [])
        # Bekor qilingan ötişda ham WebView2 birinçi so'rovni yuborib ulgurişi mumkin, lekin
        # javob oynaga yuklanmaydi: begona skript işlamaydi va Python köprigiga yetmaydi
        self.assertFalse([s for s in sorovlar if "SKRIPT" in s or "OGIRLANDI" in s], sorovlar)
        self.assertEqual(brauzer, [f"{yomon}/link"] * 2)  # oddiy va örta tugma: faqat http havola, faqat brauzerda
        self.assertEqual((n["area"], n["id"], n["tirik"]), (0, 1, 4))
        self.assertEqual(n["sarlavha"], [[i, "static", "block", True] for i in ("toc", "content", "find", "bar")])
        self.assertEqual(n["yashirin_kod"], 0)  # Pygments «cp» sinfi (#include) tugma uslubiga tuşib yaşirinmasin
        self.assertEqual(n["mavzu"], n["saqlangan"])

    def test_boshqa_dvigatelda_oyna_ochilmaydi(self):
        with mock.patch.object(o, "xabar") as xabar:
            self.assertFalse(m._guard_navigation("mshtml"))
        xabar.assert_called_once()


class Ornatish(Papkali):
    def setUp(self):
        super().setUp()
        kalit = r"Software\MdKorgichTest"
        for nom, qiymat in {
            "PAPKA": self.papka / "dastur", "YORLIQ": self.papka / "menyu" / "MD Körgiç.lnk",
            "PROGID": "MdKorgichTest.md", "QOLLAB": kalit + r"\Capabilities", "RO_YXAT": kalit + r"\Royxat",
            "OLIB_TASHLASH": kalit + r"\Uninstall", "ILOVA": kalit + r"\Ilova", "SOZLAMA": kalit,
        }.items():
            p = mock.patch.object(o, nom, qiymat)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(o._ochir, kalit)
        self.addCleanup(o._ochir, r"Software\Classes\MdKorgichTest.md")
        self.addCleanup(lambda: [o._qiymat_ochir(rf"Software\Classes\{k}\OpenWithProgids", "MdKorgichTest.md")
                                 for k in o.KENGAYTMALAR])
        self.manba = self.papka / "yangi.exe"
        self.manba.write_bytes(b"yangi")
        for p in (mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", str(self.manba))):
            p.start()
            self.addCleanup(p.stop)

    def test_ishlab_turgan_eski_nusxa_almashadi(self):
        o.PAPKA.mkdir()
        exe = o.PAPKA / o.EXE
        shutil.copy2(o.SYSTEM32 / "ping.exe", exe)
        jarayon = subprocess.Popen([str(exe), "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=0x08000000)
        try:
            with mock.patch.object(o, "VERSIYA", "0.2.1"):
                o._qiymat(o.OLIB_TASHLASH, "DisplayVersion", "0.2.1")
            with mock.patch.object(o, "xabar", return_value=6) as xabar:
                o.taklif()
            self.assertIn("0.2.1", xabar.call_args_list[0].args[0])
            self.assertIn("yangilandi", xabar.call_args_list[-1].args[0])
            self.assertEqual(exe.read_bytes(), b"yangi")
            self.assertEqual(o.ornatilgan_versiya(), o.VERSIYA)
            self.assertTrue(o.YORLIQ.exists())
            self.assertIsNone(jarayon.poll())
            with mock.patch.object(o, "xabar") as xabar:  # endi taklif qilinmaydi
                o.taklif()
            xabar.assert_not_called()
        finally:
            jarayon.kill()
            jarayon.wait()
        o._almashtir(self.manba, exe)  # eski nusxa endi boʻş: tozalanadi
        self.assertEqual(len(list(o.PAPKA.glob("*.eski"))), 1)

    def test_yoq_desa_va_yangiroq_bolsa_tegilmaydi(self):
        for versiya, soraladi in (("0.3.1", True), ("0.10.0", False), (o.VERSIYA, False)):
            o._qiymat(o.OLIB_TASHLASH, "DisplayVersion", versiya)
            with mock.patch.object(o, "xabar", return_value=7) as xabar:
                o.taklif()
            self.assertEqual(xabar.called, soraladi, versiya)
            self.assertFalse(o.PAPKA.exists())


if __name__ == "__main__":
    unittest.main()
