"""SNOWBALL: buka situs judol yang sudah terverifikasi, ambil link ke domain LAIN di dalamnya.
Situs judol hampir selalu menautkan mirror, "link alternatif", situs saudara satu jaringan, dan
halaman judol yang disisipkan di situs lain. Satu situs bisa menghasilkan belasan kandidat baru.

Usage: python -I snowball.py [out_dir] [--from 1_HASIL_SIAP_SUBMIT/detail_verifikasi.csv]
                             [--tiers A_verified] [--max N] [--ulang]
Sumber yang sudah pernah di-snowball dicatat di out_dir/snowball_sudah.txt dan dilewati
(pakai --ulang untuk mengulang). Kandidat hasilnya WAJIB diverifikasi lagi lewat finalize.py.
Alur berulang: finalize -> snowball -> finalize -> snowball ... (tiap putaran memakai temuan baru).
"""
import sys, csv, argparse
from pathlib import Path
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from rules import classify, is_whitelisted, is_skip_link, host_key, submit_url
from db import Collector, load_seeds, load_blocklist, fetch, out_links, utf8_console

def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="2_DATA_MENTAH")
    ap.add_argument("--shared", default="2_DATA_MENTAH")
    ap.add_argument("--from", dest="src", default="1_HASIL_SIAP_SUBMIT/detail_verifikasi.csv")
    ap.add_argument("--tiers", default="A_verified", help="tier sumber, dipisah koma")
    ap.add_argument("--max", type=int, default=0, help="batasi jumlah situs sumber (0 = semua)")
    ap.add_argument("--threads", type=int, default=20)
    ap.add_argument("--ulang", action="store_true", help="snowball ulang sumber yang sudah pernah")
    a = ap.parse_args()

    tiers = set(a.tiers.split(","))
    with open(a.src, encoding="utf-8") as fh:
        src = [r for r in csv.DictReader(fh) if r.get("category", "judol") == "judol" and r.get("tier") in tiers]
    done_f = Path(a.out) / "snowball_sudah.txt"
    done = set() if a.ulang or not done_f.exists() else set(done_f.read_text(encoding="utf-8").split())
    urls = []
    for r in src:
        u = r.get("submit") or submit_url(r["domain"])
        if u not in done and u not in urls: urls.append(u)
    if a.max: urls = urls[:a.max]
    print(f"snowball dari {len(urls)} situs sumber (lewati {len(done)} yang sudah) ...", flush=True)
    if not urls: return

    col = Collector(a.out, a.shared, load_blocklist())
    seeds = load_seeds()
    found = n_links = 0
    with ThreadPoolExecutor(a.threads) as ex:
        for i, (u, (doc, ok, final)) in enumerate(zip(urls, ex.map(fetch, urls)), 1):
            src_hosts = {host_key(u), host_key(final)}
            for link, text in out_links(doc):
                try: h = (urlparse(link).hostname or "").lower().rstrip(".")
                except ValueError: continue
                if not h or "." not in h or host_key(h) in src_hosts: continue
                n_links += 1
                if is_skip_link(h) or is_whitelisted(h, allow_protected=True): continue
                _, sc = classify(h, text, link, seeds)
                if col.add(h, link, "judol", text, sc, query=f"snowball:{host_key(u)}", source="snowball"):
                    found += 1
            done.add(u)
            if i % 100 == 0 or i == len(urls):
                col.save()
                done_f.parent.mkdir(parents=True, exist_ok=True)
                done_f.write_text("\n".join(sorted(done)) + "\n", encoding="utf-8")
                print(f"[{i}/{len(urls)}] {n_links} link keluar diperiksa, +{found} kandidat baru", flush=True)
    print(f"selesai: +{found} kandidat baru -> {Path(a.out) / 'database_kandidat.csv'}  "
          f"(jalankan finalize.py untuk verifikasi)")

if __name__ == "__main__":
    main()
