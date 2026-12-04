"""Perluas klaster operator dari seed + susun timeline rotasi & peta jaringan (KLASTER_3/10/DOSSIER).

Usage:
  python -I -u 3_SCRIPT/h303/klaster.py <seed> [--maks 40] [--crt] [--tanpa-urlscan] [--tanpa-timeline]

Jalankan SETELAH bukti.py dan SEBELUM dossier.py. Semua pivot pasif, dari sumber publik:
  - urlscan.io: hasil scan lain yang memuat favicon yang sama (hash:<sha256 favicon>) / judul halaman yang sama.
  - database kandidat tim (2_DATA_MENTAH, 1_HASIL_SIAP_SUBMIT): token merek / judul yang sama.
  - crt.sh (--crt): sertifikat yang memuat token merek (bisa lambat, sering 502).
Setiap kandidat cuma di-GET halaman utamanya, lalu diuji dengan aturan anggota yang sama dengan bukti.py:
hidup, >=2 kelompok elemen judol, >=2 kelas sinyal dengan seed, minimal satu kuat (favicon/pelacak/sertifikat).
Kemiripan nama/judul saja TIDAK PERNAH cukup.

Timeline per domain: tanggal registrasi (RDAP), scan urlscan pertama/terakhir, snapshot Wayback pertama/terakhir,
status sekarang. Peta jaringan: favicon/pelacak/NS/IP yang dipakai bersama. Hasil ditulis ke bukti.json.
"""
import sys, re, csv, json, argparse
from pathlib import Path
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from common import (ROOT, now, iso, normalisasi_seed, domain_terdaftar, valid_seed, pakai_doh, ambil, teks_body,
                    urlscan_cari, baca_json, tulis_json, folder_seed, utf8_console, MULTI_SUFFIX)
from bukti import (profil_host, sinyal, anggota_sah, token_merek, judul_inti, rdap, asn_ip, arsip, LEWATI_HOST, PENDEK,
                   CDN_ASN)

PIVOT = "pivot_"

def csv_kandidat():
    """Semua domain dari data tim: {domain_terdaftar: {host, judul, sumber}}."""
    out = {}
    files = list((ROOT / "2_DATA_MENTAH").glob("*/database_kandidat.csv")) + [ROOT / "1_HASIL_SIAP_SUBMIT" / "detail_verifikasi.csv"]
    for f in files:
        if not f.exists(): continue
        with open(f, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                h = normalisasi_seed(r.get("domain") or r.get("url") or "")
                if not valid_seed(h) or (r.get("category") and r["category"] != "judol"): continue
                out.setdefault(domain_terdaftar(h), {"host": h, "judul": r.get("title", ""), "sumber": f.parent.name})
    return out

def platform(dom):
    """Subdomain platform hosting gratis (pages.dev, vercel.app, ...): RDAP milik platform, bukan operator."""
    return any(dom.endswith("." + s) for s in MULTI_SUFFIX if not re.fullmatch(r"[a-z]{2,3}\.[a-z]{2}", s))

def cari_kandidat(b, args, log):
    seed, reg = b["seed"], b["domain_terdaftar"]
    kand = {}
    def tambah(host, alasan, catatan):
        h = normalisasi_seed(host)
        if not valid_seed(h): return
        dm = domain_terdaftar(h)
        if dm == reg or dm in LEWATI_HOST or h in PENDEK or dm in kand: return
        kand[dm] = {"host": h, "alasan": PIVOT + alasan, "catatan": catatan}

    # 1. urlscan: favicon & judul identik
    if not args.tanpa_urlscan:
        fav = b.get("favicon") or {}
        q = []
        if fav.get("sha256"): q.append(("urlscan_favicon", f"hash:{fav['sha256']}", "favicon sha256 sama di arsip urlscan"))
        j = (b["home"].get("judul") or "").strip()
        if len(j) >= 15: q.append(("urlscan_judul", 'page.title:"%s"' % j.replace('"', '\\"')[:200], "judul identik di arsip urlscan"))
        for alasan, qq, cat in q:
            res, err = urlscan_cari(qq, 200)
            log(f"   urlscan {alasan}: {len(res)} hasil" + (f" ({err})" if err else ""))
            for x in res:
                tambah((x.get("page") or {}).get("domain", ""), alasan, cat)

    # 2. database kandidat tim
    tok = token_merek(seed)
    inti = judul_inti(b["home"].get("judul"), [seed])
    n = 0
    for dm, r in csv_kandidat().items():
        tk = token_merek(r["host"]) & tok
        sama_judul = inti and len(inti) > 15 and judul_inti(r["judul"], [r["host"]]) == inti
        if tk or sama_judul:
            n += 1
            tambah(r["host"], "db", "data tim: " + ("token " + ", ".join(sorted(tk)) if tk else "judul sama"))
    log(f"   database kandidat tim: {n} cocok token/judul")

    # 3. crt.sh token merek (opsional)
    if args.crt:
        for t in sorted(tok, key=len, reverse=True)[:2]:
            r = ambil(f"https://crt.sh/?q={quote('%' + t + '%')}&output=json&exclude=expired", limit=8_000_000, timeout=90)
            try:
                rows = json.loads(teks_body(r))
            except Exception:
                log(f"   crt.sh %{t}%: gagal ({r.get('status')})"); continue
            hs = {n.strip().lower().lstrip("*.") for x in rows for n in str(x.get("name_value", "")).split("\n")}
            log(f"   crt.sh %{t}%: {len(hs)} nama")
            for h in hs:
                if t in h: tambah(h, "crt", f"sertifikat memuat token '{t}'")
    return kand

def seed_profil(b):
    return {"host": b["seed"], "domain": b["domain_terdaftar"], "favicon": b.get("favicon"), "pelacak": b.get("pelacak", []),
            "ns": sorted(b["dns"].get("NS", [])), "asn": b.get("asn", []), "judul": b["home"].get("judul"),
            "og_site": b["home"].get("og_site")}

# ---------------- timeline & peta ----------------
def wayback_ujung(dom):
    """Snapshot pertama & terakhir di Wayback (CDX API)."""
    out = {}
    for k, lim in (("pertama", "1"), ("terakhir", "-1")):
        r = ambil(f"https://web.archive.org/cdx/search/cdx?url={quote(dom)}&output=json&limit={lim}&fl=timestamp,original,statuscode",
                  timeout=40, limit=200_000)
        try:
            rows = json.loads(teks_body(r))
            if len(rows) > 1:
                ts, orig = rows[1][0], rows[1][1]
                out[k] = {"waktu": f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}T{ts[8:10]}:{ts[10:12]}:{ts[12:14]}Z",
                          "url": f"https://web.archive.org/web/{ts}/{orig}"}
        except Exception:
            pass
    return out

