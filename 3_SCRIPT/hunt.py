"""Cari & kumpulkan link mencurigakan (JUDOL + PINJOL) dari urlscan.io (pencarian judul halaman).
Usage: python -I hunt.py [out_dir] [--days D] [--size N] [--pages P] [--min-score S] [--only judol|pinjol]
Env URLSCAN_API_KEY (opsional) untuk limit lebih besar.
Hasil digabung (dedupe) ke out_dir/database_kandidat.csv (internal) & out_dir/kandidat_belum_diverifikasi.csv.

Kerja tim: tiap anggota pakai folder sendiri, mis. `hunt.py 2_DATA_MENTAH/budi`.
Domain yang sudah ada di database anggota lain (semua database_kandidat.csv di bawah --shared)
dilewati, jadi tidak dicari dua kali.
"""
import sys, os, json, time, argparse
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from rules import JUDOL_Q, PINJOL_Q, classify, is_whitelisted
from db import Collector, load_seeds, load_blocklist, utf8_console

def search(q, size, days, key, after=None):
    full = f"({q}) AND date:>now-{days}d"
    url = f"https://urlscan.io/api/v1/search/?q={quote(full)}&size={size}"
    if after: url += f"&search_after={quote(after)}"
    req = Request(url, headers={"User-Agent": "anti-judol-hunter/0.3", **({"API-Key": key} if key else {})})
    for attempt in range(4):
        try:
            with urlopen(req, timeout=40) as r:
                return json.load(r).get("results", [])
        except HTTPError as e:
            if e.code == 429 and attempt < 3:
                wait = int(e.headers.get("Retry-After") or 60) + 5
                print(f"  (kuota urlscan habis: 100 pencarian/jam tanpa API key, tunggu {wait} dtk)", flush=True)
                time.sleep(wait); continue
            raise

def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="2_DATA_MENTAH")
    ap.add_argument("--size", type=int, default=100)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--pages", type=int, default=1, help="halaman hasil per query (100/halaman)")
    ap.add_argument("--min-score", type=int, default=4)
    ap.add_argument("--only", choices=["judol", "pinjol"])
    ap.add_argument("--shared", default="2_DATA_MENTAH",
                    help="folder induk data tim; database anggota lain di bawahnya ikut dipakai untuk dedupe")
    a = ap.parse_args()
    key = os.environ.get("URLSCAN_API_KEY")
    col = Collector(a.out, a.shared, load_blocklist())
    seeds = load_seeds()

    jobs = []
    if a.only != "pinjol":
        jobs += [("judol", q) for q in JUDOL_Q] + [("judol", f'page.title:"{x}"') for x in seeds["judol"]]
    if a.only != "judol":
        jobs += [("pinjol", q) for q in PINJOL_Q] + [("pinjol", f'page.title:"{x}"') for x in seeds["pinjol"]]

    added = {"judol": 0, "pinjol": 0}
    for i, (cat_q, q) in enumerate(jobs, 1):
        after, total, n = None, 0, 0
        for _ in range(a.pages):
            try: res = search(q, a.size, a.days, key, after)
            except Exception as e:
                print(f"! {q}: {e}", flush=True); time.sleep(3); break
            total += len(res)
            for r in res:
                p = r.get("page", {}); dom = (p.get("domain") or "").lower().rstrip(".")
                if not dom or is_whitelisted(dom) or col.has(dom): continue
                cat, sc = classify(dom, p.get("title") or "", p.get("url") or "", seeds)
                if sc < a.min_score: continue
                if col.add(dom, p.get("url", ""), cat, p.get("title"), sc,
                           seen=r.get("task", {}).get("time", ""), query=q, source="urlscan"):
                    n += 1; added[cat] += 1
            if len(res) < a.size or not res[-1].get("sort"): break
            after = ",".join(str(x) for x in res[-1]["sort"])
            time.sleep(2)
        col.save()  # simpan tiap query, aman jika dihentikan
        print(f"[{i}/{len(jobs)}] [{cat_q}] {q}: {total} hasil, +{n} | total kandidat {len(col.seen)}", flush=True)
        time.sleep(2)

    rows = col.save()
    old = Path(a.out) / "suspicious_new_domains.txt"
    if old.exists(): old.unlink()
    c = {k: sum(r["category"] == k for r in rows) for k in ("judol", "pinjol")}
    print(f"ditambahkan run ini: {added} | total kandidat: {c} -> {Path(a.out) / 'database_kandidat.csv'}")

if __name__ == "__main__":
    main()
