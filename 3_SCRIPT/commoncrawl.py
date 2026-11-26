"""COMMON CRAWL: cari halaman judol yang DISISIPKAN di situs .go.id/.ac.id/.sch.id/.desa.id/... yang diretas.
GRATIS, tanpa API key, tanpa kartu kredit (pengganti brave.py).

Common Crawl merayapi miliaran halaman tiap bulan dan membuka daftar URL-nya (CDX index).
Script ini mengunduh daftar SEMUA URL yang terekam untuk *.go.id (dll.), lalu menyaring di komputer
sendiri URL yang path-nya berpola judol: /slot-gacor/, /AGEN-SBOBET-LINK-ALTERNATIF, ...jokerslot.html.
Halaman spam SEO judol hampir selalu memakai kata kunci di URL-nya, jadi pola URL sudah sangat jitu.

Usage: python -I commoncrawl.py [out_dir] [--sites go.id,ac.id] [--crawl CC-MAIN-2026-47] [--maks-per-host 50]
                                [--batas-halaman N] [--threads 3]
- Progres disimpan di out_dir/commoncrawl_sudah.txt; kalau terputus, jalankan ulang -> lanjut.
- .go.id sekitar 280 halaman index (+- 20 menit). Server Common Crawl kadang 502/504: dicoba ulang otomatis.
- --maks-per-host: satu situs yang diretas bisa berisi ratusan halaman judol. Tiap path dihitung entri
  terpisah oleh panitia, tapi ratusan entri dari satu situs berisiko dianggap spam. Default 50.
Semua hasil WAJIB diverifikasi lewat finalize.py (situs harus masih memuat judol saat dicek).
"""
import sys, json, time, re, argparse, collections
from pathlib import Path
from urllib.parse import urlencode, urlparse, unquote
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from rules import classify, is_whitelisted, is_negative, host_key
from db import Collector, load_seeds, load_blocklist, utf8_console

SITES = ["go.id", "ac.id", "sch.id", "desa.id", "or.id", "ponpes.id"]
INDEX = "https://index.commoncrawl.org"
UA = {"User-Agent": "anti-judol-research/0.1 (hackathon; polite, 3 threads)"}
# pola judol di PATH URL (bukan query). Sengaja tidak memakai "bandar"/"judi" polos:
# terlalu banyak bandara, Bandar Lampung, judicial.
URL_RX = re.compile(r"""(?ix)
    slot[-_ ]?(gacor|online|88|777|thailand|dana|pulsa|deposit|demo|server|maxwin|terpercaya|resmi)
  | (^|[^a-z])slot\d{2,4} | gacor | togel | maxwin | situs[-_ ]?(toto|slot|judi|gacor) | toto[-_ ]?(macau|slot|4d|togel)
  | (^|[^a-z])toto\d{2,4}($|[^a-z]) | sbobet | (^|[^a-z])(casino|kasino|kazino) | scatter[-_ ]?hitam | mahjong[-_ ]?ways?
  | gates[-_ ]?of[-_ ]?olympus | sweet[-_ ]?bonanza | pragmatic[-_ ]?play | (rtp[-_ ]?(slot|live|gacor)|bocoran[-_ ]?rtp)
  | judi[-_ ]?(online|bola|slot|togel|casino) | (agen|bandar)[-_ ]?(judi|togel|bola|slot|sbobet|casino|toto)
  | (^|[^a-z])parlay | jokerslot | joker123 | link[-_ ]?alternatif | jackpot | pgsoft | pg[-_ ]soft
  | sabung[-_ ]?ayam | pay4d | (^|[^a-z])jp[-_ ]?paus
""")
SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".css", ".js", ".ico", ".woff", ".woff2", ".pdf",
            ".mp4", ".zip", ".xml", ".json", ".txt")

def get_json_lines(url, retries=5):
    for a in range(retries):
        try:
            with urlopen(Request(url, headers=UA), timeout=180) as r:
                return [json.loads(l) for l in r.read().decode("utf-8", "ignore").splitlines() if l.strip()]
        except HTTPError as e:
            if e.code == 404: return []  # Common Crawl: 404 = tidak ada hasil
            err = e
        except Exception as e:
            err = e
        time.sleep(10 * (a + 1))
    raise err

def latest_crawl():
    with urlopen(Request(f"{INDEX}/collinfo.json", headers=UA), timeout=60) as r:
        return json.load(r)[0]["id"]

