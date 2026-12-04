"""Pilih seed terbaik dari data kandidat tim: satu seed per operator, diurutkan potensi poinnya.

Usage:
  python -I -u 3_SCRIPT/h303/pilih_seed.py [--top 40] [--cek 20] [--anggota hasby,hammad,hanz,likdevsec]

Sumber: 1_HASIL_SIAP_SUBMIT/detail_verifikasi.csv + 2_DATA_MENTAH/*/database_kandidat.csv (kategori judol).
Langkah:
  1. Kelompokkan domain per operator: token merek yang sama di nama domain (mis. visabet88-hoki.com &
     visabet88play.org), atau merek di judul (kalau judul hanya menyebut <=2 merek; halaman agregator diabaikan).
  2. Buang operator yang sudah disubmit tim (6_SUBMISSION/_log_submit.json).
  3. Skor potensi: banyak domain (KLASTER_3/10), banyak yang hidup terakhir dicek, status NEW (belum ada di blocklist
     publik: peluang jadi pelapor pertama klaster lebih besar), punya domain sendiri (bukan subdomain pages.dev dll.:
     ada registrar untuk EVID_FINGERPRINT dan jalur ACT_TICKET).
  4. Seed per operator: domain sendiri > hidup > NEW > skor judul > terbaru.
  5. --cek N: GET halaman utama N teratas SEKARANG (pasif): hidup? elemen judol? ada link alternatif? jumlah domain
     luar yang ditautkan. Seed yang mati diganti domain lain di operator yang sama.
Hasil: 6_SUBMISSION/_antrian_seed.csv (+ kolom anggota bila --anggota). Ini hanya ANTRIAN: tetap jalankan bukti.py,
klaster.py, dossier.py, validasi.py per seed, dan log_submit.py cek sebelum submit.
"""
import sys, re, csv, argparse
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, SUB, normalisasi_seed, valid_seed, domain_terdaftar, pakai_doh, ambil, hidup, teks_body, \
    host_of, utf8_console
from bukti import analisis, anchors, ALT_RX, LEWATI_HOST, UMUM
from klaster import platform
import log_submit

MEREK = re.compile(r"(?<![a-z])([a-z]{3,}\d{2,4})(?!\d)")     # pola nama merek judol: visabet88, pakong88, olx188
_UMUM_RX = re.compile("|".join(sorted(UMUM | {"hoki", "jp", "win", "agen", "bandar", "pola", "akun", "demo", "pg", "mpo", "zeus",
                                              "olympus", "bonanza", "scatter", "mahjong", "bola", "sbo", "new", "pro", "pg"},
                                       key=len, reverse=True)))

def generik(merek):
    """slot88, toto88, linksitusgacor88, situsslot777: hanya kata umum + angka -> bukan nama merek."""
    return len(_UMUM_RX.sub("", re.sub(r"\d", "", merek))) < 3

