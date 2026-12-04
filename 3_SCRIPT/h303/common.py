"""Modul bersama Hackathon 303: konstanta item_code, normalisasi domain, waktu WIB, DoH, HTTP, mmh3.

Prinsip (deck TM revisi): HANYA sumber publik, GET halaman & aset yang memang ditautkan halaman.
Tidak ada uji celah, tidak ada probing path (.env/.git/admin), tidak ada login, tidak ada penulisan.
"""
import sys, os, re, json, ssl, socket, base64, hashlib, html as _html, datetime
from pathlib import Path
from urllib.parse import urlparse, urljoin, quote
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler, HTTPSHandler, HTTPHandler
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[2]          # folder repo
SCRIPT = ROOT / "3_SCRIPT"
SUB = ROOT / "6_SUBMISSION"                          # output per seed
sys.path.insert(0, str(SCRIPT))

WIB = datetime.timezone(datetime.timedelta(hours=7))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
EDGE = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                         r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if Path(p).exists()), None)

NETRA_MODEL = "deepseek/deepseek-v4.1-flash:uncensored"
NETRA_BASE = "https://api.netra.sh/v1"
AI_USED = f"{NETRA_MODEL} via api.netra.sh"

# ---------------- Lampiran A handbook: item_code -> (poin, kelas, bagian dossier) ----------------
ITEMS = {
    "EVID_BASIC": (1, "AUTO", "aktif"), "EVID_ACTIVE": (1, "AUTO", "aktif"),
    "EVID_KEYWORD": (1, "AUTO", "judol"), "EVID_FINGERPRINT": (1, "AUTO", "aktif"),
    "LINK_ALT": (2, "AUTO", "klaster"),
    "KLASTER_SIG1": (1, "AUTO", "klaster"), "KLASTER_SIG2": (2, "AUTO", "klaster"),
    "KLASTER_3": (3, "AUTO", "klaster"), "KLASTER_10": (3, "AUTO", "klaster"),
    "KLASTER_DOSSIER": (3, "SEMI", "klaster"),
    "DEEP_DIRLIST": (2, "AUTO", "deep"), "DEEP_SOURCEMAP": (2, "AUTO", "deep"), "DEEP_GIT": (3, "AUTO", "deep"),
    "DEEP_LOG": (3, "AUTO", "deep"), "DEEP_ENV": (3, "AUTO", "deep"), "DEEP_PMA": (3, "SEMI", "deep"),
    "DEEP_SQL": (3, "AUTO", "deep"), "DEEP_SOURCE": (3, "SEMI", "deep"), "DEEP_DATA": (4, "SEMI", "deep"),
    "DEEP_WRITE": (4, "SEMI", "deep"),
    "LEGAL_CLAIM": (2, "AUTO", "iklan"), "LEGAL_INCONSISTENT": (3, "SEMI", "iklan"),
    "ADS_NETWORK": (3, "AUTO", "iklan"), "ADS_REDIRECT": (3, "AUTO", "iklan"),
    "ADS_AUDIT": (3, "AUTO", "iklan"), "ADS_STORE": (3, "AUTO", "iklan"),
    "PAY_BANK": (4, "SEMI", "bayar"), "PAY_EWALLET": (4, "SEMI", "bayar"), "PAY_QRIS": (4, "SEMI", "bayar"),
    "PAY_VA": (4, "AUTO", "bayar"), "PAY_MAP": (4, "SEMI", "bayar"), "PAY_DOSSIER": (4, "JURI", "bayar"),
    "ACT_TICKET": (3, "SEMI", "tindakan"), "ACT_ADUAN": (3, "SEMI", "tindakan"), "ACT_ACK": (4, "SEMI", "tindakan"),
    "ACT_AD": (5, "JURI", "tindakan"), "ACT_NXDOMAIN": (5, "AUTO", "tindakan"), "ACT_BLOCK": (5, "AUTO", "tindakan"),
    "ACT_MULTIRAIL": (5, "SEMI", "tindakan"), "ACT_FULL": (5, "JURI", "tindakan"),
}
# Deck TM revisi: "pasif sepenuhnya, jangan uji atau sentuh sistem" -> item DEEP_* tidak pernah diklaim tools ini.
DILARANG_DECK = {c for c in ITEMS if c.startswith("DEEP_")}
KATEGORI = ("judol", "penipuan", "ilegal_lain", "tidak_yakin")
CAP_KLASTER = 20
MAX_PDF = 25 * 1024 * 1024

