"""MD Körgiç — .md faylni chiroyli körinişda oçadi.

Işlatiliş:  python md_korgich.py [fayl.md]
Fayl özgarsa, oyna özi yangilanadi (sahifadagi joyingiz saqlanadi).
"""
from __future__ import annotations

import base64
import codecs
import html as htmllib
import json
import os
import re
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import unquote

import webview
from markdown_it import MarkdownIt
from mdit_py_plugins.deflist import deflist_plugin
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.front_matter import front_matter_plugin
from mdit_py_plugins.tasklists import tasklists_plugin
from pygments import highlight as pyg_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

APP_NAME = "MD Körgiç"
MD_EXTS = {".md", ".markdown", ".mdown", ".mkd", ".txt"}
MAX_INLINE_IMAGE = 30 * 1024 * 1024  # 30 MB
# Sahifaga faqat şu rasmlar joylanadi (boşqa fayl turlari hec qaçon öqilmaydi).
IMAGE_MIME = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".jpe": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp", ".ico": "image/x-icon",
    ".avif": "image/avif", ".svg": "image/svg+xml",
}

# --------------------------------------------------------------------------- #
#  Markdown -> HTML
# --------------------------------------------------------------------------- #

_FORMATTER = HtmlFormatter(nowrap=True)


def _highlight(code: str, lang: str, _attrs) -> str:
    name = (lang or "").strip().split()[0] if (lang or "").strip() else ""
    if name.lower() == "mermaid":  # sxema: JS tomonda çiziladi
        return f'<pre class="mermaid-src">{htmllib.escape(code)}</pre>'
    try:
        lexer = get_lexer_by_name(name) if name else TextLexer()
    except ClassNotFound:
        lexer = TextLexer()
    body = pyg_highlight(code, lexer, _FORMATTER)
    return (
        f'<pre class="highlight" data-lang="{htmllib.escape(name)}">'
        f"<code>{body}</code></pre>"
    )


def _slugify(text: str) -> str:
    text = re.sub(r"[^\w\- ]", "", text.lower(), flags=re.UNICODE)
    return text.strip().replace(" ", "-")


def _heading_ids(state) -> None:
    used: dict[str, int] = {}
    toks = state.tokens
    for i, tok in enumerate(toks):
        if tok.type != "heading_open" or i + 1 >= len(toks):
            continue
        inline = toks[i + 1]
        text = "".join(
            c.content for c in (inline.children or []) if c.type in ("text", "code_inline")
        )
        slug = _slugify(text) or "bo'lim"
        n = used.get(slug, 0)
        used[slug] = n + 1
        tok.attrSet("id", slug if n == 0 else f"{slug}-{n}")


def _build_md() -> MarkdownIt:
    md = MarkdownIt(
        "commonmark",
        {"html": True, "linkify": False, "typographer": False, "highlight": _highlight},
    )
    md.enable(["table", "strikethrough"])
    md.use(tasklists_plugin, enabled=False)
    md.use(footnote_plugin)
    md.use(deflist_plugin)
    md.use(front_matter_plugin)
    md.use(dollarmath_plugin, allow_space=False, allow_digits=False, double_inline=True)
    md.core.ruler.push("heading_ids", _heading_ids)
    return md


_MD = _build_md()
_IMG_SRC = re.compile(r"(<img\b[^>]*?\bsrc=)([\"'])(.*?)\2", re.I | re.S)


def _inline_local_images(page: str, base: Path) -> str:
    try:
        root = base.resolve()
    except OSError:
        return page

    def repl(m: re.Match) -> str:
        src = htmllib.unescape(m.group(3)).strip()
        if re.match(r"^(https?:|data:|//)", src, re.I):
            return m.group(0)
        if src.lower().startswith("file:///"):
            src = src[8:]
        raw = unquote(src.split("#")[0].split("?")[0])
        mime = IMAGE_MIME.get(Path(raw).suffix.lower())
        if mime is None:  # rasm emas (.env, .txt, .py ...): öqilmaydi
            return m.group(0)
        # Avval faqat matn bö'yiça tekşiruv: \\server\... yö'liga diskdan murojaat qilinsa,
        # Windows şu serverga ulanib, foydalanuvçi hisobini yuborişi mumkin.
        path = Path(os.path.normpath(root / raw))
        if not path.is_relative_to(root):
            return m.group(0)
        try:
            real = path.resolve()  # symlink ni yeçadi
            if not real.is_relative_to(root):  # hujjat papkasidan taşqari: öqilmaydi
                return m.group(0)
            if real.is_file() and real.stat().st_size <= MAX_INLINE_IMAGE:
                data = base64.b64encode(real.read_bytes()).decode("ascii")
                return f'{m.group(1)}"data:{mime};base64,{data}"'
        except (OSError, ValueError):
            pass
        return m.group(0)

    return _IMG_SRC.sub(repl, page)