def urlscan_ujung(dom):
    res, err = urlscan_cari(f"page.domain:{dom}", 100)
    if not res: return {"error": err} if err else {}
    t = sorted(res, key=lambda x: (x.get("task") or {}).get("time", ""))
    f = lambda x: {"waktu": (x.get("task") or {}).get("time"), "permalink": f"https://urlscan.io/result/{x.get('_id')}/"}
    return {"jumlah": len(res), "pertama": f(t[0]), "terakhir": f(t[-1])}

def timeline_domain(dom, host, hidup_skrg, args):
    e = {"domain": dom, "host": host, "hidup_sekarang": hidup_skrg}
    if not platform(dom):
        w = rdap(dom)
        e["registrasi"] = w.get("dibuat") or ""
        e["registrar"] = w.get("registrar", "")
    if not args.tanpa_urlscan: e["urlscan"] = urlscan_ujung(dom)
    e["wayback"] = wayback_ujung(dom)
    tgl = [x for x in [e.get("registrasi"), (e.get("urlscan") or {}).get("pertama", {}).get("waktu"),
                       e["wayback"].get("pertama", {}).get("waktu")] if x]
    e["muncul_pertama"] = min(tgl) if tgl else ""
    arsip = [(e.get("urlscan") or {}).get("terakhir", {}).get("permalink"), e["wayback"].get("terakhir", {}).get("url")]
    e["arsip"] = [x for x in arsip if x]
    return e

def peta(b, ang):
    """Hub sinyal bersama: (jenis, nilai) -> domain. Hanya nilai yang dipakai >=2 domain. IP CDN tidak dihitung."""
    semua = [{"domain": b["domain_terdaftar"], "favicon": b.get("favicon"), "pelacak": b.get("pelacak", []),
              "ns": b["dns"].get("NS", []), "ip": [x["ip"] for x in b.get("asn", []) if x.get("asn") and x["asn"] not in CDN_ASN]}]
    semua += [{"domain": m["domain"], "favicon": m.get("favicon"), "pelacak": m.get("pelacak", []), "ns": m.get("ns", []),
               "ip": [] if m.get("asn_cdn", True) else m.get("ip", [])} for m in ang]
    hub = {}
    for x in semua:
        nilai = [("pelacak", p["id"]) for p in x["pelacak"]] + [("IP non-CDN", i) for i in x["ip"]]
        if (x.get("favicon") or {}).get("mmh3") is not None: nilai.append(("favicon mmh3", str(x["favicon"]["mmh3"])))
        if x["ns"]: nilai.append(("NS pair", " + ".join(sorted(x["ns"]))))
        for k in nilai: hub.setdefault(k, set()).add(x["domain"])
    return [{"jenis": j, "nilai": v, "domain": sorted(d)} for (j, v), d in sorted(hub.items()) if len(d) >= 2]

