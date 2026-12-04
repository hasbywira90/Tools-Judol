"""Screenshot bukti dari jendela Microsoft Edge SUNGGUHAN (bukan headless), jadi bar URL asli ikut terekam.

- Profil Edge sementara & terpisah: browser/akun pribadi tidak tersentuh, dihapus setelah selesai.
- DNS profil itu memakai DoH (Cloudflare) supaya tidak kena halaman blokir DNS ISP.
- Seluruh layar ditangkap apa adanya (jam taskbar ikut kalau taskbar tidak auto-hide). Gambar TIDAK diedit;
  URL & waktu pengambilan disimpan sebagai metadata PNG dan dicatat untuk keterangan di dossier.
- Jangan sentuh mouse/keyboard selama pengambilan (beberapa detik per halaman).

Uji cepat: python -I 3_SCRIPT/h303/layar.py https://example.com out.png
"""
import sys, time, json, shutil, tempfile, subprocess, ctypes
from ctypes import wintypes
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import EDGE, now, iso, sha256

user32 = ctypes.windll.user32 if sys.platform == "win32" else None

def taskbar_autohide():
    """True kalau taskbar Windows disetel auto-hide (jam tidak akan terlihat di screenshot)."""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StuckRects3")
        v, _ = winreg.QueryValueEx(k, "Settings")
        return bool(v[8] & 1)
    except Exception:
        return None

def _siapkan_profil(d):
    (d / "Default").mkdir(parents=True, exist_ok=True)
    (d / "Local State").write_text(json.dumps({
        "dns_over_https": {"mode": "secure", "templates": "https://cloudflare-dns.com/dns-query"},
        "browser": {"enabled_labs_experiments": []}}), encoding="utf-8")
    (d / "Default" / "Preferences").write_text(json.dumps({
        "translate": {"enabled": False}, "translate_blocked_languages": ["id", "en", "ru", "zh", "ja", "ko", "th", "vi"],
        "browser": {"has_seen_welcome_page": True, "show_home_button": False},
        "credentials_enable_service": False, "profile": {"password_manager_enabled": False},
        "edge": {"perf_center": {"efficiency_mode": {"enabled": False}}}}), encoding="utf-8")

def _jendela_pid(pid):
    found = []
    if not user32: return found
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            found.append(hwnd)
        return True
    user32.EnumWindows(cb, 0)
    return found

def _judul(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    b = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, b, n + 1)
    return b.value

def _ke_depan(hwnd):
    user32.ShowWindow(hwnd, 3)                       # SW_MAXIMIZE
    user32.keybd_event(0x87, 0, 0, 0)                # tekan F24 (diabaikan browser): izinkan SetForegroundWindow
    user32.keybd_event(0x87, 0, 2, 0)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.8)
    return user32.GetForegroundWindow() == hwnd

def ambil_layar(url, out_png, tunggu=10):
    """Buka url di Edge, tangkap layar penuh. -> dict info (file, sha256, waktu, url, peringatan)."""
    from PIL import ImageGrab, PngImagePlugin
    if not EDGE: raise RuntimeError("Microsoft Edge tidak ditemukan")
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try: user32.SetProcessDPIAware()
        except Exception: pass
    prof = Path(tempfile.mkdtemp(prefix="edge_bukti_"))
    _siapkan_profil(prof)
    peringatan = []
    p = subprocess.Popen([EDGE, f"--user-data-dir={prof}", "--no-first-run", "--no-default-browser-check",
                          "--disable-sync", "--disable-features=Translate,msEdgeTranslate,msUndersideButton,EdgeCollections",
                          "--disable-translate", "--start-maximized", "--new-window", url])
    try:
        time.sleep(tunggu)
        wins = _jendela_pid(p.pid)
        if wins:
            if not _ke_depan(wins[0]):
                peringatan.append("jendela Edge mungkin tidak di depan saat diambil; periksa gambarnya")
        else:
            peringatan.append("jendela Edge tidak ditemukan berdasarkan PID; periksa gambarnya")
        time.sleep(1.0)
        waktu = now()
        judul = _judul(wins[0]) if wins else ""
        img = ImageGrab.grab(all_screens=False)
        meta = PngImagePlugin.PngInfo()
        meta.add_text("Source-URL", url)
        meta.add_text("Capture-Time", iso(waktu))
        meta.add_text("Window-Title", judul)
        meta.add_text("Note", "Tangkapan layar penuh jendela Microsoft Edge, tidak diedit.")
        img.save(out_png, pnginfo=meta, optimize=True)
    finally:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        time.sleep(1.5)
        shutil.rmtree(prof, ignore_errors=True)
    if taskbar_autohide():
        peringatan.append("taskbar auto-hide aktif: jam sistem tidak terlihat (waktu tetap dicatat di metadata/keterangan)")
    return {"file": out_png.name, "url": url, "waktu": iso(waktu), "sha256": sha256(out_png.read_bytes()),
            "ukuran": list(img.size), "judul_jendela": judul, "sumber": "otomatis (Edge, layar penuh)",
            "peringatan": peringatan}

if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    print(json.dumps(ambil_layar(sys.argv[1], sys.argv[2], tunggu=int(sys.argv[3]) if len(sys.argv) > 3 else 10),
                     ensure_ascii=False, indent=2))