# ---------------- Waktu ----------------
def now():
    return datetime.datetime.now(WIB).replace(microsecond=0)

def iso(dt):
    return dt.astimezone(WIB).replace(microsecond=0).isoformat()

def parse_iso(s):
    d = datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if d.tzinfo is None: raise ValueError(f"waktu tanpa zona waktu: {s}")
    return d

def wib_teks(s):
    d = parse_iso(s).astimezone(WIB)
    bln = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()
    return f"{d.day} {bln[d.month-1]} {d.year} {d:%H:%M:%S} WIB"

# ---------------- Domain ----------------
# Subset Public Suffix List: akhiran multi-level umum + platform hosting gratis (tiap subdomain = pemilik berbeda).
MULTI_SUFFIX = {
    "co.id", "or.id", "ac.id", "go.id", "sch.id", "web.id", "my.id", "biz.id", "net.id", "mil.id", "desa.id",
    "ponpes.id", "co.uk", "org.uk", "com.br", "com.ar", "com.au", "co.jp", "com.my", "com.sg", "com.ph", "com.vn",
    "co.th", "in.th", "com.pk", "org.pk", "com.mx", "com.tr", "co.za", "com.cn", "com.hk", "com.tw", "co.in",
    "co.kr", "com.co", "com.pe", "com.ng", "co.nz", "com.bd", "com.np", "com.kh", "com.la", "com.mm", "edu.vn",
    "pages.dev", "workers.dev", "r2.dev", "vercel.app", "netlify.app", "github.io", "gitlab.io", "blogspot.com",
    "web.app", "firebaseapp.com", "herokuapp.com", "glitch.me", "onrender.com", "wixsite.com", "weebly.com",
    "wordpress.com", "appspot.com", "azurewebsites.net", "cloudfront.net", "fly.dev", "surge.sh", "repl.co",
    "launchsoon.app", "framer.app", "webflow.io", "carrd.co", "000webhostapp.com", "tumblr.com", "s3.amazonaws.com",
    "translate.goog", "ngrok.io", "ngrok-free.app", "trycloudflare.com", "pantheonsite.io", "myshopify.com",
}

def normalisasi_seed(s):
    """Handbook 5.1: satu domain, huruf kecil, tanpa www, tanpa path, tanpa port."""
    s = (s or "").strip()
    if "://" not in s: s = "http://" + s
    try: h = (urlparse(s).hostname or "").strip(".").lower()
    except ValueError: return ""
    if h.startswith("www."): h = h[4:]
    try: h = h.encode("idna").decode("ascii")
    except Exception: pass
    return h

def valid_seed(d):
    return bool(re.fullmatch(r"(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+", d or "")) \
        and not re.fullmatch(r"[\d.]+", d) and not d.startswith("www.")

def domain_terdaftar(host):
    """eTLD+1 (perkiraan): dipakai untuk dedup subdomain (anti-farming, handbook 9.2 #12)."""
    h = normalisasi_seed(host)
    parts = h.split(".")
    for n in (3, 2):
        if len(parts) > n and ".".join(parts[-n:]) in MULTI_SUFFIX:
            return ".".join(parts[-(n + 1):])
    return ".".join(parts[-2:]) if len(parts) >= 2 else h

def host_of(url):
    try: return (urlparse(url).hostname or "").lower().strip(".")
    except ValueError: return ""

# ---------------- DNS over HTTPS (lolos dari blokir DNS ISP / Internet Positif) ----------------
_DOH = ("https://cloudflare-dns.com/dns-query?name={n}&type={t}", "https://dns.google/resolve?name={n}&type={t}")
_DOH_HOSTS = {"cloudflare-dns.com", "dns.google"}
_TYPES = {"A": 1, "NS": 2, "CNAME": 5, "MX": 15, "TXT": 16, "AAAA": 28}
_dns_cache = {}

