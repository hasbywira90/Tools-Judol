"""Verifikasi kandidat & susun output akhir (judol + pinjol), dipecah per 1000.
Usage: python -I finalize.py [hasil] [final] [--per 1000]
Aturan lomba: http/https, tanpa port/user/IP, maks 300 karakter, 1 link per baris.
"""
import sys, csv, shutil, ipaddress, argparse
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from rules import body_hits, is_whitelisted, is_negative, norm_key

CATS = ("judol", "pinjol")
# pinjol lebih rawan salah (berita/situs resmi), jadi syaratnya lebih ketat
MIN_BODY = {"judol": 2, "pinjol": 3}
MIN_TITLE = {"judol": 2, "pinjol": 2}
MIN_SCORE_B = {"judol": 6, "pinjol": 8}

def valid_form(u):
    p = urlparse(u)
    if p.scheme not in ("http", "https") or not p.hostname or p.port or p.username or p.password: return False
    try: ipaddress.ip_address(p.hostname); return False
    except ValueError: pass
    return "." in p.hostname and p.hostname != "localhost" and len(u) <= 300

def check(row):
    cat = row.get("category") or "judol"
    try:
        req = Request(f"https://{row['domain']}/", headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"})
        with urlopen(req, timeout=15) as r:
            body = r.read(200000).decode("utf-8", "ignore").lower(); ok = r.status < 400
    except Exception:
        body, ok = "", False
    bh = body_hits(cat, body)
    th = body_hits(cat, (row.get("title") or "").lower())
    if is_negative(row.get("title")): tier = "C_weak"
    elif ok and bh >= MIN_BODY[cat]: tier = "A_verified"
    elif th >= MIN_TITLE[cat] and int(row["score"]) >= MIN_SCORE_B[cat]: tier = "B_title_strong"
    else: tier = "C_weak"
    return {**row, "category": cat, "live": ok, "body_hits": bh, "tier": tier}

def write_chunks(folder, items, per, name):
    """folder/<name>_url_0001-1000.txt, <name>_domain_0001-1000.txt, <name>_semua.csv"""
    folder.mkdir(parents=True, exist_ok=True)
    urls = [f"https://{d}/" for d in items]
    with open(folder / f"{name}_semua.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["domain", "url"]); w.writerows(zip(items, urls))
    width = max(4, len(str(len(items))))
    for n, i in enumerate(range(0, len(items), per), 1):
        tag = f"{i+1:0{width}d}-{min(i+per, len(items)):0{width}d}"
        (folder / f"{name}_url_{tag}.txt").write_text("\n".join(urls[i:i+per]) + "\n", encoding="utf-8")
        (folder / f"{name}_domain_{tag}.txt").write_text("\n".join(items[i:i+per]) + "\n", encoding="utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp", nargs="?", default="2_DATA_MENTAH")
    ap.add_argument("out", nargs="?", default="1_HASIL_SIAP_SUBMIT")
    ap.add_argument("--per", type=int, default=1000)
    a = ap.parse_args()
    # gabungkan data semua anggota: 2_DATA_MENTAH/<nama>/database_kandidat.csv
    files = sorted(Path(a.inp).glob("*/database_kandidat.csv"))
    if not files: sys.exit(f"Tidak ada data di {a.inp}/<nama>/database_kandidat.csv. Jalankan hunt.py --nama <nama> dulu.")
    merged = {}
    for fp in files:
        for r in csv.DictReader(open(fp, encoding="utf-8")):
            r["anggota"] = fp.parent.name
            k = norm_key(r["domain"])
            if k not in merged or int(r["score"]) > int(merged[k]["score"]): merged[k] = r
        print(f"  {fp.parent.name}: dimuat")
    rows = list(merged.values())
    print(f"gabungan {len(files)} anggota: {len(rows)} domain unik")
    rows = [r for r in rows if valid_form(f"https://{r['domain']}/") and not is_whitelisted(r["domain"])
            and not ("berlesen" in r["domain"])]
    print(f"cek {len(rows)} kandidat ...")
    with ThreadPoolExecutor(30) as ex: res = list(ex.map(check, rows))

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    # bersihkan output lama yang dibuat script ini
    for old in ["batch_20", "judol", "pinjol", "semua", "1_JUDOL", "2_PINJOL", "3_GABUNGAN"]:
        if (out / old).is_dir(): shutil.rmtree(out / old)
    for old in ["LINK_SUBMIT.txt", "links.csv", "report.csv", "_detail.csv"]:
        if (out / old).exists():
            try: (out / old).unlink()
            except PermissionError: print(f"  (lewati {old}: sedang dibuka program lain, hapus manual nanti)")

    rank = {"A_verified": 0, "B_title_strong": 1, "C_weak": 2}
    res.sort(key=lambda r: (rank[r["tier"]], r["status"] != "NEW", -int(r["score"])))
    with open(out / "detail_verifikasi.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys())); w.writeheader(); w.writerows(res)

    # hapus duplikat (normalisasi aturan lomba); simpan entri terbaik (urutan sudah tier terbaik dulu)
    good, keys, dup = [], set(), 0
    for r in res:
        if r["tier"] == "C_weak": continue
        k = norm_key(r["domain"])
        if k in keys: dup += 1; continue
        keys.add(k); r["domain"] = k; good.append(r)
    print(f"duplikat dibuang: {dup}")
    summary = []
    import datetime
    summary = [f"Hasil deteksi link mencurigakan - {datetime.datetime.now():%d %b %Y %H:%M}", ""]
    for folder, cat in (("1_JUDOL", "judol"), ("2_PINJOL", "pinjol")):
        doms = [r["domain"] for r in good if r["category"] == cat]
        write_chunks(out / folder, doms, a.per, cat)
        summary.append(f"{folder:12s}: {len(doms):6d} domain  ({-(-len(doms)//a.per)} file per {a.per})")
    write_chunks(out / "3_GABUNGAN", [r["domain"] for r in good], a.per, "gabungan")
    with open(out / "3_GABUNGAN" / "gabungan_semua.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["domain", "url", "kategori"])
        w.writerows((r["domain"], f"https://{r['domain']}/", r["category"]) for r in good)
    summary += [f"{'3_GABUNGAN':12s}: {len(good):6d} domain", "",
                f"Kandidat lemah yang dibuang: {sum(r['tier']=='C_weak' for r in res)}",
                "Format nama: <kategori>_url_<nomor awal>-<nomor akhir>.txt (link) / _domain_ (domain saja)"]
    # verifikasi akhir: baca ulang semua file output, pastikan 0 duplikat
    for folder in ("1_JUDOL", "2_PINJOL", "3_GABUNGAN"):
        for kind in ("url", "domain"):
            lines = [l for f in sorted((out / folder).glob(f"*_{kind}_*.txt"))
                     for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
            ks = [norm_key(l) for l in lines]
            assert len(ks) == len(set(ks)), f"DUPLIKAT ditemukan di {folder} ({kind})"
    j = {norm_key(l) for f in (out / "1_JUDOL").glob("*_url_*.txt") for l in f.read_text(encoding="utf-8").split()}
    p = {norm_key(l) for f in (out / "2_PINJOL").glob("*_url_*.txt") for l in f.read_text(encoding="utf-8").split()}
    assert not (j & p), "domain muncul di judol DAN pinjol"
    summary.append("Cek duplikat: LULUS (0 duplikat, normalisasi sesuai aturan lomba)")
    print("cek duplikat: LULUS")
    (out / "RINGKASAN.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join(summary))

if __name__ == "__main__":
    main()
