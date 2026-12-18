"""MD Körgiçni kompyuterga örnatiş va olib tashlaş (administratorsiz).

Faqat joriy foydalanuvçi uçun (HKCU) yoziladi, boşqa dasturlarga tegmaydi:
  * dastur %LOCALAPPDATA%\\Programs\\MdKorgich ichiga nusxalanadi;
  * .md va .markdown fayl ustida sichqonçaning öng tugmasida
    «MD Körgiçda oçiş» bandi paydo böladi;
  * «Birga oçiş» ro'yxatida dastur körinadi;
  * Başlat menyusida yorliq, «Ilovalar va imkoniyatlar»da olib tashlaş yozuvi.
Standart dastur etib belgilaşni Windows özi faqat foydalanuvçining özi qilişiga ruxsat beradi.
"""
from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import winreg
from pathlib import Path

NOM = "MD Körgiç"
EXE = "MdKorgich.exe"
VERSIYA = "0.2"
KENGAYTMALAR = (".md", ".markdown")
BAND = "MD Körgiçda oçiş"

PAPKA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs" / "MdKorgich"
YORLIQ = (
    Path(os.environ.get("APPDATA", str(Path.home())))
    / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{NOM}.lnk"
)
OLIB_TASHLASH = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\MdKorgich"
ILOVA = r"Software\Classes\Applications\MdKorgich.exe"
SOZLAMA = r"Software\MdKorgich"


def xabar(matn: str, sarlavha: str = NOM, tur: int = 0x40) -> int:
    """Oyna: 0x40 — ma'lumot, 0x24 — Ha/Yöq savoli. Natija: 6 = Ha."""
    return ctypes.windll.user32.MessageBoxW(0, matn, sarlavha, tur)


def _qiymat(kalit: str, nom: str | None, qiymat: str, tur: int = winreg.REG_SZ) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, kalit, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, nom, 0, tur, qiymat)


def _ochir(kalit: str) -> None:
    """Kalitni ichidagilari bilan öçiradi (yöq bölsa, jim)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, kalit, 0, winreg.KEY_ALL_ACCESS) as k:
            while True:
                try:
                    ichki = winreg.EnumKey(k, 0)
                except OSError:
                    break
                _ochir(kalit + "\\" + ichki)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, kalit)
    except FileNotFoundError:
        pass


def ornatilgan() -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, OLIB_TASHLASH))
        return True
    except FileNotFoundError:
        return False


def _yangilash() -> None:
    # Explorer menyularni yangilasin (SHCNE_ASSOCCHANGED)
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


def _yorliq_qur(maqsad: Path) -> None:
    YORLIQ.parent.mkdir(parents=True, exist_ok=True)
    skript = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:MD_YORLIQ);"
        "$s.TargetPath=$env:MD_MAQSAD;$s.WorkingDirectory=$env:MD_PAPKA;"
        "$s.IconLocation=$env:MD_MAQSAD;$s.Save()"
    )
    vaqtincha = YORLIQ.with_name("MdKorgich.lnk")  # ö, ç, ş harfli nomni COM buzadi: keyin qayta nomlanadi
    muhit = dict(os.environ, MD_YORLIQ=str(vaqtincha), MD_MAQSAD=str(maqsad), MD_PAPKA=str(maqsad.parent))
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", skript],
        check=True, capture_output=True, creationflags=0x08000000, env=muhit,
    )
    os.replace(vaqtincha, YORLIQ)


def ornat() -> None:
    manba = Path(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]).resolve()
    maqsad = PAPKA / EXE
    PAPKA.mkdir(parents=True, exist_ok=True)
    if manba != maqsad.resolve():
        shutil.copy2(manba, maqsad)
    buyruq = f'"{maqsad}" "%1"'

    for kengaytma in KENGAYTMALAR:
        asos = rf"Software\Classes\SystemFileAssociations\{kengaytma}\shell\MdKorgich"
        _qiymat(asos, None, BAND)
        _qiymat(asos, "Icon", f'"{maqsad}",0')
        _qiymat(asos + r"\command", None, buyruq)

    _qiymat(ILOVA, "FriendlyAppName", NOM)
    _qiymat(ILOVA + r"\shell\open", None, BAND)
    _qiymat(ILOVA + r"\shell\open\command", None, buyruq)
    for kengaytma in KENGAYTMALAR:
        _qiymat(ILOVA + r"\SupportedTypes", kengaytma, "")

    _qiymat(OLIB_TASHLASH, "DisplayName", NOM)
    _qiymat(OLIB_TASHLASH, "DisplayVersion", VERSIYA)
    _qiymat(OLIB_TASHLASH, "Publisher", "Asqotar")
    _qiymat(OLIB_TASHLASH, "DisplayIcon", str(maqsad))
    _qiymat(OLIB_TASHLASH, "InstallLocation", str(PAPKA))
    _qiymat(OLIB_TASHLASH, "UninstallString", f'"{maqsad}" --uninstall')
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, OLIB_TASHLASH, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)

    _yorliq_qur(maqsad)
    _qiymat(SOZLAMA, "Soraldi", "1")
    _yangilash()


def olib_tashla() -> None:
    for kengaytma in KENGAYTMALAR:
        _ochir(rf"Software\Classes\SystemFileAssociations\{kengaytma}\shell\MdKorgich")
    _ochir(ILOVA)
    _ochir(OLIB_TASHLASH)
    try:
        YORLIQ.unlink()
    except FileNotFoundError:
        pass
    _yangilash()
    # Ishlab turgan fayl özini öçira olmaydi: dastur çiqqaç, papka öçiriladi
    if PAPKA.exists():
        # Satr bir butun beriladi: ro'yxat berilsa, tirnoqlar buzilib, cmd papkani öçirmaydi
        subprocess.Popen(
            f'cmd /c ping -n 4 127.0.0.1 >nul & rmdir /s /q "{PAPKA}"',
            creationflags=0x08000000, close_fds=True, cwd=str(PAPKA.parent),
        )


def birinchi_savol() -> None:
    """Örnatilmagan va savol berilmagan bölsa, bir marta so'raydi."""
    if ornatilgan():
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SOZLAMA) as k:
            winreg.QueryValueEx(k, "Soraldi")
            return
    except FileNotFoundError:
        pass
    _qiymat(SOZLAMA, "Soraldi", "1")
    javob = xabar(
        "Dastur kompyuterga örnatilsinmi?\n\n"
        "Örnatilsa, .md fayl ustida sichqonçaning öng tugmasini bosib "
        f"«{BAND}»ni tanlaş mumkin böladi, Başlat menyusiga yorliq qöşiladi. "
        "Administrator huquqi kerak emas.\n\n"
        "Bu savol faqat bir marta so'raladi. «Yöq» desangiz, dastur oddiy işlayveradi.",
        NOM, 0x24,
    )
    if javob == 6:
        ornat()
        xabar(f"Örnatildi. Endi .md fayl ustida sichqonçaning öng tugmasini bosib «{BAND}»ni tanlang.")
