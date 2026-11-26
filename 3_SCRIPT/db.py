"""Database kandidat bersama: dipakai hunt.py, snowball.py, crt.py, brave.py.

Satu baris = satu kandidat. Kuncinya:
- domain biasa      -> nama domain (satu kandidat per domain)
- domain terlindungi (.go.id, .ac.id, ...) -> URL lengkap sesuai aturan lomba, karena yang
  disubmit halaman judol yang disisipkan, bukan situsnya.
"""
import csv, sys, re, html as _html
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from rules import host_key, norm_key, is_protected, has_path

FIELDS = ["domain", "url", "category", "title", "score", "status", "seen", "query", "source"]

def cand_key(domain, url=""):
    d = host_key(domain)
    if is_protected(d) and url and host_key(url) == d and has_path(url):
        return norm_key(url)
    return d

def row_key(r):
    return cand_key(r["domain"], r.get("url") or "")

def is_known(dom, idx):
    parts = dom.split(".")
    return any(".".join(parts[i:]) in idx for i in range(len(parts) - 1))

def load_db(f):
    """-> {kunci: baris}"""
    seen = {}
    f = Path(f)
    if not f.exists(): return seen
    with open(f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if not r.get("domain"): continue
            r["domain"] = host_key(r["domain"])
            r["category"] = r.get("category") or "judol"
            r["status"] = r.get("status") or "NEW"
            r["score"] = r.get("score") or "0"
            r["source"] = r.get("source") or "urlscan"
            seen[row_key(r)] = r
    return seen

def load_others(shared, own):
    """Kunci dari semua database_kandidat.csv di bawah `shared`, kecuali milik sendiri."""
    keys, shared, own = set(), Path(shared), Path(own).resolve()
    if not shared.is_dir(): return keys
    for g in shared.rglob("database_kandidat.csv"):
        if g.resolve() != own: keys |= set(load_db(g))
    return keys

def save_db(seen, out):
    """Tulis out/database_kandidat.csv (lengkap) & out/kandidat_belum_diverifikasi.csv (ringkas)."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    rows = sorted(seen.values(), key=lambda x: (x["category"], -int(x["score"] or 0)))
    f = out / "database_kandidat.csv"
    tmp = f.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    tmp.replace(f)
    with open(out / "kandidat_belum_diverifikasi.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["domain", "url", "kategori", "sumber"])
        w.writerows((r["domain"], r["url"], r["category"], r.get("source", "")) for r in rows)
    return rows

SEEDS = Path(__file__).parent / "seeds.txt"

def load_seeds():
    """seeds.txt -> {"judol": [...], "pinjol": [...]} (huruf kecil, domain dipotong ke namanya)."""
    out = {"judol": [], "pinjol": []}
    if not SEEDS.exists(): return out
    cat = "judol"
    for l in SEEDS.read_text(encoding="utf-8").splitlines():
        l = l.strip().lower()
        if not l: continue
        if l.startswith("[") and l.endswith("]"): cat = l[1:-1] if l[1:-1] in out else "judol"; continue
        if l.startswith("#"): continue
        x = l.split(".")[0] if "." in l and " " not in l else l
        if x not in out[cat]: out[cat].append(x)
    return out

def load_blocklist():
    from detect_collect import load
    idx = load()
    if len(idx) < 100000:
        print("!! PERINGATAN: blocklist belum lengkap (folder dns-blocklists / anti-gambling-domains belum di-clone).\n"
              "!! Domain yang sudah dikenal publik tidak bisa ditandai 'known'. Lihat README bagian Persiapan.", flush=True)
        return idx, False
    return idx, True

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
# situs yang diretas sering memakai CLOAKING: konten judol hanya tampil ke Googlebot, pengunjung biasa melihat halaman normal
UA_GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"

def fetch(url, limit=300000, timeout=30, ua=UA):
    # 30 dtk: banyak situs .go.id butuh ~20 dtk untuk merespons; situs mati biasanya gagal cepat di DNS
    """-> (html, hidup?, url akhir setelah redirect)"""
    from urllib.request import Request, urlopen
    try:
        with urlopen(Request(url, headers={"User-Agent": ua}), timeout=timeout) as r:
            return r.read(limit).decode("utf-8", "ignore"), r.status < 400, r.geturl()
    except Exception:
        return "", False, url

_TAG =re.compile(r"<[^>]+>")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r"""([a-z:_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)
_A = re.compile(r"""<a\b[^>]*?href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", re.I | re.S)
_REFRESH = re.compile(r"""(?:url\s*=\s*|location(?:\.href)?\s*=\s*|location\.replace\(\s*)["']?(https?://[^"'\s;>)]+)""", re.I)

def _clean(s):
    return " ".join(_html.unescape(_TAG.sub(" ", s or "")).split())

def page_meta(doc):
    """<title>, meta description, og:title, og:description, og:site_name dari HTML."""
    m = _TITLE.search(doc or "")
    out = {"page_title": _clean(m.group(1))[:200] if m else "", "meta_desc": "", "og_title": "", "og_site": ""}
    for tag in _META.findall(doc or ""):
        a = {k.lower(): (v1 or v2 or v3) for k, v1, v2, v3 in _ATTR.findall(tag)}
        name = (a.get("name") or a.get("property") or "").lower()
        val = _clean(a.get("content"))[:300]
        if name == "description" and not out["meta_desc"]: out["meta_desc"] = val
        elif name == "og:title" and not out["og_title"]: out["og_title"] = val
        elif name == "og:description" and not out["meta_desc"]: out["meta_desc"] = val
        elif name == "og:site_name" and not out["og_site"]: out["og_site"] = val
    return out

def meta_text(m):
    return " ".join(m.get(k, "") for k in ("page_title", "og_title", "og_site", "meta_desc")).lower()

def out_links(doc):
    """[(url absolut, teks anchor)] dari <a href>, meta refresh, dan redirect JS."""
    res = [(u.strip(), _clean(t)[:100]) for u, t in _A.findall(doc or "")]
    res += [(u.strip(), "") for u in _REFRESH.findall(doc or "")]
    return [(u, t) for u, t in res if u.lower().startswith(("http://", "https://"))]

class Collector:
    """Tambah kandidat baru ke database anggota, dengan dedupe ke database sendiri & anggota lain."""
    def __init__(self, out, shared="2_DATA_MENTAH", blocklist=None):
        self.out = Path(out)
        self.seen = load_db(self.out / "database_kandidat.csv")
        self.others = load_others(shared, self.out / "database_kandidat.csv")
        self.idx, full = blocklist or ({}, False)
        self.added = 0
        if self.others: print(f"{len(self.others)} kandidat dari database anggota lain ikut dipakai untuk dedupe", flush=True)
        # status known/NEW diperbarui tiap run, karena blocklist publik terus bertambah
        if full:
            moved = 0
            for r in self.seen.values():
                if r["category"] == "judol" and r["status"] == "NEW" and is_known(r["domain"], self.idx):
                    r["status"] = "known"; moved += 1
            if moved: print(f"{moved} kandidat NEW kini sudah ada di blocklist publik -> known", flush=True)

    def has(self, domain, url=""):
        k = cand_key(domain, url)
        return k in self.seen or k in self.others

    def add(self, domain, url, category, title, score, seen="", query="", source=""):
        d = host_key(domain)
        k = cand_key(d, url)
        if not d or k in self.seen or k in self.others: return False
        if is_protected(d) and "/" not in k: return False  # .go.id dll. hanya halaman ber-path
        known = category == "judol" and is_known(d, self.idx)
        self.seen[k] = dict(domain=d, url=url, category=category, title=(title or "")[:150], score=int(score),
                            status="known" if known else "NEW", seen=seen, query=query, source=source)
        self.added += 1
        return True

    def save(self):
        return save_db(self.seen, self.out)

def add_member_args(ap):
    """Argumen bersama semua pencari: data tiap anggota di <root>/<nama>/ (mis. 2_DATA_MENTAH/hasby/)."""
    ap.add_argument("root", nargs="?", default="2_DATA_MENTAH", help="folder data tim (default 2_DATA_MENTAH)")
    ap.add_argument("--nama", required=True, help="nama anggota tim, data disimpan di 2_DATA_MENTAH/<nama>/")

def member_out(a, quiet=False):
    """Isi a.out (folder data anggota) & a.shared (folder data tim) dari --nama."""
    nama = re.sub(r"[^a-z0-9_-]", "", a.nama.strip().lower().replace(" ", "_"))
    if not nama: sys.exit("--nama tidak boleh kosong (huruf/angka saja)")
    a.out, a.shared = str(Path(a.root) / nama), a.root
    if not quiet: print(f"[{nama}] data disimpan di {a.out}", flush=True)
    return a

def utf8_console():
    """Konsol Windows (cp1252) bisa crash saat mencetak judul berisi emoji."""
    for s in (sys.stdout, sys.stderr):
        try: s.reconfigure(errors="replace")
        except Exception: pass