def main():
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("seed")
    ap.add_argument("--maks", type=int, default=40, help="maks kandidat pivot yang diprofilkan")
    ap.add_argument("--crt", action="store_true", help="pivot crt.sh token merek (lambat)")
    ap.add_argument("--tanpa-urlscan", action="store_true")
    ap.add_argument("--tanpa-timeline", action="store_true")
    ap.add_argument("--arsip", action="store_true",
                    help="simpan ke Wayback (+urlscan bila URLSCAN_API_KEY) domain klaster yang BELUM punya arsip. "
                         "Mengirim URL ke layanan publik.")
    a = ap.parse_args()
    pakai_doh()
    seed = normalisasi_seed(a.seed)
    d = folder_seed(seed)
    b = baca_json(d / "bukti.json")
    if not b: sys.exit(f"{d / 'bukti.json'} belum ada: jalankan dulu bukti.py {seed}")
    log = lambda *x: print(f"[{seed}]", *x, flush=True)

    b["mirror"] = [m for m in b.get("mirror", []) if not str(m.get("alasan", "")).startswith(PIVOT)]   # ulang = ganti
    sudah = {m["domain"] for m in b["mirror"]}
    log("1/3 mencari kandidat (urlscan, data tim" + (", crt.sh" if a.crt else "") + ") ...")
    kand = {k: v for k, v in cari_kandidat(b, a, log).items() if k not in sudah}
    urut = sorted(kand.values(), key=lambda k: ["urlscan_favicon", "urlscan_judul", "crt", "db"].index(k["alasan"][len(PIVOT):]))[: a.maks]
    log(f"2/3 memprofilkan {len(urut)} kandidat (GET halaman utama saja) ...")
    sp = seed_profil(b)
    san = set(b["sertifikat"].get("san", [])) | set(b["crtsh"].get("nama", []))
    with ThreadPoolExecutor(8) as ex:
        profs = list(ex.map(lambda k: profil_host(k["host"]), urut))
    baru = 0
    for k, p in zip(urut, profs):
        if p.get("redirect_ke") and domain_terdaftar(p["redirect_ke"]) in ({b["domain_terdaftar"]} | sudah):
            p["catatan_redirect"] = f"redirect ke {p['redirect_ke']} (domain klaster)"
        p.update(alasan=k["alasan"], teks_link=k["catatan"], url_link="")
        kelas = sinyal(sp, p, san, k["alasan"]) if p["hidup"] else {}
        p["kelas"], p["anggota"] = kelas, anggota_sah(p, kelas)
        baru += p["anggota"]
        b["mirror"].append(p)
        if p["anggota"]: log(f"   + {p['host']}  [{', '.join(kelas)}]  ({k['catatan']})")
    ang = [m for m in b["mirror"] if m.get("anggota")]
    ang = list({m["domain"]: m for m in ang if m["domain"] != b["domain_terdaftar"]}.values())
    log(f"   anggota baru dari pivot: {baru}; total klaster {len(ang) + 1} domain")

    if not a.tanpa_timeline:
        log(f"3/3 timeline rotasi & arsip untuk {len(ang) + 1} domain (RDAP, urlscan, Wayback) ...")
        doms = [(b["domain_terdaftar"], seed, True)] + [(m["domain"], m["host"], bool(m.get("hidup"))) for m in ang]
        with ThreadPoolExecutor(4) as ex:
            tl = list(ex.map(lambda x: timeline_domain(x[0], x[1], x[2], a), doms))
        for m in ang:                                   # ASN anggota untuk peta (IP non-CDN saja yang bermakna)
            m["asn"] = [asn_ip(i) for i in m.get("ip", [])[:2]]
            m["asn_cdn"] = all(x.get("asn") in CDN_ASN for x in m["asn"] if x.get("asn"))
        kurang = [e for e in tl if not e.get("arsip")]
        if kurang and a.arsip:
            log(f"   mengarsipkan {len(kurang)} domain yang belum punya arsip (Wayback, urlscan) ...")
            for e in kurang:
                ar = arsip(e["domain"], f"https://{e['host']}/", kirim=True)
                e["arsip"] = [x["permalink"] for x in ar.get("dikirim", []) if x.get("permalink")]
                e["arsip_dikirim_tim"] = bool(e["arsip"])
        tl.sort(key=lambda e: e.get("muncul_pertama") or "9999")
        b["klaster_dossier"] = {"dibuat": iso(now()), "timeline": tl, "peta": peta(b, ang),
                                "sumber": ["rdap.org", "urlscan.io", "web.archive.org CDX"]}
        lengkap = sum(1 for e in tl if e.get("muncul_pertama") and e.get("arsip"))
        log(f"   timeline {len(tl)} domain, {lengkap} dengan tanggal + arsip; {len(b['klaster_dossier']['peta'])} hub sinyal bersama")
        kurang = [e["domain"] for e in tl if not (e.get("muncul_pertama") and e.get("arsip"))]
        if kurang:
            log(f"   ! KLASTER_DOSSIER butuh tanggal + arsip untuk SEMUA domain. Kurang: {', '.join(kurang)}")
            log("     -> jalankan ulang dengan --arsip, atau keluarkan lewat manual.json 'kecualikan_anggota_klaster'")
    tulis_json(d / "bukti.json", b)
    log("selesai -> bukti.json diperbarui. Lanjut: python -I 3_SCRIPT/h303/dossier.py", seed)

if __name__ == "__main__":
    main()