def render(text: str, base: Path) -> str:
    return _inline_local_images(_MD.render(text), base)


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):  # masalan, PowerShell 5 dagi «>»
        return raw.decode("utf-16", errors="replace")
    for enc in ("utf-8-sig", "cp1251", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


# --------------------------------------------------------------------------- #
#  Sozlamalar (sahifada localStorage işlamaydi: uning manzili yöq)
# --------------------------------------------------------------------------- #

STORAGE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MdKorgich"
SETTINGS = {"theme": ("light", "dark"), "toc": ("0", "1")}


def load_settings() -> dict[str, str]:
    try:
        data = json.loads((STORAGE / "sozlama.json").read_text(encoding="utf-8"))
        return {k: data[k] for k, ok in SETTINGS.items() if data.get(k) in ok}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def save_setting(key: str, value: str) -> None:
    data = load_settings() | {key: value}
    STORAGE.mkdir(parents=True, exist_ok=True)
    tmp = STORAGE / "sozlama.tmp"
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, STORAGE / "sozlama.json")


# --------------------------------------------------------------------------- #
#  Viewer (holat) va JS API
# --------------------------------------------------------------------------- #

class Viewer:
    def __init__(self) -> None:
        self.window: webview.Window | None = None
        self.path: Path | None = None
        self._sig: tuple[float, int] | None = None
        self._lock = threading.Lock()

    def open(self, path: Path, keep_scroll: bool = False) -> None:
        path = path.resolve()
        with self._lock:
            try:
                st = path.stat()
                body = render(read_text(path), path.parent)
                err = None
            except Exception as exc:  # noqa: BLE001
                body, err = "", f"{type(exc).__name__}: {exc}"
            if err and keep_scroll:
                return  # fayl vaqtinça band: eski mazmun qoladi, watch yana urinadi
            if err:
                body = f'<div class="err">Faylni öqib bö\'lmadi:<br><code>{htmllib.escape(err)}</code></div>'
            else:
                self.path = path
                self._sig = (st.st_mtime, st.st_size)
        if self.window is None:
            return
        self.window.set_title(f"{path.name} — {APP_NAME}")
        self.window.evaluate_js(
            "setContent(%s,%s,%s,%s)"
            % (
                json.dumps(body),
                json.dumps(path.name),
                json.dumps(str(path)),
                "true" if keep_scroll else "false",
            )
        )

    def watch(self) -> None:
        while True:
            time.sleep(0.5)
            p = self.path
            if p is None:
                continue
            try:
                st = p.stat()
            except OSError:
                continue  # fayl vaqtinça yöq (saqlanmoqda)
            if (st.st_mtime, st.st_size) != self._sig:
                time.sleep(0.15)  # yozilişi tugashini kut
                if self.path == p:  # şu orada boşqa fayl oçilgan bölişi mumkin
                    self.open(p, keep_scroll=True)


class Api:
    """JS'dan çaqiriladi. Ommaviy atributlar yöq — faqat metodlar."""

    def __init__(self, viewer: Viewer) -> None:
        self._v = viewer

    def open_dialog(self) -> None:
        w = self._v.window
        if w is None:
            return
        kind = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
        if kind is None:
            kind = webview.OPEN_DIALOG
        start = str(self._v.path.parent) if self._v.path else ""
        res = w.create_file_dialog(
            kind,
            directory=start,
            allow_multiple=False,
            file_types=(
                "Markdown (*.md;*.markdown;*.mdown;*.mkd;*.txt)",
                "Hamma fayllar (*.*)",
            ),
        )
        if res:
            self._v.open(Path(res[0]))

    def open_relative(self, href: str) -> None:
        if self._v.path is None:
            return
        raw = unquote(href.split("#")[0].split("?")[0])
        rel = Path(raw)
        if rel.drive or rel.root:  # faqat nisbiy yö'l: mutlaq va tarmoq yö'li diskka murojaatsiz rad etiladi
            return
        target = Path(os.path.normpath(self._v.path.parent / rel))
        if target.suffix.lower() in MD_EXTS and target.is_file():
            self._v.open(target)

    def lib(self, name: str) -> str:
        """Formula/sxema kutubxonasini (faqat kerak bö'lganda) JS'ga beradi."""
        files = {"katex-js": "katex.min.js", "katex-css": "katex.css", "mermaid": "mermaid.min.js"}
        fn = files.get(name)
        if fn is None:
            return ""
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "vendor"
        return (base / fn).read_text(encoding="utf-8")

    def save_setting(self, key: str, value: str) -> None:
        if value in SETTINGS.get(key, ()):
            save_setting(key, value)

    def open_external(self, url: str) -> None:
        if re.match(r"^(https?://|mailto:)", url, re.I):
            webbrowser.open(url)


# --------------------------------------------------------------------------- #
#  Oyna (HTML + CSS + JS)
# --------------------------------------------------------------------------- #

