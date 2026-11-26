"""BRAVE SEARCH: cari halaman judol yang DISISIPKAN di situs yang diretas (.go.id, .ac.id, .sch.id, .desa.id, ...)
lewat mesin pencari, mis. kueri `site:go.id "slot gacor"`.
Situs pemerintah/kampus yang diretas sering diisi ratusan halaman judol untuk SEO. Domainnya sendiri
bukan target; yang dikumpulkan URL halaman judolnya (kunci per URL, path ikut dihitung).

OPSIONAL & BERBAYAR: sejak Feb 2026 Brave tidak punya paket gratis lagi (kredit $5/bulan +- 1.000 kueri,
wajib kartu kredit & atribusi). Pengganti gratis: commoncrawl.py.
    https://api-dashboard.search.brave.com
    $env:BRAVE_API_KEY="isi-key"     # PowerShell

Usage: python -I brave.py [out_dir] [--sites go.id,ac.id] [--kw "slot gacor,situs toto"] [--pages 2]
                          [--umum] [--freshness pm]
--umum      : juga cari kata kunci TANPA site: (judol di domain mana saja, hasilnya lebih banyak yang known)
--freshness : batasi umur hasil: pd (24 jam), pw (minggu), pm (bulan), py (tahun)
"""
import sys, os, json, time, argparse
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError
sys.path.insert(0, str(Path(__file__).parent))
from rules import classify, is_whitelisted, is_skip_link, is_protected
from db import Collector, load_seeds, load_blocklist, utf8_console, _clean

SITES = ["go.id", "ac.id", "sch.id", "desa.id", "or.id", "ponpes.id"]
BRAVE_KW = ["slot gacor", "situs toto", "togel", "slot88", "maxwin", "link alternatif", "rtp slot",
            "situs judi", "bandar togel", "slot thailand", "toto macau", "scatter hitam"]
API = "https://api.search.brave.com/res/v1/web/search"

def search(q, offset, key, freshness=None):
    params = {"q": q, "count": 20, "offset": offset}
    if freshness: params["freshness"] = freshness
    req = Request(f"{API}?{urlencode(params)}", headers={"Accept": "application/json", "X-Subscription-Token": key})
    for attempt in range(4):
        try:
            with urlopen(req, timeout=30) as r:
                return json.load(r).get("web", {}).get("results", [])
        except HTTPError as e:
            if e.code == 429 and attempt < 3:
                wait = int(e.headers.get("Retry-After") or 5) + 1
                print(f"  (batas Brave, tunggu {wait} dtk)", flush=True); time.sleep(wait); continue
            if e.code in (401, 403): sys.exit("BRAVE_API_KEY ditolak (401/403). Cek key & paket di dashboard Brave.")
            raise

def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="2_DATA_MENTAH")
    ap.add_argument("--shared", default="2_DATA_MENTAH")
    ap.add_argument("--sites", default=",".join(SITES))
    ap.add_argument("--kw", default=",".join(BRAVE_KW))
    ap.add_argument("--pages", type=int, default=2, help="halaman per kueri (20 hasil/halaman, maks 10)")
    ap.add_argument("--umum", action="store_true")
    ap.add_argument("--freshness", choices=["pd", "pw", "pm", "py"])
    ap.add_argument("--min-score", type=int, default=3)
    a = ap.parse_args()
    key = os.environ.get("BRAVE_API_KEY")
    if not key: sys.exit("set dulu BRAVE_API_KEY (lihat keterangan di atas file ini)")

    kws = [k.strip() for k in a.kw.split(",") if k.strip()]
    sites = [s.strip().lstrip(".") for s in a.sites.split(",") if s.strip()]
    queries = [f'site:{s} "{k}"' for s in sites for k in kws] + ([f'"{k}"' for k in kws] if a.umum else [])
    print(f"{len(queries)} kueri x maks {a.pages} halaman (paket gratis Brave: kuota bulanan terbatas, 1 kueri/detik)")
    col = Collector(a.out, a.shared, load_blocklist())
    seeds = load_seeds()

    for i, q in enumerate(queries, 1):
        total = n = 0
        for page in range(min(a.pages, 10)):
            try: res = search(q, page, key, a.freshness)
            except Exception as e:
                print(f"! {q}: {e}", flush=True); break
            total += len(res)
            for r in res:
                url = r.get("url") or ""
                try: h = (urlparse(url).hostname or "").lower().rstrip(".")
                except ValueError: continue
                if not h or is_skip_link(h) or is_whitelisted(h, allow_protected=True): continue
                title, desc = _clean(r.get("title")), _clean(r.get("description"))
                _, sc = classify(h, f"{title} {desc}", url, seeds)
                if sc < a.min_score: continue
                if col.add(h, url, "judol", title, sc, seen=r.get("page_age") or r.get("age") or "",
                           query=f"brave:{q}", source="brave-gov" if is_protected(h) else "brave"):
                    n += 1
            time.sleep(1.1)
            if len(res) < 20: break
        col.save()
        print(f"[{i}/{len(queries)}] {q}: {total} hasil, +{n} | total kandidat {len(col.seen)}", flush=True)
    print(f"selesai: +{col.added} kandidat baru (jalankan finalize.py untuk verifikasi)")

if __name__ == "__main__":
    main()