def muat_kandidat():
    """{domain_terdaftar: info} gabungan semua file; nilai terbaik per domain dipertahankan."""
    rows = {}
    files = [ROOT / "1_HASIL_SIAP_SUBMIT" / "detail_verifikasi.csv"] + sorted((ROOT / "2_DATA_MENTAH").glob("*/database_kandidat.csv"))
    for f in files:
        if not f.exists(): continue
        with open(f, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if (r.get("category") or "judol") != "judol": continue
                h = normalisasi_seed(r.get("domain") or r.get("url") or "")
                if not valid_seed(h): continue
                dm = domain_terdaftar(h)
                x = rows.setdefault(dm, {"domain": dm, "host": dm, "host_asli": h, "judul": "", "skor": 0, "new": False,
                                         "hidup": None, "tier": "", "seen": "", "sumber": set()})
                x["sumber"].add(f.parent.name if f.parent.name != "1_HASIL_SIAP_SUBMIT" else "hasil")
                try: x["skor"] = max(x["skor"], int(float(r.get("score") or 0)))
                except ValueError: pass
                x["new"] |= (r.get("status") == "NEW")
                if r.get("live") in ("True", "False"):
                    x["hidup"] = (r["live"] == "True") or bool(x["hidup"])
                x["tier"] = r.get("tier") or x["tier"]
                if (r.get("seen") or "") > x["seen"]: x["seen"] = r["seen"]
                if len(r.get("title") or "") > len(x["judul"]): x["judul"] = r["title"]
                if len(h) < len(x["host_asli"]): x["host_asli"] = h   # seed = apex; host_asli cadangan bila apex mati
    return rows

def kunci_merek(x):
    """Kunci pengelompokan operator. Sengaja ketat supaya tidak berantai menggabungkan operator berbeda:
    merek ber-angka di label domain (visabet88-hoki.com -> visabet88), label domain utuh (visabet.com ~ visabet.net),
    dan merek di judul HANYA bila judul menyebut tepat satu merek (halaman agregator/SEO spam diabaikan)."""
    lab = x["domain"].split(".")[0]
    k = {"lab:" + lab} | {m for m in MEREK.findall(lab) if not generik(m)}
    mj = {m for m in MEREK.findall((x["judul"] or "").lower()) if not generik(m)}
    if len(mj) == 1: k |= mj
    return k

def kelompokkan(rows):
    doms = list(rows)
    induk = {d: d for d in doms}
    def akar(d):
        while induk[d] != d: induk[d] = induk[induk[d]]; d = induk[d]
        return d
    pemilik = {}
    for d in doms:
        for t in kunci_merek(rows[d]):
            if t in pemilik: induk[akar(d)] = akar(pemilik[t])
            else: pemilik[t] = d
    g = {}
    for d in doms: g.setdefault(akar(d), []).append(rows[d])
    return list(g.values())

def nama_operator(anggota):
    c = Counter(t for x in anggota for t in kunci_merek(x) if not t.startswith("lab:"))
    return c.most_common(1)[0][0] if c else anggota[0]["domain"].split(".")[0]

def urut_seed(x):
    return (not platform(x["domain"]), x["hidup"] is True, x["new"], x["skor"], x["seen"])

def skor_operator(op):
    a = op["anggota"]
    bermerek = op["nama"] in op["seed"]["domain"].split(".")[0]
    n = len(a)
    hidup_n = sum(1 for x in a if x["hidup"])
    new_n = sum(1 for x in a if x["new"])
    sendiri = any(not platform(x["domain"]) for x in a)
    return min(n, 12) * 3 + min(hidup_n, 10) * 2 + min(new_n, 10) * 2 + (6 if sendiri else 0) + (4 if op["seed"]["hidup"] else 0) + (8 if bermerek else 0)

def cek_cepat(x):
    r = {}
    for u in dict.fromkeys((f"https://{x['host']}/", f"http://{x['host']}/", f"https://{x['host_asli']}/")):
        r = ambil(u, timeout=20, limit=1_500_000)
        if hidup(r): break
    if not hidup(r):
        return {"cek_hidup": False, "cek_status": r.get("status") or (r.get("error") or "")[:30]}
    if x["host_asli"] != x["host"] and host_of(r["url_akhir"]).endswith(x["host_asli"]):
        x["host"] = x["host_asli"]                       # apex mati / tidak judol, subdomainnya yang hidup
    doc = teks_body(r)
    an = analisis(doc)
    anc = anchors(doc, r["url_akhir"])
    luar = {domain_terdaftar(host_of(a["url"])) for a in anc if host_of(a["url"])} - {x["domain"]} - LEWATI_HOST
    alt = any(ALT_RX.search(a["teks"] + " " + a["url"]) for a in anc)
    return {"cek_hidup": True, "cek_status": r["status"], "cek_elemen": len(an["elemen"]), "cek_alt": alt,
            "cek_luar": len(luar), "cek_pelacak": len(an["pelacak"]),
            "cek_redirect": host_of(r["url_akhir"]) if domain_terdaftar(host_of(r["url_akhir"])) != x["domain"] else ""}

def main():
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--cek", type=int, default=0, help="cek hidup/elemen N operator teratas sekarang")
    ap.add_argument("--anggota", default="", help="bagi antrian bergiliran ke anggota (dipisah koma)")
    ap.add_argument("--min-domain", type=int, default=1)
    a = ap.parse_args()

    rows = muat_kandidat()
    sudah = log_submit.sudah_diklaim()
    grup = kelompokkan(rows)
    ops = []
    for g in grup:
        if len(g) < a.min_domain: continue
        if {x["domain"] for x in g} & sudah: continue
        nama = nama_operator(g)
        # domain yang labelnya memuat merek operator dulu: situs sah yang diretas (registrar/infra milik korban) belakangan
        g.sort(key=lambda x: (nama in x["domain"].split(".")[0], *urut_seed(x)), reverse=True)
        op = {"nama": nama, "anggota": g, "seed": g[0]}
        op["skor"] = skor_operator(op)
        ops.append(op)
    ops.sort(key=lambda o: o["skor"], reverse=True)
    print(f"{len(rows)} domain kandidat judol -> {len(grup)} operator; {len(sudah)} domain sudah disubmit tim dibuang; "
          f"{len(ops)} operator tersisa")

    if a.cek:
        pakai_doh()
        top = ops[: a.cek]
        print(f"cek cepat {len(top)} operator teratas (GET halaman utama, maks 3 domain per operator) ...", flush=True)
        def cek_op(op):
            for x in op["anggota"][:3]:
                try: c = cek_cepat(x)
                except Exception as e: c = {"cek_hidup": False, "cek_status": f"galat {type(e).__name__}"}
                if c["cek_hidup"] and c.get("cek_elemen", 0) >= 2:
                    op["seed"] = x; op["cek"] = c; return op
                op.setdefault("cek", c)
            return op
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(cek_op, top))
        for op in top:                                   # skor ulang dengan hasil cek
            c = op.get("cek") or {}
            op["skor"] += (-10 if c.get("cek_redirect") else 0) + (10 if c.get("cek_hidup") and c.get("cek_elemen", 0) >= 3 else -30) + (5 if c.get("cek_alt") else 0) \
                + min(c.get("cek_luar", 0), 5)
        ops.sort(key=lambda o: o["skor"], reverse=True)

    anggota = [x.strip() for x in a.anggota.split(",") if x.strip()]
    out = SUB / "_antrian_seed.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    kol = ["urut", "anggota", "seed", "operator", "skor", "domain_dikenal", "hidup_terakhir", "new", "domain_sendiri",
           "cek_hidup", "cek_status", "cek_elemen", "cek_alt", "cek_luar", "cek_redirect", "contoh_domain_lain"]
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, kol)
        w.writeheader()
        for i, op in enumerate(ops[: a.top], 1):
            g, c = op["anggota"], op.get("cek") or {}
            w.writerow({"urut": i, "anggota": anggota[(i - 1) % len(anggota)] if anggota else "", "seed": op["seed"]["host"],
                        "operator": op["nama"], "skor": op["skor"], "domain_dikenal": len(g),
                        "hidup_terakhir": sum(1 for x in g if x["hidup"]), "new": sum(1 for x in g if x["new"]),
                        "domain_sendiri": "ya" if not platform(op["seed"]["domain"]) else "tidak",
                        **{k: c.get(k, "") for k in kol if k.startswith("cek_")},
                        "contoh_domain_lain": " ".join(x["host"] for x in g if x is not op["seed"])[:300]})
    print(f"{'#':>3} {'seed':<38} {'operator':<16} {'skor':>4} {'dom':>4} {'hidup':>5} {'NEW':>4}  cek")
    for i, op in enumerate(ops[: a.top], 1):
        g, c = op["anggota"], op.get("cek")
        ck = "" if not c else (f"hidup {c['cek_status']}, elemen {c.get('cek_elemen', 0)}, alt {'ya' if c.get('cek_alt') else '-'}, "
                               f"luar {c.get('cek_luar', 0)}" + (f", redirect {c['cek_redirect']}" if c.get("cek_redirect") else "")
                               if c["cek_hidup"] else f"MATI ({c['cek_status']})")
        ang = f" [{anggota[(i - 1) % len(anggota)]}]" if anggota else ""
        print(f"{i:>3} {op['seed']['host'][:38]:<38} {op['nama'][:16]:<16} {op['skor']:>4} {len(g):>4} "
              f"{sum(1 for x in g if x['hidup']):>5} {sum(1 for x in g if x['new']):>4}  {ck}{ang}")
    print(f"\nantrian -> {out}")
    print("Ingat: 1 seed per operator (anti-farming 9.2 #12), maks 4 klaster dihitung penuh. Seed MATI jangan disubmit.")

if __name__ == "__main__":
    main()