SHELL = r"""<!DOCTYPE html>
<html lang="uz"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob: http: https:; font-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'; object-src 'none'; frame-src 'none'">
<title>MD Körgiç</title>
<style>
:root{
  --bg:#ffffff; --fg:#1f2328; --muted:#656d76; --border:#d0d7de; --soft:#f6f8fa;
  --accent:#0969da; --code-bg:#f6f8fa; --quote:#d0d7de; --bar:#ffffffee; --sel:#b6d6fd;
  --toc-w:260px;
}
[data-theme=dark]{
  --bg:#0d1117; --fg:#e6edf3; --muted:#8d96a0; --border:#30363d; --soft:#161b22;
  --accent:#4493f8; --code-bg:#161b22; --quote:#3d444d; --bar:#0d1117ee; --sel:#1f4b8a;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:60px}
body{margin:0;background:var(--bg);color:var(--fg);
  font:16px/1.65 -apple-system,"Segoe UI",system-ui,Roboto,"Helvetica Neue",Arial,sans-serif}
::selection{background:var(--sel)}
#mdk_bar{position:fixed;top:0;left:0;right:0;height:44px;display:flex;align-items:center;gap:6px;
  padding:0 10px;background:var(--bar);backdrop-filter:blur(8px);border-bottom:1px solid var(--border);z-index:20}
#mdk_bar button{height:30px;min-width:30px;padding:0 10px;border:1px solid transparent;border-radius:6px;
  background:transparent;color:var(--fg);font:inherit;font-size:14px;cursor:pointer}
#mdk_bar button:hover{background:var(--soft);border-color:var(--border)}
#mdk_bar button:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
#mdk_fname{flex:1;min-width:0;text-align:center;color:var(--muted);font-size:13px;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;direction:rtl}
#mdk_fname bdi{direction:ltr}
#mdk_toc{position:fixed;top:44px;bottom:0;left:0;width:var(--toc-w);overflow:auto;padding:14px 10px 30px;
  border-right:1px solid var(--border);background:var(--bg);font-size:13.5px;z-index:10}
#mdk_toc.hidden{display:none}
#mdk_toc a{display:block;padding:3px 8px;border-radius:5px;color:var(--muted);text-decoration:none;
  border-left:2px solid transparent;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#mdk_toc a:hover{color:var(--fg);background:var(--soft)}
#mdk_toc a.on{color:var(--accent);border-left-color:var(--accent);background:var(--soft)}
#mdk_toc .l2{padding-left:20px}#mdk_toc .l3{padding-left:32px}#mdk_toc .l4{padding-left:44px}
#mdk_toc .empty{color:var(--muted);padding:6px 8px}
#mdk_wrap{padding:44px 0 0 0;transition:padding .12s}
body.toc-on #mdk_wrap{padding-left:var(--toc-w)}
#mdk_content{max-width:880px;margin:0 auto;padding:28px 32px 90px;word-wrap:break-word}

/* ---- markdown stili ---- */
#mdk_content>:first-child{margin-top:0}
#mdk_content h1,#mdk_content h2,#mdk_content h3,#mdk_content h4,#mdk_content h5,#mdk_content h6{margin:1.6em 0 .6em;font-weight:600;line-height:1.25}
#mdk_content h1{font-size:2em;padding-bottom:.3em;border-bottom:1px solid var(--border)}
#mdk_content h2{font-size:1.5em;padding-bottom:.3em;border-bottom:1px solid var(--border)}
#mdk_content h3{font-size:1.25em}#mdk_content h4{font-size:1em}
#mdk_content h5{font-size:.875em}#mdk_content h6{font-size:.85em;color:var(--muted)}
#mdk_content p,#mdk_content ul,#mdk_content ol,#mdk_content dl,#mdk_content table,#mdk_content pre,#mdk_content blockquote,#mdk_content details{margin:0 0 16px}
#mdk_content a{color:var(--accent);text-decoration:none}#mdk_content a:hover{text-decoration:underline}
#mdk_content ul,#mdk_content ol{padding-left:2em}
#mdk_content li+li{margin-top:.25em}
#mdk_content li>p{margin-top:16px}
#mdk_content .task-list-item{list-style:none}
#mdk_content .task-list-item input{margin:0 .5em 0 -1.4em;vertical-align:middle}
#mdk_content blockquote{padding:0 1em;color:var(--muted);border-left:.25em solid var(--quote)}
#mdk_content hr{height:2px;border:0;background:var(--border);margin:24px 0}
#mdk_content img{max-width:100%;height:auto}
#mdk_content code{font:85% ui-monospace,"Cascadia Code",Consolas,"SFMono-Regular",monospace;
  background:var(--code-bg);padding:.2em .4em;border-radius:6px}
#mdk_content pre{position:relative;background:var(--code-bg);border:1px solid var(--border);border-radius:8px;
  padding:14px 16px;overflow:auto;line-height:1.45}
#mdk_content pre code{background:none;padding:0;font-size:13.5px;white-space:pre}
pre.highlight{background:var(--code-bg)!important}
#mdk_content pre .mdk-nusxa{position:absolute;top:6px;right:6px;opacity:0;transition:opacity .12s;
  height:26px;padding:0 9px;font-size:12px;border:1px solid var(--border);border-radius:6px;
  background:var(--bg);color:var(--muted);cursor:pointer}
#mdk_content pre:hover .mdk-nusxa,#mdk_content pre .mdk-nusxa:focus-visible{opacity:1}
#mdk_content pre[data-lang]:not([data-lang=""])::before{content:attr(data-lang);position:absolute;right:70px;top:9px;
  font-size:11px;color:var(--muted);text-transform:lowercase;opacity:.8}
#mdk_content .tw{overflow-x:auto;margin:0 0 16px}
#mdk_content table{border-collapse:collapse;margin:0;display:table;min-width:50%}
#mdk_content th,#mdk_content td{border:1px solid var(--border);padding:6px 13px}
#mdk_content th{background:var(--soft);font-weight:600}
#mdk_content tr:nth-child(2n) td{background:color-mix(in srgb,var(--soft) 55%,transparent)}
#mdk_content kbd{border:1px solid var(--border);border-bottom-width:2px;border-radius:5px;padding:1px 6px;font-size:.85em;background:var(--soft)}
#mdk_content details{border:1px solid var(--border);border-radius:8px;padding:8px 14px}
#mdk_content summary{cursor:pointer;font-weight:600}
#mdk_content dt{font-weight:600;margin-top:12px}#mdk_content dd{margin:0 0 8px 1.5em}
#mdk_content .footnotes{font-size:.9em;color:var(--muted)}
#mdk_content .footnotes-sep{margin-top:32px}
#mdk_content sup.footnote-ref a,#mdk_content .footnote-backref{text-decoration:none}
.math.block{display:block;overflow-x:auto;overflow-y:hidden;margin:0 0 16px;text-align:center;padding:4px 0}
.math.merr{color:#cf222e}
.mdiagram{margin:0 0 16px;text-align:center;overflow-x:auto}
.mdiagram svg{max-width:100%;height:auto}
.mdiagram.bad{text-align:left;border:1px solid #cf222e;background:#cf222e18;border-radius:8px;padding:10px 14px}
.mdiagram .merr-t{color:#cf222e;font-size:13px;margin-bottom:8px}
.err{border:1px solid #cf222e;background:#cf222e18;border-radius:8px;padding:14px 16px}
#mdk_welcome{text-align:center;margin-top:18vh;color:var(--muted)}
#mdk_welcome h1{border:0;color:var(--fg);font-size:1.8em;margin-bottom:.3em}
#mdk_welcome kbd{margin:0 2px}
#mdk_find{position:fixed;top:52px;right:16px;z-index:30;display:none;align-items:center;gap:4px;padding:6px 8px;
  background:var(--bg);border:1px solid var(--border);border-radius:8px;box-shadow:0 4px 16px #0003}
#mdk_find.on{display:flex}
#mdk_find input{width:200px;height:28px;padding:0 8px;border:1px solid var(--border);border-radius:6px;
  background:var(--soft);color:var(--fg);font:inherit;font-size:14px}
#mdk_find input:focus{outline:2px solid var(--accent);outline-offset:0}
#mdk_find button{height:28px;min-width:28px;padding:0 6px;border:1px solid transparent;border-radius:6px;
  background:transparent;color:var(--fg);font:inherit;font-size:14px;cursor:pointer}
#mdk_find button:hover{background:var(--soft);border-color:var(--border)}
#mdk_find .cnt{min-width:54px;text-align:center;color:var(--muted);font-size:12.5px}
::highlight(find-all){background:#ffd33d99;color:inherit}
::highlight(find-cur){background:#ff9632;color:#000}
body.drag #mdk_wrap{outline:3px dashed var(--accent);outline-offset:-12px}
/*PYGMENTS*/
</style></head>
<body>
<div id="mdk_bar">
  <button id="mdk_b-toc" title="Mundarija (Ctrl+B)" aria-label="Mundarija">&#9776;</button>
  <div id="mdk_fname"><bdi>Fayl tanlanmagan</bdi></div>
  <button id="mdk_b-open" title="Fayl oçiş (Ctrl+O)">Oç…</button>
  <button id="mdk_b-theme" title="Mavzuni almaştir (Ctrl+D)" aria-label="Mavzu">&#9680;</button>
</div>
<div id="mdk_find" role="search">
  <input id="mdk_find-q" type="text" placeholder="Qidiruv…" aria-label="Qidiruv" autocomplete="off" spellcheck="false">
  <span class="cnt" id="mdk_find-n"></span>
  <button id="mdk_find-prev" title="Oldingi (Shift+Enter)" aria-label="Oldingi">&#8593;</button>
  <button id="mdk_find-next" title="Keyingi (Enter)" aria-label="Keyingi">&#8595;</button>
  <button id="mdk_find-x" title="Yopiş (Esc)" aria-label="Yopiş">&#10005;</button>
</div>
<nav id="mdk_toc" class="hidden" aria-label="Mundarija"></nav>
<div id="mdk_wrap"><article id="mdk_content">
  <div id="mdk_welcome">
    <h1>MD Körgiç</h1>
    <p>Markdown faylni bu yerga taşlang<br>yoki <kbd>Ctrl</kbd>+<kbd>O</kbd> bosib tanlang.</p>
    <p style="font-size:13px"><kbd>Ctrl</kbd>+<kbd>B</kbd> mundarija &nbsp;·&nbsp; <kbd>Ctrl</kbd>+<kbd>D</kbd> mavzu &nbsp;·&nbsp; <kbd>Ctrl</kbd>+<kbd>F</kbd> qidiruv</p>
  </div>
</article></div>
<script>
"use strict";
const $ = s => document.querySelector(s);
const content = $('#mdk_content'), toc = $('#mdk_toc');
const store = {
  saved: {/*SOZLAMA*/},
  get(k, d){ return this.saved[k] ?? d; },
  set(k, v){ this.saved[k] = v; pywebview.api.save_setting(k, v); }
};

/* ---- mavzu ---- */
function applyTheme(t){ document.documentElement.setAttribute('data-theme', t); }
let theme = store.get('theme', matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
applyTheme(theme);
function toggleTheme(){ theme = theme === 'dark' ? 'light' : 'dark'; store.set('theme', theme); applyTheme(theme); redrawDiagrams(); }

/* ---- mundarija ---- */
let tocOn = store.get('toc', '1') === '1';
function applyToc(){ toc.classList.toggle('hidden', !tocOn); document.body.classList.toggle('toc-on', tocOn); }
function toggleToc(){ tocOn = !tocOn; store.set('toc', tocOn ? '1' : '0'); applyToc(); }
applyToc();

let heads = [];
function buildToc(){
  heads = [...content.querySelectorAll('h1,h2,h3,h4')].filter(h => h.id);
  toc.innerHTML = '';
  if (!heads.length){ toc.innerHTML = '<div class="empty">Sarlavha yöq</div>'; return; }
  const min = Math.min(...heads.map(h => +h.tagName[1]));
  heads.forEach(h => {
    const a = document.createElement('a');
    a.href = '#' + h.id; a.textContent = h.textContent; a.title = h.textContent;
    a.className = 'l' + (+h.tagName[1] - min + 1);
    a.dataset.id = h.id;
    toc.appendChild(a);
  });
  markActive();
}
function markActive(){
  if (!heads.length) return;
  let cur = heads[0];
  for (const h of heads){ if (h.getBoundingClientRect().top <= 70) cur = h; else break; }
  toc.querySelectorAll('a.on').forEach(a => a.classList.remove('on'));
  const a = toc.querySelector('a[data-id="' + CSS.escape(cur.id) + '"]');
  if (a){ a.classList.add('on'); const r = a.getBoundingClientRect(), t = toc.getBoundingClientRect();
    if (r.top < t.top + 10 || r.bottom > t.bottom - 10) a.scrollIntoView({block:'center'}); }
}
let tick = false;
addEventListener('scroll', () => { if (!tick){ tick = true; requestAnimationFrame(() => { tick = false; markActive(); }); } }, {passive:true});

/* ---- xavfsizlik: skript va hodisa atributlarini olib tashlaymiz ----
   Muhim: tozalangan HTML qayta matnga aylantirilmaydi (innerHTML yöq), tugunlar to'g'ridan-to'g'ri köçiriladi.
   DOMParser'da skript öçiq, sahifada yoqiq: <noscript> kabi teglar ikki xil öqiladi (mXSS), şuning uçun ular öçiriladi. */
const BAD_TAGS = 'script,iframe,object,embed,applet,link,meta,base,form,style,frame,frameset,noscript,noembed,noframes,' +
  'template,xmp,plaintext,portal,foreignObject,area,map';
/* SVG teglari registrga sezgir (animateTransform), şuning uçun nom localName bö'yiça tekşiriladi. */
const HREFISH = /^(xlink:)?href$|^on|^src$|^srcdoc$|^action$|^formaction$|^data$/;
function sanitize(src){
  const doc = new DOMParser().parseFromString(src, 'text/html');
  doc.querySelectorAll(BAD_TAGS).forEach(n => n.remove());
  doc.querySelectorAll('*').forEach(el => {
    const tag = el.localName.toLowerCase();
    if (tag === 'foreignobject') { el.remove(); return; }
    /* SMIL animatsiya xavfsiz, lekin href/hodisa atributini özgartirsa — öçiriladi */
    if (['animate', 'set', 'animatetransform', 'animatemotion'].includes(tag) &&
        HREFISH.test((el.getAttribute('attributeName') || '').trim().toLowerCase())) { el.remove(); return; }
    /* <use> faqat sahifa içidagi #id ga ishora qilsa qoladi */
    if (tag === 'use') {
      const h = (el.getAttribute('href') || el.getAttribute('xlink:href') || '').trim();
      if (!h.startsWith('#')) { el.remove(); return; }
    }
    for (const a of [...el.attributes]){
      const n = a.name.toLowerCase(), v = a.value.replace(/[\s\u0000-\u001f]/g, '').toLowerCase();
      if (n.startsWith('on') || n === 'srcdoc' || n === 'target' || n === 'ping' || n === 'usemap' ||
          n === 'id' && a.value.startsWith('mdk_') || n === 'style' && /expression|url\(|@import/.test(v)) el.removeAttribute(a.name);
      else if (['href','src','xlink:href','action','formaction','data'].includes(n) && /^(javascript|vbscript):/.test(v)) el.removeAttribute(a.name);
    }
  });
  return [...doc.body.childNodes].map(n => document.importNode(n, true));
}

/* ---- mazmunni almaştirish ---- */
function setContent(html, name, fullPath, keepScroll){
  const y = keepScroll ? window.scrollY : 0;
  content.replaceChildren(...sanitize(html));
  $('#mdk_fname').innerHTML = '<bdi></bdi>';
  $('#mdk_fname bdi').textContent = fullPath; $('#mdk_fname').title = fullPath;
  content.querySelectorAll('table').forEach(t => {
    const w = document.createElement('div'); w.className = 'tw';
    t.parentNode.insertBefore(w, t); w.appendChild(t);
  });
  content.querySelectorAll('pre:not(.mermaid-src)').forEach(pre => {
    const b = document.createElement('button'); b.className = 'mdk-nusxa'; b.textContent = 'Nusxa'; b.type = 'button';
    b.onclick = async () => {
      try { await navigator.clipboard.writeText(pre.querySelector('code').innerText); b.textContent = 'Nusxalandi'; }
      catch(e){ b.textContent = 'Xato'; }
      setTimeout(() => b.textContent = 'Nusxa', 1400);
    };
    pre.appendChild(b);
  });
  content.querySelectorAll('input[type=checkbox]').forEach(c => c.disabled = true);
  buildToc();
  window.scrollTo({top: y, behavior: 'instant'});
  markActive();
  if ($('#mdk_find').classList.contains('on')) runFind(true);
  renderExtras().then(() => { window.scrollTo({top: y, behavior: 'instant'}); markActive(); if ($('#mdk_find').classList.contains('on')) runFind(true); });
}

/* ---- formulalar (KaTeX) va sxemalar (Mermaid): kutubxona faqat kerak bö'lganda yuklanadi ---- */
const loaded = {};
function loadLib(key){
  if (!loaded[key]) loaded[key] = pywebview.api.lib(key).then(src => src);
  return loaded[key];
}
let katexReady = null, mermaidReady = null;
function ensureKatex(){
  return katexReady || (katexReady = Promise.all([loadLib('katex-css'), loadLib('katex-js')]).then(([css, js]) => {
    const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    (0, eval)(js);
  }));
}
function ensureMermaid(){
  return mermaidReady || (mermaidReady = loadLib('mermaid').then(js => { (0, eval)(js); }));
}
function mermaidInit(){
  mermaid.initialize({startOnLoad:false, securityLevel:'strict', theme: theme === 'dark' ? 'dark' : 'default',
    fontFamily:'inherit', flowchart:{htmlLabels:false}});
}
let mermaidSeq = 0, renderGen = 0;
async function renderExtras(){
  const gen = ++renderGen;
  const maths = [...content.querySelectorAll('.math')];
  if (maths.length){
    try {
      await ensureKatex();
      if (gen !== renderGen) return;
      maths.forEach(el => {
        const tex = el.textContent, block = el.classList.contains('block');
        try { katex.render(tex, el, {displayMode: block, throwOnError: false, output: 'htmlAndMathml'}); }
        catch(e){ el.classList.add('merr'); }
      });
    } catch(e){ maths.forEach(el => el.classList.add('merr')); }
  }
  const pres = [...content.querySelectorAll('pre.mermaid-src')];
  if (pres.length){
    try { await ensureMermaid(); mermaidInit(); } catch(e){ return; }
    if (gen !== renderGen) return;
    for (const pre of pres){
      const src = pre.textContent;
      const box = document.createElement('div'); box.className = 'mdiagram'; box.dataset.src = src;
      pre.replaceWith(box);
      await drawDiagram(box);
    }
  }
}
async function drawDiagram(box){
  const src = box.dataset.src;
  try {
    const r = await mermaid.render('mmd' + (++mermaidSeq), src);
    box.innerHTML = r.svg;
    box.classList.remove('bad');
  } catch(e){
    document.querySelectorAll('[id^="dmmd"]').forEach(n => n.remove());
    box.classList.add('bad');
    box.innerHTML = '<div class="merr-t">Sxemada xato: ' + String((e && e.message) || e).split('\n')[0].replace(/[<&]/g, c => c === '<' ? '&lt;' : '&amp;') + '</div><pre></pre>';
    box.querySelector('pre').textContent = src;
  }
}
async function redrawDiagrams(){
  const boxes = [...content.querySelectorAll('.mdiagram')];
  if (!boxes.length || typeof mermaid === 'undefined') return;
  mermaidInit();
  for (const b of boxes) await drawDiagram(b);
}

/* ---- qidiruv (Ctrl+F) ---- */
const fq = $('#mdk_find-q'), fn = $('#mdk_find-n');
let hits = [], hitI = -1;
const hasHL = typeof CSS !== 'undefined' && CSS.highlights && typeof Highlight !== 'undefined';
function clearHL(){ if (hasHL){ CSS.highlights.delete('find-all'); CSS.highlights.delete('find-cur'); } }
function collectHits(q){
  hits = [];
  if (!q) return;
  const needle = q.toLocaleLowerCase();
  const w = document.createTreeWalker(content, NodeFilter.SHOW_TEXT, {
    acceptNode: n => n.parentElement && n.parentElement.closest('button.mdk-nusxa,script,style')
      ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  for (let n; (n = w.nextNode());){
    const t = n.nodeValue.toLocaleLowerCase();
    if (t.length !== n.nodeValue.length) continue;
    for (let i = t.indexOf(needle); i !== -1; i = t.indexOf(needle, i + needle.length)){
      const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + needle.length); hits.push(r);
    }
  }
}
function paintHL(go){
  fn.textContent = fq.value ? (hits.length ? (hitI + 1) + ' / ' + hits.length : 'Yöq') : '';
  if (!hasHL) return;
  clearHL();
  if (!hits.length) return;
  CSS.highlights.set('find-all', new Highlight(...hits));
  if (hitI >= 0){
    CSS.highlights.set('find-cur', new Highlight(hits[hitI]));
    if (go){
      const rc = hits[hitI].getBoundingClientRect();
      if (rc.top < 60 || rc.bottom > innerHeight - 20)
        window.scrollTo({top: window.scrollY + rc.top - innerHeight / 3, behavior: 'instant'});
    }
  }
}
function runFind(keepIdx){
  const q = fq.value;
  if (!hasHL){ fn.textContent = ''; return; }
  collectHits(q);
  hitI = hits.length ? (keepIdx && hitI >= 0 ? Math.min(hitI, hits.length - 1) : 0) : -1;
  paintHL(!keepIdx);
}
function stepFind(d){
  if (!hasHL){ if (fq.value) window.find(fq.value, false, d < 0, true); return; }
  if (!hits.length){ runFind(false); return; }
  hitI = (hitI + d + hits.length) % hits.length;
  paintHL(true);
}
function openFind(){
  $('#mdk_find').classList.add('on');
  const sel = String(getSelection()).trim();
  if (sel && sel.length < 100 && !sel.includes('\n')) fq.value = sel;
  fq.focus(); fq.select(); runFind(false);
}
function closeFind(){ $('#mdk_find').classList.remove('on'); clearHL(); hits = []; hitI = -1; }
fq.addEventListener('input', () => runFind(false));
fq.addEventListener('keydown', e => {
  if (e.key === 'Enter'){ e.preventDefault(); stepFind(e.shiftKey ? -1 : 1); }
  else if (e.key === 'Escape'){ e.preventDefault(); closeFind(); }
});
$('#mdk_find-next').onclick = () => stepFind(1);
$('#mdk_find-prev').onclick = () => stepFind(-1);
$('#mdk_find-x').onclick = closeFind;

/* ---- havolalar ---- */
function onLink(e){
  const a = e.target.closest('a'); if (!a) return;
  e.preventDefault();
  const href = a.getAttribute('href'); if (!href) return;
  if (href.startsWith('#')){
    const id = decodeURIComponent(href.slice(1));
    const el = document.getElementById(id) || content.querySelector('[name="' + CSS.escape(id) + '"]');
    if (el) el.scrollIntoView({block:'start'});
  } else if (/^(https?:|mailto:)/i.test(href)){
    pywebview.api.open_external(a.href);
  } else {
    pywebview.api.open_relative(href);
  }
}
document.addEventListener('click', onLink);
/* Örta tugma ham şu yöldan ötadi, aks holda WebView yangi oyna söraydi */
document.addEventListener('auxclick', e => { if (e.button === 1) onLink(e); });

/* ---- tugmalar va tezkor tugmalar ---- */
$('#mdk_b-open').onclick = () => pywebview.api.open_dialog();
$('#mdk_b-theme').onclick = toggleTheme;
$('#mdk_b-toc').onclick = toggleToc;
addEventListener('keydown', e => {
  if ((e.ctrlKey && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'f') || e.key === 'F3'){
    e.preventDefault();
    if ($('#mdk_find').classList.contains('on') && e.key === 'F3') stepFind(e.shiftKey ? -1 : 1); else openFind();
    return;
  }
  if (e.key === 'Escape' && $('#mdk_find').classList.contains('on')){ closeFind(); return; }
  if (!e.ctrlKey || e.altKey || e.shiftKey) return;
  const k = e.key.toLowerCase();
  if (k === 'o'){ e.preventDefault(); pywebview.api.open_dialog(); }
  else if (k === 'b'){ e.preventDefault(); toggleToc(); }
  else if (k === 'd'){ e.preventDefault(); toggleTheme(); }
});
addEventListener('dragenter', () => document.body.classList.add('drag'));
addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('drag'); });
addEventListener('drop', () => document.body.classList.remove('drag'));
</script>
</body></html>
"""


