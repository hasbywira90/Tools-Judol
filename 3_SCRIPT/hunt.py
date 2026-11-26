"""Cari & kumpulkan link mencurigakan (JUDOL + PINJOL) dari urlscan.io (pencarian publik).
Usage: python -I hunt.py --nama <nama> [out_dir] [--days D] [--size N] [--pages P] [--min-score S] [--only judol|pinjol]
Env URLSCAN_API_KEY (opsional) untuk limit lebih besar.
Hasil digabung (dedupe) ke out_dir/database_kandidat.csv (internal) & out_dir/kandidat_belum_diverifikasi.csv (domain,url,kategori).
"""
import sys, os, csv, json, time, argparse
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError
sys.path.insert(0, str(Path(__file__).parent))
from detect_collect import load  # blocklist lokal (judol)
from rules import JUDOL_Q, PINJOL_Q, classify, is_whitelisted, norm_key

def load_seeds():
    f = Path(__file__).parent / "seeds.txt"
    out = {"judol": [], "pinjol": []}
    if not f.exists(): return out
    cat = "judol"
    for l in f.read_text(encoding="utf-8").splitlines():
        l = l.strip().lower()
        if not l: continue
        if l.startswith("[") and l.endswith("]"): cat = l[1:-1] if l[1:-1] in out else "judol"; continue
        if l.startswith("#"): continue
        out[cat].append(l.split(".")[0] if "." in l else l)
    return out

def search(q, size, days, key, after=None):
    full = f"({q}) AND date:>now-{days}d"
    url = f"https://urlscan.io/api/v1/search/?q={quote(full)}&size={size}"
    if after: url += f"&search_after={quote(after)}"
    req = Request(url, headers={"User-Agent": "anti-judol-hunter/0.2", **({"API-Key": key} if key else {})})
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

def save(seen, f, out):
    rows = sorted(seen.values(), key=lambda x: (x["category"], -int(x["score"])))
    fields = ["domain", "url", "category", "title", "score", "status", "seen", "query"]
    tmp = f.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    tmp.replace(f)
    with open(out / "kandidat_belum_diverifikasi.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["domain", "url", "kategori"])
        w.writerows((r["domain"], r["url"], r["category"]) for r in rows)
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="2_DATA_MENTAH")
    ap.add_argument("--nama", required=True, help="nama anggota tim, data disimpan di 2_DATA_MENTAH/<nama>/")
    ap.add_argument("--size", type=int, default=100)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--pages", type=int, default=1, help="halaman hasil per query (100/halaman)")
    ap.add_argument("--min-score", type=int, default=4)
    ap.add_argument("--only", choices=["judol", "pinjol"])
    a = ap.parse_args()
    key = os.environ.get("URLSCAN_API_KEY")
    idx = load()
    if len(idx) < 100000:
        print("!! PERINGATAN: blocklist belum lengkap (folder dns-blocklists / anti-gambling-domains belum di-clone).\n"
              "!! Domain yang sudah dikenal publik tidak bisa ditandai 'known'. Lihat README bagian Persiapan.", flush=True)
    seeds = load_seeds()
    nama = a.nama.strip().lower().replace(" ", "_")
    out = Path(a.out) / nama; out.mkdir(parents=True, exist_ok=True)
    f = out / "database_kandidat.csv"
    # domain yang sudah ditemukan anggota tim lain: dilewati supaya tidak dobel
    others = set()
    for of in Path(a.out).glob("*/database_kandidat.csv"):
        if of.parent.name == nama: continue
        others |= {norm_key(r["domain"]) for r in csv.DictReader(open(of, encoding="utf-8"))}
    print(f"[{nama}] data disimpan di {out} | {len(others)} domain milik anggota lain akan dilewati", flush=True)
    seen = {}
    if f.exists():
        for row in csv.DictReader(open(f, encoding="utf-8")):
            row.setdefault("category", "judol"); row["category"] = row["category"] or "judol"
            seen[norm_key(row["domain"])] = row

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
                if not dom or norm_key(dom) in seen or norm_key(dom) in others or is_whitelisted(dom): continue
                cat, sc = classify(dom, p.get("title") or "", p.get("url") or "", seeds)
                if sc < a.min_score: continue
                parts = dom.split(".")
                known = cat == "judol" and any(".".join(parts[i:]) in idx for i in range(len(parts) - 1))
                seen[norm_key(dom)] = dict(domain=norm_key(dom), url=p.get("url", ""), category=cat, title=(p.get("title") or "")[:150],
                                 score=sc, status="known" if known else "NEW",
                                 seen=r.get("task", {}).get("time", ""), query=q)
                n += 1; added[cat] += 1
            if len(res) < a.size or not res[-1].get("sort"): break
            after = ",".join(str(x) for x in res[-1]["sort"])
            time.sleep(2)
        save(seen, f, out)  # simpan tiap query, aman jika dihentikan
        print(f"[{i}/{len(jobs)}] [{cat_q}] {q}: {total} hasil, +{n} | total kandidat {len(seen)}", flush=True)
        time.sleep(2)

    rows = save(seen, f, out)
    old = out / "suspicious_new_domains.txt"
    if old.exists(): old.unlink()
    c = {k: sum(r["category"] == k for r in rows) for k in ("judol", "pinjol")}
    print(f"ditambahkan run ini: {added} | total kandidat: {c} -> {f}")

if __name__ == "__main__":
    main()