def judol_path(url):
    p = urlparse(url)
    path = unquote(p.path or "")
    if not path or path == "/" or path.lower().endswith(SKIP_EXT): return None
    m = URL_RX.search(path)
    return path if m else None

def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="2_DATA_MENTAH")
    ap.add_argument("--shared", default="2_DATA_MENTAH")
    ap.add_argument("--sites", default=",".join(SITES))
    ap.add_argument("--crawl", default="", help="id koleksi, mis. CC-MAIN-2026-47 (default: terbaru)")
    ap.add_argument("--maks-per-host", type=int, default=50)
    ap.add_argument("--batas-halaman", type=int, default=0, help="maks halaman index per situs (0 = semua; untuk uji)")
    ap.add_argument("--threads", type=int, default=3)
    a = ap.parse_args()

    crawl = a.crawl or latest_crawl()
    api = f"{INDEX}/{crawl}-index"
    print(f"Common Crawl {crawl}", flush=True)
    col = Collector(a.out, a.shared, load_blocklist())
    seeds = load_seeds()
    done_f = Path(a.out) / "commoncrawl_sudah.txt"
    done = set(done_f.read_text(encoding="utf-8").split()) if done_f.exists() else set()
    per_host = collections.Counter(r["domain"] for r in col.seen.values() if r.get("source") == "commoncrawl")

    def fetch_page(job):
        site, i = job
        q = {"url": f"*.{site}", "output": "json", "page": str(i), "fl": "url,status,mime,timestamp"}
        try: return job, get_json_lines(f"{api}?{urlencode(q)}")
        except Exception as e: return job, e

    for site in [s.strip().lstrip(".") for s in a.sites.split(",") if s.strip()]:
        try: n = get_json_lines(f"{api}?{urlencode({'url': f'*.{site}', 'output': 'json', 'showNumPages': 'true'})}")[0]["pages"]
        except Exception as e:
            print(f"! {site}: gagal membaca jumlah halaman ({e})", flush=True); continue
        jobs = [(site, i) for i in range(n if not a.batas_halaman else min(n, a.batas_halaman))
                if f"{crawl}|{site}|{i}" not in done]
        print(f"*.{site}: {n} halaman index, {len(jobs)} belum diproses", flush=True)
        added = urls = 0
        with ThreadPoolExecutor(a.threads) as ex:
            for k, ((s, i), res) in enumerate(ex.map(fetch_page, jobs), 1):
                if isinstance(res, Exception):
                    print(f"  ! halaman {i}: {res} (dilewati, jalankan ulang nanti)", flush=True); continue
                urls += len(res)
                for r in res:
                    if str(r.get("status")) != "200" or "html" not in (r.get("mime") or "html"): continue
                    url = r["url"]
                    path = judol_path(url)
                    if not path: continue
                    h = (urlparse(url).hostname or "").lower()
                    if not h or is_whitelisted(h, allow_protected=True): continue
                    if a.maks_per_host and per_host[host_key(h)] >= a.maks_per_host: continue
                    slug = re.sub(r"[-_/.+]+", " ", path).strip()
                    if is_negative(slug): continue  # artikel anti-judi resmi, mis. /jauhi-judi-online
                    _, sc = classify(h, slug, url, seeds)
                    if col.add(h, url, "judol", "", sc, seen=r.get("timestamp", ""),
                               query=f"cc:{crawl}:{slug[:60]}", source="commoncrawl"):
                        per_host[host_key(h)] += 1; added += 1
                done.add(f"{crawl}|{s}|{i}")
                if k % 10 == 0 or k == len(jobs):
                    col.save()
                    done_f.parent.mkdir(parents=True, exist_ok=True)
                    done_f.write_text("\n".join(sorted(done)) + "\n", encoding="utf-8")
                    print(f"  [{k}/{len(jobs)}] {urls} URL diperiksa, +{added} kandidat", flush=True)
        col.save()
    top = collections.Counter(r["domain"] for r in col.seen.values() if r.get("source") == "commoncrawl").most_common(10)
    print(f"selesai: +{col.added} kandidat baru. Situs terbanyak: " + ", ".join(f"{h} ({c})" for h, c in top))
    print("jalankan finalize.py untuk verifikasi")

if __name__ == "__main__":
    main()