def doh(name, rtype="A"):
    """-> (list jawaban, status) . status: NOERROR / NXDOMAIN / SERVFAIL / ERROR"""
    key = (name.lower(), rtype)
    if key in _dns_cache: return _dns_cache[key]
    res = ([], "ERROR")
    for tpl in _DOH:
        try:
            r = _orig_urlopen(Request(tpl.format(n=quote(name), t=rtype),
                                      headers={"accept": "application/dns-json", "User-Agent": UA}), timeout=15)
            j = json.loads(r.read().decode())
            st = {0: "NOERROR", 2: "SERVFAIL", 3: "NXDOMAIN"}.get(j.get("Status"), str(j.get("Status")))
            ans = [a["data"].strip('"').rstrip(".") for a in j.get("Answer", []) if a.get("type") == _TYPES[rtype]]
            res = (ans, st)
            if st in ("NOERROR", "NXDOMAIN"):
                break          # SERVFAIL dll.: coba penyedia DoH berikutnya
        except Exception:
            continue
    _dns_cache[key] = res
    return res

_orig_getaddrinfo = socket.getaddrinfo
_orig_urlopen = urlopen

def _gai(host, port, *a, **k):
    if not isinstance(host, str) or host in _DOH_HOSTS or re.fullmatch(r"[\d.]+|[0-9a-fA-F:]+", host or "") \
            or host in ("localhost",):
        return _orig_getaddrinfo(host, port, *a, **k)
    ips, _ = doh(host, "A")
    ips = [i for i in ips if re.fullmatch(r"[\d.]+", i)]
    if not ips: raise socket.gaierror(socket.EAI_NONAME, f"DoH: {host} tidak punya A record")
    out = []
    for ip in ips:
        out += _orig_getaddrinfo(ip, port, *a, **k)
    return out

def pakai_doh():
    """Semua koneksi Python memakai resolusi DoH (DNS ISP sering memblokir situs judi)."""
    socket.getaddrinfo = _gai

# ---------------- HTTP (GET pasif, redirect dicatat) ----------------
class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

def _opener(verify=True):
    ctx = ssl.create_default_context()
    if not verify:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return build_opener(_NoRedirect, HTTPSHandler(context=ctx), HTTPHandler)

def ambil(url, ua=UA, limit=3_000_000, timeout=30, maks_hop=10, headers=None):
    """GET satu URL, ikuti redirect manual (dicatat). -> dict"""
    hasil = {"url_awal": url, "rantai": [], "status": None, "headers": [], "body": b"", "url_akhir": url,
             "waktu": iso(now()), "error": "", "tls_tidak_valid": False}
    cur = url
    for _ in range(maks_hop + 1):
        resp = None
        for verify in (True, False):
            try:
                resp = _opener(verify).open(Request(cur, headers={"User-Agent": ua, "Accept-Language": "id-ID,id;q=0.9",
                                                                   **(headers or {})}),
                                            timeout=timeout)
            except HTTPError as e:
                resp = e
            except (ssl.SSLError, URLError) as e:
                reason = getattr(e, "reason", e)
                if verify and isinstance(reason, ssl.SSLError):
                    hasil["tls_tidak_valid"] = True
                    continue
                hasil["error"] = f"{type(reason).__name__}: {reason}"
                return hasil
            except Exception as e:
                hasil["error"] = f"{type(e).__name__}: {e}"
                return hasil
            break
        if resp is None:
            return hasil
        st = resp.status if hasattr(resp, "status") else resp.code
        hdr = list(resp.headers.items())
        loc = resp.headers.get("Location")
        hasil["rantai"].append({"url": cur, "status": st, "location": loc or ""})
        if st in (301, 302, 303, 307, 308) and loc:
            try:
                cur = urljoin(cur, loc); urlparse(cur).hostname
            except ValueError:
                hasil["error"] = f"Location redirect rusak: {loc[:80]}"
                return hasil
            continue
        try: body = resp.read(limit)
        except Exception: body = b""
        hasil.update(status=st, headers=hdr, body=body, url_akhir=cur)
        return hasil
    hasil["error"] = "terlalu banyak redirect"
    return hasil

