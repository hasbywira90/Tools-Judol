"""CERTIFICATE TRANSPARENCY (crt.sh): cari domain BARU dari log sertifikat HTTPS publik.
Setiap kali situs memasang HTTPS, nama domainnya tercatat di log publik. Mirror judol baru
biasanya muncul di sini dalam hitungan jam, sebelum masuk blocklist mana pun -> peluang NEW besar.

Usage: python -I crt.py [out_dir] [--days 14] [--kw gacor,maxwin] [--no-seeds] [--only judol|pinjol]
Kata kunci dicari di NAMA DOMAIN (bukan isi halaman). Default: CT_KW di bawah + merek di seeds.txt.
Banyak domain hasil crt.sh belum punya isi (baru didaftarkan / parkir); finalize.py yang menyaringnya.

Catatan: crt.sh gratis tapi sering lambat/timeout untuk kata kunci yang sangat umum. Kata kunci yang
gagal hanya dilewati; jalankan ulang nanti. Hindari kata pendek seperti "slot" (jutaan hasil).
"""
import sys, json, time, argparse, re, datetime
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
sys.path.insert(0, str(Path(__file__).parent))
from rules import classify, is_whitelisted
from db import Collector, load_seeds, load_blocklist, utf8_console

CT_KW = {
    "judol": ["gacor", "maxwin", "togel", "situstoto", "totomacau", "slotgacor", "slot88", "slot777",
              "judibola", "sbobet", "scatter", "mahjong", "zeus", "olympus", "rtpslot", "bandartogel",
              "agenslot", "linkalternatif", "jackpot", "sabungayam", "pay4d", "toto4d", "parlay"],
    "pinjol": ["pinjol", "pinjamanonline", "danatunai", "danacepat", "gadaibpkb", "cepatcair"],
}
HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")

def query(kw, retries=3):
    url = f"https://crt.sh/?q={quote('%' + kw + '%')}&output=json&exclude=expired"
    req = Request(url, headers={"User-Agent": "anti-judol-ct/0.1"})
    for attempt in range(retries):
        try:
            with urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode("utf-8", "ignore") or "[]")
        except Exception as e:
            err = e
            time.sleep(10 * (attempt + 1))
    raise err

def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="2_DATA_MENTAH")
    ap.add_argument("--shared", default="2_DATA_MENTAH")
    ap.add_argument("--days", type=int, default=14, help="hanya sertifikat yang terbit N hari terakhir")
    ap.add_argument("--kw", default="", help="kata kunci tambahan (judol), dipisah koma")
    ap.add_argument("--no-seeds", action="store_true", help="jangan pakai merek dari seeds.txt")
    ap.add_argument("--only", choices=["judol", "pinjol"])
    ap.add_argument("--min-score", type=int, default=2)
    a = ap.parse_args()

    seeds = load_seeds()
    jobs = []
    for cat in ("judol", "pinjol"):
        if a.only and a.only != cat: continue
        kws = list(CT_KW[cat])
        if cat == "judol": kws += [k.strip().lower() for k in a.kw.split(",") if k.strip()]
        if not a.no_seeds: kws += [s.replace(" ", "") for s in seeds[cat] if len(s.replace(" ", "")) >= 5]
        jobs += [(cat, k) for k in dict.fromkeys(kws)]
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=a.days)).strftime("%Y-%m-%dT%H:%M:%S")
    col = Collector(a.out, a.shared, load_blocklist())

    for i, (cat, kw) in enumerate(jobs, 1):
        try: certs = query(kw)
        except Exception as e:
            print(f"[{i}/{len(jobs)}] ! {kw}: crt.sh gagal ({e}), dilewati", flush=True); continue
        hosts, n = {}, 0
        for c in certs:
            nb = c.get("not_before") or ""
            if nb < cutoff: continue
            for name in (c.get("name_value") or "").split("\n") + [c.get("common_name") or ""]:
                h = name.strip().lower().lstrip("*.").rstrip(".")
                if kw in h.replace("-", "") and HOST_RE.match(h): hosts.setdefault(h, nb)
        for h, nb in hosts.items():
            if is_whitelisted(h) or col.has(h): continue
            c2, sc = classify(h, "", "", seeds)
            if sc < a.min_score: continue
            if col.add(h, f"https://{h}/", cat if c2 == cat else c2, "", sc, seen=nb, query=f"crt:{kw}", source="crt"):
                n += 1
        col.save()
        print(f"[{i}/{len(jobs)}] [{cat}] {kw}: {len(certs)} sertifikat, {len(hosts)} domain {a.days} hari terakhir, "
              f"+{n} | total kandidat {len(col.seen)}", flush=True)
        time.sleep(3)
    print(f"selesai: +{col.added} kandidat baru (jalankan finalize.py untuk verifikasi)")

if __name__ == "__main__":
    main()
