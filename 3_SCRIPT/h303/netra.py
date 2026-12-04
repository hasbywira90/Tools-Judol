"""Klien AI Netra (DeepSeek Uncensored) - WAJIB dipakai (handbook 4.2, deck TM).

- Endpoint OpenAI-compatible: https://api.netra.sh/v1, model deepseek/deepseek-v4.1-flash:uncensored
- API key dari environment NETRA_API_KEY (JANGAN ditulis ke file/repo; membagikan key ke luar tim = [DQ]).
    PowerShell:  $env:NETRA_API_KEY="isi-key"
- Batas 30 RPM per key (dijaga lintas proses lewat 6_SUBMISSION/_netra_rpm.json). 429 -> tunggu & ulangi.
- Setiap panggilan dicatat ke 6_SUBMISSION/_log_ai.jsonl (jejak pemakaian untuk ai_used & bagian Metode).
- AI HANYA alat bantu: klasifikasi, ekstraksi, ringkasan, penamaan klaster. AI TIDAK menentukan klaim/skor
  (handbook 4.3 #2). Hasil ekstraksi dicek ulang terhadap teks mentah; yang tidak ada di sumber dibuang.

Cek key:  python -I 3_SCRIPT/h303/netra.py --tes
"""
import sys, os, re, json, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
sys.path.insert(0, str(Path(__file__).parent))
from common import SUB, NETRA_BASE, NETRA_MODEL, iso, now, utf8_console

LOG = SUB / "_log_ai.jsonl"
RPM_FILE = SUB / "_netra_rpm.json"
RPM = 28  # sedikit di bawah 30 supaya aman

def ada_key():
    return bool(os.environ.get("NETRA_API_KEY", "").strip())

def _tunggu_slot():
    SUB.mkdir(parents=True, exist_ok=True)
    while True:
        t = time.time()
        try: hist = [x for x in json.loads(RPM_FILE.read_text()) if t - x < 60]
        except Exception: hist = []
        if len(hist) < RPM:
            hist.append(t)
            tmp = RPM_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(hist))
            os.replace(tmp, RPM_FILE)
            return
        time.sleep(max(0.5, 60 - (t - min(hist)) + 0.2))

def _log(rec):
    SUB.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