def _pygments_css() -> str:
    def defs(style: str, prefix: str) -> str:
        try:
            return HtmlFormatter(style=style).get_style_defs(prefix)
        except ClassNotFound:
            return HtmlFormatter(style="monokai").get_style_defs(prefix)

    light = defs("default", ".highlight")
    dark = defs("github-dark", '[data-theme=dark] .highlight')
    return light + "\n" + dark


def _page() -> str:
    settings = json.dumps(load_settings())[1:-1]
    return SHELL.replace("/*PYGMENTS*/", _pygments_css()).replace("/*SOZLAMA*/", settings)


# --------------------------------------------------------------------------- #
#  Oyna himoyasi: dastur sahifasidan boşqa heç narsa yuklanmaydi
# --------------------------------------------------------------------------- #

def _guard_navigation(renderer: str) -> bool:
    """pywebview Python köprigini oynaga yuklangan HAR QANDAY sahifaga beradi. Şuning uçun oyna
    faqat bir marta, dasturning öz HTML'i bilan yuklanadi, keyingi har qanday ötiş bekor qilinadi."""
    if renderer != "edgechromium":  # eski Internet Explorer dvigatelida himoya işlamaydi
        import ornatish

        ornatish.xabar("Dastur uçun Microsoft Edge WebView2 kerak: uni Microsoft saytidan örnating.", tur=0x10)
        return False

    try:  # pywebview bu yerdagi xatoni yutib yuboradi: himoya qöyilmasa, oyna oçilmasin
        from webview.platforms.edgechromium import EdgeChrome
    except Exception:  # noqa: BLE001
        return False

    def on_navigation_start(self, _sender, args) -> None:
        first = not getattr(self, "mdk_loaded", False)
        self.mdk_loaded = True
        if not (first and str(args.Uri).startswith(("data:text/html", "about:blank"))):
            args.Cancel = True

    def on_new_window_request(self, _sender, args) -> None:
        args.set_Handled(True)  # taşqi havolalar faqat Api.open_external orqali oçiladi

    EdgeChrome.on_navigation_start = on_navigation_start
    EdgeChrome.on_new_window_request = on_new_window_request
    return True


