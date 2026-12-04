"""Catatan submission tim (satu akun per tim) + pengecekan aturan kuota/jeda sebelum submit.

Usage:
  python -I 3_SCRIPT/h303/log_submit.py status                       # ringkasan kuota, jeda, klaster
  python -I 3_SCRIPT/h303/log_submit.py cek <seed>                   # boleh submit sekarang? (jalankan SEBELUM submit)
  python -I 3_SCRIPT/h303/log_submit.py catat <seed> [--id SUB-..] [--oleh nama]   # SETELAH submit baru berhasil
  python -I 3_SCRIPT/h303/log_submit.py update <seed> [--oleh nama]  # SETELAH memperbarui bukti (maks 5x)

Aturan (handbook 5.3, 6.1, 7.1 & deck TM):
  - Jendela submit Minggu 6 Des 2026 00.01-23.59 WIB.
  - Jeda 5 menit antar-submission BARU per tim. Submit ulang domain sama = idempoten (poin tidak bertambah).
  - Update bukti maks 5x per submission. 60 submission pertama poin penuh, sisanya x0,5.
  - Maks 4 klaster dihitung penuh; klaster ke-5 dst x0,5. Banyak seed di klaster yang sama diperiksa saat audit.
  - PDF yang sama untuk beberapa submission = [KOREKSI].
File log: 6_SUBMISSION/_log_submit.json (di-push ke repo supaya semua anggota melihat kuota yang sama: git pull dulu!).
"""
import sys, argparse, datetime, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import SUB, WIB, now, iso, parse_iso, wib_teks, normalisasi_seed, domain_terdaftar, baca_json, tulis_json, \
    folder_seed, utf8_console, ITEMS, CAP_KLASTER

LOG = SUB / "_log_submit.json"
BUKA = datetime.datetime(2026, 12, 6, 0, 1, tzinfo=WIB)
TUTUP = datetime.datetime(2026, 12, 6, 23, 59, 59, tzinfo=WIB)
JEDA = datetime.timedelta(minutes=5)
KUOTA_PENUH, MAKS_UPDATE, KLASTER_PENUH = 60, 5, 4

def muat():
    return baca_json(LOG, {"submissions": []}) or {"submissions": []}

def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).exists() else ""

def domain_set(s):
    return {domain_terdaftar(s["seed"])} | {domain_terdaftar(x) for x in s.get("cluster", [])}

def kelompok_klaster(subs):
    """Union-find: submission yang berbagi domain = satu klaster operator. -> list of list index."""
    induk = list(range(len(subs)))
    def akar(i):
        while induk[i] != i: induk[i] = induk[induk[i]]; i = induk[i]
        return i
    for i in range(len(subs)):
        for j in range(i):
            if domain_set(subs[i]) & domain_set(subs[j]): induk[akar(i)] = akar(j)
    g = {}
    for i in range(len(subs)): g.setdefault(akar(i), []).append(i)
    return list(g.values())

def sudah_diklaim(log=None):
    """Semua domain terdaftar yang sudah masuk submission tim (seed + anggota klaster)."""
    log = log or muat()
    return set().union(*[domain_set(s) for s in log["submissions"]]) if log["submissions"] else set()

def cek(seed, t=None, log=None, cluster=None):
    """-> list (level, pesan). level: FAIL / WARN / INFO."""
    t, log = t or now(), log or muat()
    seed = normalisasi_seed(seed)
    out, subs = [], log["submissions"]
    if not (BUKA <= t <= TUTUP):
        out.append(("WARN", f"di luar jendela submit (6 Des 00.01-23.59 WIB); sekarang {wib_teks(iso(t))}"))
    lama = next((s for s in subs if s["seed"] == seed), None)
    if lama:
        out.append(("WARN", f"{seed} sudah disubmit {wib_teks(lama['waktu'])}: submit ulang idempoten (poin tidak bertambah). "
                            f"Pakai 'update' untuk menambah bukti ({len(lama.get('updates', []))}/{MAKS_UPDATE} terpakai)."))
        if len(lama.get("updates", [])) >= MAKS_UPDATE:
            out.append(("FAIL", f"kuota update bukti {seed} habis ({MAKS_UPDATE}x)"))
    else:
        if subs:
            terakhir = max(parse_iso(s["waktu"]) for s in subs)
            sisa = terakhir + JEDA - t
            if sisa.total_seconds() > 0:
                out.append(("FAIL", f"jeda 5 menit belum lewat: tunggu {int(sisa.total_seconds() // 60)}m{int(sisa.total_seconds() % 60):02d}d "
                                    f"(submission baru terakhir {wib_teks(iso(terakhir))})"))
        if len(subs) >= KUOTA_PENUH:
            out.append(("WARN", f"sudah {len(subs)} submission: yang berikutnya poinnya x0,5"))
        reg = domain_terdaftar(seed)
        cl = {domain_terdaftar(x) for x in (cluster or [])} | {reg}
        bentrok = [s["seed"] for s in subs if domain_set(s) & cl]
        if bentrok:
            out.append(("WARN", f"seed/klaster ini beririsan dengan submission sebelumnya {bentrok}: operator yang sama. Poin klaster "
                                "tidak bertambah dan banyak seed di satu klaster diperiksa saat audit (7.1 #5). Pertimbangkan 'update' saja."))
        else:
            n_kl = len(kelompok_klaster(subs))
            if n_kl >= KLASTER_PENUH:
                out.append(("WARN", f"ini klaster ke-{n_kl + 1}: dihitung x0,5 (maks {KLASTER_PENUH} klaster penuh)"))
    pdf = folder_seed(seed) / "dossier.pdf"
    h = _sha(pdf)
    dobel = [s["seed"] for s in subs if h and s.get("pdf_sha256") == h and s["seed"] != seed]
    if dobel: out.append(("FAIL", f"dossier.pdf identik dengan submission {dobel} (9.1 #7)"))
    if not out: out.append(("INFO", "boleh submit"))
    return out

