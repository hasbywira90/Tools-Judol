"""Validasi submission sebelum dikirim: checklist Lampiran C + simulasi protokol verifikasi panitia (handbook 6.3).

Usage: python -I 3_SCRIPT/h303/validasi.py <seed> [--offline] [--waktu-submit 2026-12-06T10:00:00+07:00]

FAIL = jangan submit dulu. WARN = periksa manual. Hasil juga ditulis ke 6_SUBMISSION/<seed>/validasi.txt.
"""
import sys, re, json, argparse, datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import (ITEMS, DILARANG_DECK, KATEGORI, CAP_KLASTER, MAX_PDF, NETRA_MODEL, SUB, now, iso, parse_iso,
                    normalisasi_seed, valid_seed, domain_terdaftar, baca_json, folder_seed, utf8_console, pakai_doh,
                    ambil, hidup)
from dossier import MARK

# NIK: provinsi(2) kab/kota(2) kecamatan(2) tgl lahir(2, +40 perempuan) bulan(2) tahun(2) urut(4) = 16 digit
NIK = re.compile(r"(?<!\d)(?:1[1-9]|21|3[1-6]|5[1-3]|6[1-5]|7[1-6]|8[1-2]|9[1-6])\d{4}[0-7]\d(?:0[1-9]|1[0-2])\d{2}\d{4}(?!\d)")
HP = re.compile(r"(?<![\d])(?:\+62|62|0)\s?8\d{1,3}[\s.-]?\d{3,4}[\s.-]?\d{3,5}(?!\d)")
KREDENSIAL = [(re.compile(p, re.I), n) for p, n in [
    (r"\b(?:pass(?:word)?|pwd|passwd)\s*[:=]\s*\S{4,}", "password"), (r"\b(?:api[_-]?key|secret|token)\s*[:=]\s*[\w-]{12,}", "API key/secret"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"), (r"\bAKIA[0-9A-Z]{16}\b", "AWS access key"),
    (r"\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}", "JWT"), (r"\bDB_PASSWORD\b", "DB_PASSWORD"), (r"\bsk-[A-Za-z0-9]{20,}", "secret key")]]

class Hasil:
    def __init__(self): self.rows = []
    def add(self, lvl, cek, pesan=""): self.rows.append((lvl, cek, pesan))
    def ok(self, c, p=""): self.add("PASS", c, p)
    def warn(self, c, p): self.add("WARN", c, p)
    def fail(self, c, p): self.add("FAIL", c, p)
    @property
    def gagal(self): return any(r[0] == "FAIL" for r in self.rows)

def kompak(s):
    return re.sub(r"\s+", "", s or "")

def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("seed")
    ap.add_argument("--offline", action="store_true", help="lewati cek situs masih aktif")
    ap.add_argument("--waktu-submit", help="ISO 8601; default sekarang")
    a = ap.parse_args()
    seed = normalisasi_seed(a.seed)
    d = folder_seed(seed)
    H = Hasil()
    t_submit = parse_iso(a.waktu_submit) if a.waktu_submit else now()

    c = None
    try:
        c = json.loads((d / "claims.json").read_text(encoding="utf-8"))
        H.ok("claims.json bisa dibaca")
    except Exception as e:
        H.fail("claims.json", f"tidak ada / bukan JSON valid: {e}")
    b = baca_json(d / "bukti.json", {}) or {}
    m = baca_json(d / "manual.json", {}) or {}
    tim = baca_json(SUB / "tim.json", {}) or {}
    pages = []
    pdf = d / "dossier.pdf"
    if pdf.exists():
        from pypdf import PdfReader
        pages = [(p.extract_text() or "") for p in PdfReader(str(pdf)).pages]
    if c is None or not pages:
        if not pages: H.fail("dossier.pdf", "tidak ada / tidak bisa dibaca")
        return selesai(H, d)
    semua = "\n".join(pages)

    # ---- field wajib & format (handbook 5.1)
    for f in ("team", "seed_domain", "category_claim", "found_at", "claims", "contact", "ai_used"):
        if f not in c or c[f] in ("", None, []): H.fail(f"field {f}", "kosong / tidak ada")
    sd = c.get("seed_domain", "")
    if sd == normalisasi_seed(sd) and valid_seed(sd) and ":" not in sd and "/" not in sd:
        H.ok("seed_domain ternormalisasi (huruf kecil, tanpa www/path/port)", sd)
    else:
        H.fail("seed_domain", f"{sd!r} belum ternormalisasi -> {normalisasi_seed(sd)!r}")
    if sd != seed: H.fail("seed_domain", f"berbeda dengan folder ({seed})")
    if c.get("category_claim") in KATEGORI:
        (H.warn if c["category_claim"] == "tidak_yakin" else H.ok)("category_claim", c["category_claim"] + (
            " - sertakan alasan keraguan di ringkasan (FAQ 13.11)" if c["category_claim"] == "tidak_yakin" else ""))
    else:
        H.fail("category_claim", f"{c.get('category_claim')!r} bukan salah satu {KATEGORI}")
    try:
        fa = parse_iso(c["found_at"])
        selisih = (t_submit - fa).total_seconds() / 3600
        if fa > t_submit + datetime.timedelta(minutes=5): H.fail("found_at", "di masa depan")
        elif selisih > 24: H.fail("found_at", f"{selisih:.1f} jam sebelum submit (maks 24 jam). Jalankan ulang bukti.py")
        elif selisih > 20: H.warn("found_at", f"{selisih:.1f} jam sebelum submit, mendekati batas 24 jam")
        else: H.ok("found_at dalam 24 jam terakhir", f"{c['found_at']} ({selisih:.1f} jam)")
    except Exception as e:
        H.fail("found_at", f"bukan ISO 8601 ber-zona waktu: {e}")
    if tim.get("team") and c.get("team") != tim["team"]: H.warn("team", "berbeda dengan tim.json")
    if c.get("contact") and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", c["contact"]): H.fail("contact", "bukan email")

    # ---- klaim (Lampiran A, aturan 6.1)
    cl = c.get("claims", [])
    codes = [x.get("item_code") for x in cl]
    for x in cl:
        k, pg = x.get("item_code"), x.get("evidence_page")
        if k not in ITEMS: H.fail(f"klaim {k}", "item_code tidak dikenal (tidak dinilai)"); continue
        if k in DILARANG_DECK: H.fail(f"klaim {k}", "DEEP_* bertentangan dengan deck TM (pasif, jangan sentuh sistem)")
        if not isinstance(pg, int) or not 1 <= pg <= len(pages):
            H.fail(f"klaim {k}", f"evidence_page {pg!r} di luar 1..{len(pages)}"); continue
        flat = " ".join(pages[pg - 1].split())
        j = flat.find(MARK)
        if j >= 0 and re.search(rf"\b{k}\b", flat[j:j + 400]):
            H.ok(f"klaim {k} -> hal. {pg} memuat buktinya")
        else:
            H.fail(f"klaim {k}", f"halaman {pg} tidak memuat penanda bukti untuk {k}")
        if k.startswith("ACT_"):
            ref = x.get("ref_id", "")
            if not ref: H.fail(f"klaim {k}", "ACT_* wajib ref_id (nomor tiket/aduan asli)")
            elif ref not in semua: H.fail(f"klaim {k}", f"ref_id {ref} tidak tertulis persis di PDF")
    if len(codes) != len(set(codes)): H.fail("klaim", "ada item_code ganda")
    poin = {k: ITEMS[k][0] for k in codes if k in ITEMS}
    if any(p == 5 for p in poin.values()) and not any(1 <= p <= 4 for p in poin.values()):
        H.fail("aturan poin 5", "poin 5 hanya sah bila ada item poin 1-4 yang valid")
    if any(ITEMS[k][1] == "JURI" for k in poin) and not any(ITEMS[k][1] == "AUTO" for k in poin):
        H.fail("aturan JURI", "item JURI tidak dinilai tanpa item AUTO yang valid")
    act = [k for k in poin if k.startswith("ACT_")]
    if len(act) > 1: H.warn("milestone ACT_*", f"{act}: hanya yang tertinggi dihitung")
    tot = sum(poin.values())
    if tot > CAP_KLASTER: H.warn("cap klaster", f"total klaim {tot} > {CAP_KLASTER}; kelebihan tidak dihitung tapi tetap diverifikasi")
    else: H.ok("total klaim", f"{tot} poin (cap {CAP_KLASTER})")

    # ---- klaster
    reg_seed = domain_terdaftar(seed)
    cc = c.get("cluster_claim", [])
    regs = [domain_terdaftar(x) for x in cc]
    bad = [x for x in cc if x != normalisasi_seed(x) or not valid_seed(x)]
    if bad: H.fail("cluster_claim", f"domain belum ternormalisasi: {bad}")
    if reg_seed in regs: H.fail("cluster_claim", "memuat subdomain dari seed sendiri (farming, 9.2 #12)")
    if len(regs) != len(set(regs)): H.fail("cluster_claim", "ada domain terdaftar (eTLD+1) ganda")
    if any(k.startswith("KLASTER_") for k in codes):
        ang = {x["domain"]: x for x in b.get("mirror", []) if x.get("anggota")}
        lemah = [x for x in cc if x in ang and not (set(ang[x]["kelas"]) & {"deklarasi", "favicon", "pelacak", "sertifikat"})]
        if lemah: H.fail("independensi sinyal", f"anggota hanya bersinyal lemah: {lemah}")
        else: H.ok("klaster >=2 kelas sinyal per anggota, minimal satu kuat", f"{len(cc) + 1} domain")
        if "KLASTER_3" in codes and len(cc) + 1 < 3: H.fail("KLASTER_3", "kurang dari 3 domain")
        if "KLASTER_10" in codes and len(cc) + 1 < 10: H.fail("KLASTER_10", "kurang dari 10 domain")

    # ---- AI wajib (4.2) - deck: tanpa jejak = diskualifikasi
    import netra
    jejak = netra.jejak(seed)
    if not any(NETRA_MODEL in s for s in c.get("ai_used", [])): H.fail("ai_used", f"harus menyebut {NETRA_MODEL}")
    if not jejak: H.fail("jejak AI", "tidak ada panggilan Netra yang berhasil untuk seed ini di _log_ai.jsonl")
    else: H.ok("jejak AI Netra", ", ".join(f"{k}x{v}" for k, v in sorted(jejak.items())))
    if "Pemakaian AI" not in semua: H.fail("bagian Metode/AI", "dossier tidak memuat ringkasan pemakaian AI")
    ai_lain = [s for s in c.get("ai_used", []) if NETRA_MODEL not in s]
    if ai_lain: H.warn("ai_used", f"menyebut model lain {ai_lain}; deck TM: model di luar Netra berisiko diskualifikasi")

    # ---- PDF (5.2)
    sz = pdf.stat().st_size
    (H.ok if sz <= MAX_PDF else H.fail)("ukuran PDF", f"{sz / 1e6:.2f} MB (maks 25 MB)")
    kosong = [i + 1 for i, t in enumerate(pages) if len(t.strip()) < 30]
    (H.fail if kosong else H.ok)("text layer di setiap halaman", f"halaman tanpa teks: {kosong}" if kosong else f"{len(pages)} halaman")
    blok = kompak((d / "claims.json").read_text(encoding="utf-8"))
    (H.ok if blok in kompak("".join(pages[1:4])) else H.fail)("blok claims.json di dossier identik dengan file",
                                                              "" if blok in kompak("".join(pages[1:4])) else "berbeda: jalankan ulang dossier.py")

    # ---- uji kutipan (6.3 #3): kutipan harus ada di respons mentah
    raw = (d / "raw" / "home.html")
    if raw.exists():
        rt = raw.read_bytes().decode("utf-8", "replace")
        miss = [x["raw"] for v in b.get("elemen", {}).values() for x in v if x["raw"] not in rt]
        (H.fail if miss else H.ok)("kutipan ada di respons mentah", f"tidak ditemukan: {miss[:3]}" if miss else f"{raw.name}")
    else:
        H.warn("respons mentah", "raw/home.html tidak ada")

    # ---- screenshot (8 #1, 9.1 #3)
    reg = baca_json(SUB / "_hash_layar.json", {}) or {}
    for s in b.get("layar", []):
        f = d / "ss" / s["file"]
        if not f.exists(): H.fail(f"screenshot {s['file']}", "file hilang")
        elif reg.get(s["sha256"], seed) != seed: H.fail(f"screenshot {s['file']}", f"identik dengan milik seed {reg[s['sha256']]}")
        for w in s.get("peringatan", []):
            H.warn(f"screenshot {s['file']}", w)
    if not b.get("layar") and not (m.get("layar_manual") or {}).get("home"):
        H.warn("screenshot", "tidak ada screenshot halaman utama")

    # ---- data sensitif (9.2 #11, Lampiran C)
    nik = sorted(set(NIK.findall(semua)))
    (H.fail if nik else H.ok)("tanpa NIK", f"pola NIK: {nik[:3]}" if nik else "")
    hp = sorted(set(HP.findall(semua)))
    if hp: H.warn("nomor HP", f"{hp[:5]} - pastikan hanya nomor akun deposit e-wallet yang dipublikasikan situs, bukan nomor pribadi")
    else: H.ok("tanpa nomor HP")
    kred = [n for rx, n in KREDENSIAL if rx.search(semua)]
    (H.fail if kred else H.ok)("tanpa kredensial mentah", ", ".join(kred))

    # ---- tindakan & waktu (7.1 #5 konsistensi waktu)
    for t in [t for t in m.get("tindakan", []) if isinstance(t, dict) and not t.get("_contoh") and t.get("waktu")]:
        try:
            tw = parse_iso(t["waktu"])
            if tw > t_submit: H.fail(f"tiket {t.get('ref_id')}", "waktu tiket setelah waktu submit")
        except Exception:
            H.fail(f"tiket {t.get('ref_id')}", "waktu bukan ISO 8601 ber-zona waktu")
        if t.get("screenshot") and not ((d / t["screenshot"]).exists() or (d / "ss" / t["screenshot"]).exists()):
            H.fail(f"tiket {t.get('ref_id')}", "screenshot bukti tiket tidak ditemukan")

    # ---- catatan submission tim: jeda 5 menit, kuota 60, klaster ke-5, PDF dobel (5.3, 6.1, 9.1 #7)
    import log_submit
    for lvl, pesan in log_submit.cek(seed, t=t_submit, cluster=(c or {}).get("cluster_claim")):
        {"FAIL": H.fail, "WARN": H.warn, "INFO": lambda k, p: H.ok(k, p)}[lvl]("log submission tim", pesan)

    # ---- isian manual
    if not m.get("ringkasan_ditinjau"): H.warn("ringkasan", "belum ditinjau tim (set ringkasan_ditinjau: true di manual.json)")
    if b.get("catatan"):
        for x in b["catatan"]: H.warn("catatan bukti.py", x)

    # ---- situs masih aktif (Lampiran C)
    if not a.offline:
        pakai_doh()
        r = ambil(f"https://{seed}/", timeout=25)
        if not hidup(r): r = ambil(f"https://www.{seed}/", timeout=25)
        (H.ok if hidup(r) else H.fail)("situs masih aktif sekarang", f"HTTP {r.get('status')} {r.get('error', '')}".strip())
    return selesai(H, d)

def selesai(H, d):
    ikon = {"PASS": "✓", "WARN": "!", "FAIL": "✗"}
    lines = [f"Validasi {d.name} - {iso(now())}"]
    for lvl, cek, pesan in sorted(H.rows, key=lambda r: {"FAIL": 0, "WARN": 1, "PASS": 2}[r[0]]):
        lines.append(f" {ikon[lvl]} {lvl:<4} {cek}" + (f" : {pesan}" if pesan else ""))
    n = {k: sum(r[0] == k for r in H.rows) for k in ("FAIL", "WARN", "PASS")}
    lines.append(f"\n{n['FAIL']} FAIL, {n['WARN']} WARN, {n['PASS']} PASS -> " +
                 ("JANGAN SUBMIT DULU" if H.gagal else "siap submit (periksa WARN)"))
    out = "\n".join(lines)
    print(out)
    if d.exists(): (d / "validasi.txt").write_text(out + "\n", encoding="utf-8")
    sys.exit(1 if H.gagal else 0)

if __name__ == "__main__":
    main()
