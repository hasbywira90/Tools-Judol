"""TAMBANG MEREK & KATA KUNCI dari situs judol yang sudah terverifikasi.

1) Merek  : "VISABET88 : Situs ...", og:site_name, token seperti mami188 / visabet88.
            Merek dipakai hunt.py (pencarian judul urlscan), crt.py (nama domain), dan skor klasifikasi.
            Situs judol satu jaringan memakai merek yang sama di banyak mirror -> merek = kunci mirror baru.
2) Frasa  : 2-3 kata yang sering muncul di judul situs terverifikasi tapi belum jadi kueri.
            Ditulis sebagai USULAN untuk ditinjau manusia (tidak otomatis dipakai).

Usage: python -I mine.py [--from 1_HASIL_SIAP_SUBMIT/detail_verifikasi.csv] [--min 2] [--apply N]
Output: 3_SCRIPT/usulan_merek.txt, 3_SCRIPT/usulan_kata_kunci.txt
--apply N : tambahkan N merek teratas ke seeds.txt bagian [judol].
            Tiap merek = 1 pencarian urlscan di hunt.py (kuota tanpa API key 100/jam), jadi jangan berlebihan.
"""
import sys, csv, re, argparse, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from rules import JUDOL_Q, JUDOL_KW, ID_HINT
from db import load_seeds, SEEDS, utf8_console

HERE = Path(__file__).parent
GENERIC = set(JUDOL_KW) | set(ID_HINT) | {w for q in JUDOL_Q for w in re.findall(r"[a-z0-9]+", q.lower())} | {
    "situs", "link", "login", "daftar", "resmi", "terpercaya", "terbaru", "hari", "ini", "online", "official",
    "alternatif", "game", "games", "home", "beranda", "welcome", "platform", "agen", "bandar", "bet", "slot88",
    "slot777", "slot77", "slot99", "toto4d", "togel4d", "4d", "rtp", "apk", "app", "web", "site", "website",
    "main", "page", "index", "indonesia", "gampang", "menang", "malam", "terbaik", "the", "and", "dan", "di",
    "yang", "dengan", "untuk", "dari", "of", "in", "to", "for", "vip", "pro", "max", "play", "win", "id",
}
STOP = {"dan", "di", "yang", "dengan", "untuk", "dari", "ke", "the", "and", "of", "in", "to", "for", "&", "|", "-",
        "ini", "itu", "atau", "pada", "adalah", "kami", "anda", "via", "x", "a"}
PREFIX = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9 ]{2,24}?)\s*(?:[:|\-–—•»$]|\bx\b)")
ALNUM = re.compile(r"\b([a-z]{3,}[0-9]{2,4}[a-z]{0,3})\b")

def norm_brand(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())

def made_of_generic(s):
    """True kalau s bisa dipotong habis jadi kata umum, mis. slotthailand = slot + thailand."""
    ok = [True] + [False] * len(s)
    for i in range(1, len(s) + 1):
        ok[i] = any(ok[j] and (s[j:i] in GENERIC or s[j:i] in EXTRA_WORDS) for j in range(max(0, i - 12), i))
    return ok[-1]

EXTRA_WORDS = {"thailand", "kamboja", "macau", "hongkong", "sgp", "hk", "sdy", "terbaik", "gacor", "slot", "toto",
               "online", "login", "daftar", "link", "situs", "akses", "resmi", "amp", "jp", "bet", "win", "play"}

def is_generic(b):
    if not (4 <= len(b) <= 20) or b.isdigit() or re.fullmatch(r"(19|20)\d\d", b): return True
    if b in GENERIC: return True
    stem = re.sub(r"\d+$", "", b)
    return stem in GENERIC or len(stem) < 3 or made_of_generic(stem)

def brands_of(r):
    out = set()
    for t in (r.get("title"), r.get("page_title"), r.get("og_title")):
        m = PREFIX.match(t or "")
        if m and len(m.group(1).split()) <= 2: out.add(norm_brand(m.group(1)))
        out |= set(ALNUM.findall((t or "").lower()))
    site = (r.get("og_site") or "").strip()
    if site and len(site.split()) <= 2: out.add(norm_brand(site))
    return {b for b in out if not is_generic(b)}