def status():
    log = muat()
    subs = log["submissions"]
    t = now()
    print(f"Status submission tim - {wib_teks(iso(t))}")
    print(f"  submission baru : {len(subs)} / {KUOTA_PENUH} poin penuh")
    if subs:
        terakhir = max(parse_iso(s["waktu"]) for s in subs)
        sisa = (terakhir + JEDA - t).total_seconds()
        print(f"  terakhir        : {wib_teks(iso(terakhir))} -> " + (f"tunggu {int(sisa)} detik" if sisa > 0 else "boleh submit seed baru"))
    grup = kelompok_klaster(subs)
    print(f"  klaster operator: {len(grup)} (maks {KLASTER_PENUH} dihitung penuh)")
    for i, g in enumerate(grup, 1):
        seeds = [subs[j]["seed"] for j in g]
        dom = set().union(*[domain_set(subs[j]) for j in g])
        tanda = "" if i <= KLASTER_PENUH else "  [x0,5]"
        print(f"   {i}. {', '.join(seeds)}  ({len(dom)} domain){tanda}" + ("  ! >1 seed di klaster sama" if len(g) > 1 else ""))
    for s in subs:
        print(f"  - {s['seed']:<32} {wib_teks(s['waktu'])}  id={s.get('submission_id') or '-'}  poin~{s.get('poin', '?')}  "
              f"update {len(s.get('updates', []))}/{MAKS_UPDATE}  oleh {s.get('oleh') or '-'}")

def catat(seed, sid="", oleh=""):
    seed = normalisasi_seed(seed)
    d = folder_seed(seed)
    c = baca_json(d / "claims.json")
    if not c: sys.exit(f"{d / 'claims.json'} tidak ada; submit dulu hasil dossier.py")
    log = muat()
    if any(s["seed"] == seed for s in log["submissions"]):
        sys.exit(f"{seed} sudah tercatat. Untuk bukti tambahan pakai: log_submit.py update {seed}")
    for lvl, msg in cek(seed, log=log, cluster=c.get("cluster_claim")):
        if lvl != "INFO": print(f"  {lvl}: {msg}")
    poin = sum(ITEMS[x["item_code"]][0] for x in c.get("claims", []) if x.get("item_code") in ITEMS)
    log["submissions"].append({"seed": seed, "waktu": iso(now()), "submission_id": sid, "oleh": oleh,
                               "kategori": c.get("category_claim"), "cluster": c.get("cluster_claim", []),
                               "poin": min(poin, CAP_KLASTER), "item": [x["item_code"] for x in c.get("claims", [])],
                               "pdf_sha256": _sha(d / "dossier.pdf"), "claims_sha256": _sha(d / "claims.json"), "updates": []})
    tulis_json(LOG, log)
    print(f"tercatat: {seed}. Jangan lupa: git add {LOG.relative_to(SUB.parent).as_posix()} && git commit && git push")

def update(seed, oleh=""):
    seed = normalisasi_seed(seed)
    log = muat()
    s = next((s for s in log["submissions"] if s["seed"] == seed), None)
    if not s: sys.exit(f"{seed} belum pernah dicatat sebagai submission")
    if len(s.get("updates", [])) >= MAKS_UPDATE: sys.exit(f"kuota update {seed} sudah {MAKS_UPDATE}x")
    d = folder_seed(seed)
    s.setdefault("updates", []).append({"waktu": iso(now()), "oleh": oleh, "pdf_sha256": _sha(d / "dossier.pdf")})
    tulis_json(LOG, log)
    print(f"update {len(s['updates'])}/{MAKS_UPDATE} untuk {seed} tercatat")

def main():
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("aksi", choices=["status", "cek", "catat", "update"])
    ap.add_argument("seed", nargs="?")
    ap.add_argument("--id", default="")
    ap.add_argument("--oleh", default="")
    a = ap.parse_args()
    if a.aksi == "status": return status()
    if not a.seed: sys.exit("butuh <seed>")
    if a.aksi == "cek":
        c = baca_json(folder_seed(normalisasi_seed(a.seed)) / "claims.json", {}) or {}
        hasil = cek(a.seed, cluster=c.get("cluster_claim"))
        for lvl, msg in hasil: print(f"{lvl}: {msg}")
        sys.exit(1 if any(l == "FAIL" for l, _ in hasil) else 0)
    if a.aksi == "catat": return catat(a.seed, a.id, a.oleh)
    if a.aksi == "update": return update(a.seed, a.oleh)

if __name__ == "__main__":
    main()