def tanya(tugas, seed, system, user, max_tokens=900, temperature=0.1):
    """-> teks jawaban atau None. Selalu dicatat ke log (termasuk gagal)."""
    key = os.environ.get("NETRA_API_KEY", "").strip()
    if not key:
        return None
    body = json.dumps({"model": NETRA_MODEL, "temperature": temperature, "max_tokens": max_tokens,
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
    t0, err, out, usage = time.time(), "", None, {}
    for coba in range(5):
        _tunggu_slot()
        try:
            r = urlopen(Request(NETRA_BASE + "/chat/completions", data=body, method="POST",
                                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}),
                        timeout=120)
            j = json.loads(r.read().decode())
            out = j["choices"][0]["message"]["content"] or ""
            usage = j.get("usage", {})
            err = ""
            break
        except HTTPError as e:
            err = f"HTTP {e.code}"
            if e.code == 429 or e.code >= 500:
                time.sleep(5 * (2 ** coba)); continue
            try: err += " " + e.read().decode()[:200]
            except Exception: pass
            break
        except Exception as e:
            err = f"{type(e).__name__}: {e}"[:200]
            time.sleep(3)
    _log({"waktu": iso(now()), "seed": seed, "tugas": tugas, "model": NETRA_MODEL, "ok": out is not None,
          "error": err, "detik": round(time.time() - t0, 1), "prompt_tokens": usage.get("prompt_tokens"),
          "completion_tokens": usage.get("completion_tokens"), "jawaban": (out or "")[:1500]})
    return out

def _json(teks):
    if not teks: return None
    m = re.search(r"\{.*\}|\[.*\]", teks, re.S)
    if not m: return None
    try: return json.loads(m.group(0))
    except Exception: return None

SYS = ("Kamu analis OSINT untuk lomba pelaporan situs judi daring di Indonesia. Jawab HANYA berdasarkan teks yang "
       "diberikan. Jangan mengarang nomor, nama, atau fakta yang tidak ada di teks. Jawab dalam JSON valid tanpa penjelasan lain.")

def klasifikasi(seed, judul, teks):
    """Saran kategori. Keputusan akhir tetap aturan tools + tim."""
    u = (f"Domain: {seed}\nJudul: {judul}\nTeks halaman (potongan):\n{teks[:6000]}\n\n"
         'Tentukan kategori: "judol" (judi daring: slot, togel, kasino, taruhan), "penipuan", "ilegal_lain", atau '
         '"tidak_yakin" (mis. portal berita/artikel yang hanya menyebut judi). Format: {"kategori": "...", '
         '"alasan": "1-2 kalimat", "elemen": ["kutipan pendek persis dari teks", ...]}')
    return _json(tanya("klasifikasi_kategori", seed, SYS, u, 600))

def ekstrak_pembayaran(seed, teks):
    """Saran instrumen pembayaran yang TERTULIS di teks. Nomor yang tidak ada di teks dibuang."""
    u = (f"Teks halaman {seed}:\n{teks[:8000]}\n\nDaftar instrumen pembayaran yang TERTULIS (bank, e-wallet, QRIS, "
         'pulsa, virtual account, minimal deposit/WD, jam). Format: {"instrumen": [{"metode": "Bank|E-wallet|QRIS|VA|Pulsa", '
         '"penyedia": "...", "nomor": "persis dari teks atau kosong", "atas_nama": "persis dari teks atau kosong"}], '
         '"minimal_deposit": "...", "minimal_wd": "...", "jam": "..."}')
    j = _json(tanya("ekstraksi_pembayaran", seed, SYS, u, 900)) or {}
    bersih = []
    flat = re.sub(r"\s+", " ", teks)
    for it in j.get("instrumen", []) if isinstance(j, dict) else []:
        if not isinstance(it, dict): continue
        nomor = str(it.get("nomor") or "").strip()
        if nomor and re.sub(r"\D", "", nomor) not in re.sub(r"\D", "", flat):
            it["nomor"], it["catatan_cek"] = "", "nomor dari AI tidak ditemukan di teks, dibuang"
        nama = str(it.get("atas_nama") or "").strip()
        if nama and nama.lower() not in flat.lower():
            it["atas_nama"] = ""
        if str(it.get("penyedia") or "").strip().lower() not in flat.lower():
            continue
        bersih.append(it)
    if isinstance(j, dict): j["instrumen"] = bersih
    return j

def ringkasan(seed, fakta):
    u = ("Tulis ringkasan dossier 3-5 kalimat bahasa Indonesia baku, netral, HANYA dari fakta JSON berikut. "
         "Jangan menambah fakta. Jangan menyebut skor/poin. Format: {\"ringkasan\": \"...\"}\n"
         + json.dumps(fakta, ensure_ascii=False)[:6000])
    j = _json(tanya("ringkasan_dossier", seed, SYS, u, 700, 0.3))
    return (j or {}).get("ringkasan") if isinstance(j, dict) else None

def nama_klaster(seed, domains, judul):
    u = (f"Domain klaster: {', '.join(domains[:30])}\nJudul halaman: {' | '.join(judul[:10])}\n"
         'Beri nama pendek klaster operator (merek utama), format: {"nama": "..."}')
    j = _json(tanya("penamaan_klaster", seed, SYS, u, 100))
    return (j or {}).get("nama") if isinstance(j, dict) else None

def jejak(seed):
    """Ringkasan pemakaian AI untuk satu seed dari log -> {tugas: jumlah_ok}."""
    out = {}
    if not LOG.exists(): return out
    for line in LOG.read_text(encoding="utf-8").splitlines():
        try: r = json.loads(line)
        except Exception: continue
        if r.get("seed") == seed and r.get("ok"):
            out[r["tugas"]] = out.get(r["tugas"], 0) + 1
    return out

if __name__ == "__main__":
    utf8_console()
    if "--tes" in sys.argv:
        if not ada_key(): sys.exit("NETRA_API_KEY belum diset. PowerShell: $env:NETRA_API_KEY=\"isi-key\"")
        print(tanya("tes_koneksi", "_tes", "Jawab singkat.", "Balas dengan kata: siap", 10) or "GAGAL, lihat _log_ai.jsonl")
    else:
        print(__doc__)