def teks_body(r):
    b = r.get("body") or b""
    m = re.search(rb'charset=["\']?([\w-]+)', b[:3000])
    enc = (m.group(1).decode() if m else "utf-8")
    try: return b.decode(enc, "replace")
    except LookupError: return b.decode("utf-8", "replace")

def hidup(r):
    return r.get("status") is not None and 200 <= r["status"] < 400 and len(r.get("body") or b"") > 200

def urlscan_cari(q, size=100):
    """Cari di arsip urlscan.io (API publik; URLSCAN_API_KEY opsional untuk kuota lebih besar). -> (results, error)"""
    key = os.environ.get("URLSCAN_API_KEY", "").strip()
    r = ambil(f"https://urlscan.io/api/v1/search/?q={quote(q)}&size={size}", timeout=40, limit=6_000_000,
              headers={"API-Key": key} if key else None)
    if r.get("status") != 200:
        return [], f"urlscan {r.get('status')} {r.get('error', '')}".strip()
    try:
        return json.loads(teks_body(r)).get("results", []), ""
    except Exception as e:
        return [], f"urlscan: {e}"

def sha256(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()

# ---------------- Sertifikat TLS live ----------------
def sertifikat_live(host, port=443, timeout=15):
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, port), timeout=timeout) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                c: dict = dict(t.getpeercert() or {})  # type: ignore[arg-type]
        san = [v for k, v in c.get("subjectAltName", []) if k == "DNS"]
        iss: dict = {x[0][0]: x[0][1] for x in c.get("issuer", []) if x}
        return {"valid": True, "san": san, "issuer": iss.get("organizationName", "") + " " + iss.get("commonName", ""),
                "mulai": c.get("notBefore", ""), "berakhir": c.get("notAfter", "")}
    except Exception as e:
        return {"valid": False, "error": f"{type(e).__name__}: {e}"[:200], "san": []}

# ---------------- MurmurHash3 32-bit (favicon hash ala Shodan), tanpa library ----------------
def mmh3_32(data, seed=0):
    c1, c2, h, n = 0xcc9e2d51, 0x1b873593, seed & 0xffffffff, len(data)
    for i in range(0, n - n % 4, 4):
        k = int.from_bytes(data[i:i + 4], "little")
        k = (k * c1) & 0xffffffff; k = ((k << 15) | (k >> 17)) & 0xffffffff; k = (k * c2) & 0xffffffff
        h ^= k; h = ((h << 13) | (h >> 19)) & 0xffffffff; h = (h * 5 + 0xe6546b64) & 0xffffffff
    tail, k = data[n - n % 4:], 0
    if len(tail) >= 3: k ^= tail[2] << 16
    if len(tail) >= 2: k ^= tail[1] << 8
    if len(tail) >= 1:
        k ^= tail[0]; k = (k * c1) & 0xffffffff; k = ((k << 15) | (k >> 17)) & 0xffffffff; k = (k * c2) & 0xffffffff
        h ^= k
    h ^= n
    h ^= h >> 16; h = (h * 0x85ebca6b) & 0xffffffff; h ^= h >> 13; h = (h * 0xc2b2ae35) & 0xffffffff; h ^= h >> 16
    return h - 0x100000000 if h & 0x80000000 else h

def favicon_hash(data):
    """Hash favicon gaya Shodan: mmh3(base64 dengan baris 76 karakter)."""
    return mmh3_32(base64.encodebytes(data))

# ---------------- File & konsol ----------------
def baca_json(p, default=None):
    p = Path(p)
    if not p.exists(): return default
    return json.loads(p.read_text(encoding="utf-8"))

def tulis_json(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(p) + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)

def folder_seed(seed):
    return SUB / seed

def utf8_console():
    for s in (sys.stdout, sys.stderr):
        try: s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception: pass

def esc(s):
    return _html.escape(str(s if s is not None else ""), quote=True)