def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", default="1_HASIL_SIAP_SUBMIT/detail_verifikasi.csv")
    ap.add_argument("--tiers", default="A_verified,B_title_live")
    ap.add_argument("--min", type=int, default=2, help="minimal muncul di N domain berbeda")
    ap.add_argument("--apply", type=int, default=0, help="tambahkan N merek teratas ke seeds.txt")
    a = ap.parse_args()
    tiers = set(a.tiers.split(","))
    with open(a.src, encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("category") == "judol" and r.get("tier") in tiers]
    print(f"tambang dari {len(rows)} situs terverifikasi")

    have = set(load_seeds()["judol"])
    brand_dom = collections.defaultdict(set)
    for r in rows:
        for b in brands_of(r): brand_dom[b].add(r["domain"])
    in_domain = lambda b: sum(b in d.replace("-", "") for d in brand_dom[b])
    brands = sorted(((b, ds) for b, ds in brand_dom.items() if len(ds) >= a.min and b not in have),
                    key=lambda x: (-len(x[1]), -in_domain(x[0]), x[0]))
    with open(HERE / "usulan_merek.txt", "w", encoding="utf-8") as f:
        f.write("# Merek dari situs terverifikasi yang BELUM ada di seeds.txt\n"
                "# jumlah_domain  merek  (berapa domain yg namanya memuat merek)  contoh\n")
        for b, ds in brands:
            f.write(f"{len(ds):5d}  {b:22s} ({in_domain(b)})  {', '.join(sorted(ds)[:3])}\n")

    have_q = {re.sub(r'page\.title:"([^"]+)".*', r"\1", q).lower() for q in JUDOL_Q} | have
    ph_dom = collections.defaultdict(set)
    for r in rows:
        words = re.findall(r"[a-z0-9]+", " ".join(filter(None, (r.get("title"), r.get("page_title")))).lower())
        for n in (2, 3):
            for i in range(len(words) - n + 1):
                g = words[i:i+n]
                if g[0] in STOP or g[-1] in STOP or all(w in GENERIC or w in STOP for w in g): continue
                if any(w.isdigit() and len(w) == 4 for w in g): continue
                ph_dom[" ".join(g)].add(r["domain"])
    phrases = sorted(((p, ds) for p, ds in ph_dom.items() if len(ds) >= max(a.min, 3) and p not in have_q),
                     key=lambda x: -len(x[1]))[:150]
    with open(HERE / "usulan_kata_kunci.txt", "w", encoding="utf-8") as f:
        f.write("# Frasa yang sering muncul di judul situs judol terverifikasi, belum jadi kueri.\n"
                "# TINJAU MANUAL. Yang bagus: salin ke seeds.txt di bawah [judol] (jadi kueri page.title di hunt.py).\n"
                "# Hindari frasa umum yang juga dipakai situs berita/edukasi.\n"
                "# jumlah_domain  frasa\n")
        for p, ds in phrases: f.write(f"{len(ds):5d}  {p}\n")
    print(f"{len(brands)} usulan merek -> {HERE / 'usulan_merek.txt'}")
    print(f"{len(phrases)} usulan frasa -> {HERE / 'usulan_kata_kunci.txt'}")

    if a.apply and brands:
        add = [b for b, _ in brands[:a.apply]]
        lines = SEEDS.read_text(encoding="utf-8").splitlines()
        pos = next((i for i, l in enumerate(lines) if l.strip().lower() == "[pinjol]"), len(lines))
        while pos > 0 and not lines[pos - 1].strip(): pos -= 1
        lines[pos:pos] = ["# --- dari mine.py ---"] + add
        SEEDS.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"+{len(add)} merek ditambahkan ke seeds.txt: {', '.join(add)}")

if __name__ == "__main__":
    main()