def make_window(viewer: Viewer, **kwargs) -> webview.Window:
    webview.settings["ALLOW_FILE_URLS"] = False
    window = webview.create_window(APP_NAME, html=_page(), js_api=Api(viewer), **kwargs)
    window.events.initialized += _guard_navigation
    viewer.window = window
    return window


# --------------------------------------------------------------------------- #
#  Boşlaş
# --------------------------------------------------------------------------- #

def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] in ("--install", "--uninstall"):
        import ornatish

        jim = "--quiet" in sys.argv
        if sys.argv[1] == "--install":
            ornatish.ornat()
            if not jim:
                ornatish.xabar(ornatish.OXIRGI_XABAR)
        else:
            ornatish.olib_tashla()
            if not jim:
                ornatish.xabar("MD Körgiç olib tashlandi.")
        return
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if arg is None and getattr(sys, "frozen", False):
        import ornatish

        ornatish.taklif()
    viewer = Viewer()
    window = make_window(
        viewer,
        width=1100,
        height=820,
        min_size=(520, 380),
        text_select=True,
    )

    def on_ready() -> None:
        window.events.loaded.wait(15)
        try:  # fayl taşlaşni qö'llab-quvvatlaş
            from webview.dom import DOMEventHandler

            def on_drop(e) -> None:
                files = (e.get("dataTransfer") or {}).get("files") or []
                if files:
                    full = files[0].get("pywebviewFullPath")
                    if full:
                        viewer.open(Path(full))

            doc = window.dom.document
            doc.events.dragover += DOMEventHandler(lambda e: None, True, True)
            doc.events.drop += DOMEventHandler(on_drop, True, True)
        except Exception as exc:  # noqa: BLE001
            print("Drag&drop yöq:", exc, file=sys.stderr)
        if arg is not None and arg.is_file():
            viewer.open(arg)
        threading.Thread(target=viewer.watch, daemon=True).start()

    STORAGE.mkdir(parents=True, exist_ok=True)
    webview.start(on_ready, private_mode=False, storage_path=str(STORAGE))


if __name__ == "__main__":
    main()
