"""Kumpulkan bukti PASIF untuk satu seed domain -> 6_SUBMISSION/<seed>/bukti.json (+ raw/, ss/, manual.json).

Usage: python -I -u 3_SCRIPT/h303/bukti.py <domain atau url> [--tanpa-layar] [--arsip] [--maks-mirror 25] [--tunggu 10]

Yang dikerjakan (semua dari sumber publik, sesuai deck TM revisi: "pasif, jangan uji atau sentuh sistem"):
  1. GET halaman utama (redirect dicatat), simpan respons mentah + header         -> EVID_BASIC/ACTIVE
  2. DNS via DoH, ASN (Team Cymru), RDAP/WHOIS, sertifikat TLS live + crt.sh SAN    -> EVID_ACTIVE/FINGERPRINT, klaster
  3. Elemen judol (kutipan persis dari respons mentah), pelacak, jaringan iklan,    -> EVID_KEYWORD, ADS_*, LEGAL_CLAIM
     klaim legal, metode bayar yang tercantum, link APK/Play Store
  4. Halaman link alternatif + mirror yang DITAUTKAN situs: favicon mmh3, pelacak,  -> LINK_ALT, KLASTER_*
     NS/IP, pola nama  -> sinyal klaster per kelas (kuat/lemah)
  5. Arsip publik: urlscan (cari), Wayback (cek); --arsip = kirim scan/simpan baru (keluar ke layanan publik)
  6. Screenshot jendela Edge asli (bar URL terlihat) halaman utama & link alternatif
  7. AI Netra (kalau NETRA_API_KEY ada): saran kategori, ekstraksi pembayaran, nama klaster, draf ringkasan

TIDAK dilakukan: probing /.env /.git /admin, login/daftar akun, submit form, scan port, apa pun yang mengubah sistem.
"""
import sys, re, json, argparse, socket, html as _html
from pathlib import Path
from urllib.parse import urlparse, urljoin, quote, parse_qs
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from common import (ROOT, SUB, UA, now, iso, normalisasi_seed, valid_seed, domain_terdaftar, host_of, doh, pakai_doh,
                    ambil, teks_body, hidup, sha256, sertifikat_live, favicon_hash, baca_json, tulis_json, folder_seed,
                    utf8_console)

VERSI = (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else "?"

# ---------------- Pola ----------------
ELEMEN = {
    "kata_kunci": r"slot\s*gacor|situs\s*(?:judi|slot|toto|togel)|judi\s*(?:online|bola|slot)|maxwin|scatter|"
                  r"bandar\s*(?:togel|judi|bola|slot)|agen\s*(?:judi|slot|togel)|sbobet|casino|kasino|sportsbook|togel",
    "rtp": r"\bRTP\b[^<]{0,40}?\d{2}(?:[.,]\d+)?\s*%|\bRTP\s*(?:live|slot)\b|bocoran\s*rtp",
    "deposit_wd": r"\bdeposit\b|\bwithdraw\b|\bWD\b|\bdepo\b|min(?:imal)?\.?\s*(?:depo|deposit|wd)",
    "bonus": r"bonus\s*(?:new\s*member|deposit|harian|mingguan|\d+\s*%)|cashback|rollingan|freebet|free\s*spin",
    "pasaran": r"\b(?:singapore|sgp|hongkong|hk\s*pools|sydney|sdy|toto\s*macau|cambodia|taiwan|pcso|china\s*pools|japan\s*pools)\b",
    "provider": r"pragmatic\s*play|pg\s*soft|habanero|spadegaming|joker\s*gaming|microgaming|idn\s*(?:slot|live|poker)|"
                r"playtech|live22|nolimit\s*city|\bjili\b",
}
PELACAK = {
    "Google Analytics 4": r"(?:gtag/js\?id=|['\"]config['\"]\s*,\s*['\"])(G-[A-Z0-9]{6,12})",
    "Universal Analytics": r"\b(UA-\d{4,10}-\d{1,4})\b",
    "Google Tag Manager": r"\b(GTM-[A-Z0-9]{4,9})\b",
    "Google Ads": r"\b(AW-\d{8,12})\b",
    "Google AdSense": r"\b(ca-pub-\d{10,20})\b",
    "Meta Pixel": r"fbq\(\s*['\"]init['\"]\s*,\s*['\"](\d{10,20})",
    "TikTok Pixel": r"ttq\.load\(\s*['\"]([A-Z0-9]{15,25})",
    "Yandex Metrica": r"ym\(\s*(\d{6,10})\s*,\s*['\"]init",
    "Histats": r"Histats\.start['\"]\s*,\s*['\"]\d+,(\d{5,9}),",
    "StatCounter": r"sc_project\s*=\s*(\d{5,9})",
    "LiveChat": r"__lc\.license\s*=\s*(\d{6,10})",
    "Tawk.to": r"embed\.tawk\.to/([a-f0-9]{24})",
    "Microsoft Clarity": r"clarity\.ms/tag/([a-z0-9]{8,12})",
    "Cloudflare Web Analytics": r"data-cf-beacon=['\"][^'\"]*?token[^a-f0-9]{1,20}([a-f0-9]{32})",
}
JARINGAN_IKLAN = {
    "Google AdSense": r"pagead2\.googlesyndication\.com|adsbygoogle", "Google Ads": r"googleads\.g\.doubleclick\.net",
    "Adsterra": r"adsterra|highperformanceformat\.com|profitableratecpm|effectiveratecpm",
    "PropellerAds": r"propellerads|onclckmn|propu\.sh", "PopAds": r"popads\.net", "Clickadu": r"clickadu",
    "ExoClick": r"exoclick|magsrv\.com", "A-Ads": r"a-ads\.com", "Adcash": r"adcash",
    "Meta Ads (Pixel)": r"connect\.facebook\.net/[^\"']*fbevents",
}
LEGAL = {
    # hanya klaim lisensi yang menyebut lembaga/pernyataan, bukan sekadar label menu "Lisensi"
    "lisensi": r"PAGCOR|Cura[cç]ao|Gaming\s*Curacao|Malta\s*Gaming|First\s*Cagayan|BMM\s*Testlabs|iTech\s*Labs|"
               r"Gaming\s*Labs|\b(?:ber)?lisensi\s+(?:resmi|dari|oleh|internasional)\b|\blicen[sc]ed\s+(?:by|and|under)\b",
    "batas_usia": r"\b(?:18|21)\s*\+|di\s*atas\s*(?:18|21)\s*tahun",
    "syarat_ketentuan": r"syarat\s*(?:&amp;|&|dan)\s*ketentuan|terms\s*(?:&amp;|&|and)\s*conditions",
    "bertanggung_jawab": r"responsible\s*gaming|bermain\s*(?:secara\s*)?bertanggung\s*jawab",
}
METODE = ["BCA", "BRI", "BNI", "Mandiri", "CIMB", "Danamon", "Permata", "BSI", "Jago", "SeaBank", "BTN",
          "DANA", "OVO", "GoPay", "LinkAja", "ShopeePay", "QRIS", "Telkomsel", "XL", "Indosat", "Tri", "Axis"]
CDN_HDR = [("cf-ray", "Cloudflare"), ("x-amz-cf-id", "Amazon CloudFront"), ("x-vercel-id", "Vercel"),
           ("x-nf-request-id", "Netlify"), ("x-sucuri-id", "Sucuri"), ("x-served-by", "Fastly"),
           ("x-akamai-transformed", "Akamai"), ("x-qc-pop", "QUIC.cloud"), ("x-github-request-id", "GitHub Pages")]
TEKNOLOGI = {"WordPress": r"wp-content|wp-includes", "Next.js": r"__NEXT_DATA__|/_next/static", "Nuxt": r"/_nuxt/",
             "Laravel": r"laravel_session|XSRF-TOKEN", "CodeIgniter": r"ci_session", "PHP": r"PHPSESSID|\.php\b",
             "jQuery": r"jquery[.-]", "Bootstrap": r"bootstrap(?:\.min)?\.(?:css|js)", "AMP": r"<html[^>]*\b(?:amp|⚡)\b",
             "Vue": r"vue(?:\.min)?\.js|data-v-[a-f0-9]{8}", "React": r"react(?:-dom)?(?:\.production)?\.min\.js",
             "Blogger": r"blogger\.com|blogspot", "Cloudflare Pages": r"pages\.dev"}
LEWATI_HOST = {"facebook.com", "instagram.com", "twitter.com", "x.com", "t.me", "telegram.me", "telegram.org",
               "wa.me", "whatsapp.com", "youtube.com", "youtu.be", "tiktok.com", "google.com", "googleapis.com",
               "gstatic.com", "livechatinc.com", "lc.chat", "tawk.to", "cloudflare.com", "apple.com", "pinterest.com",
               "linkedin.com", "wikipedia.org", "github.com", "w3.org", "schema.org", "jquery.com", "bootstrapcdn.com",
               "jsdelivr.net", "cdnjs.com", "unpkg.com", "googletagmanager.com", "doubleclick.net", "line.me",
               "discord.gg", "discord.com", "linktr.ee", "play.google.com", "apps.apple.com", "facebook.net",
               "fontawesome.com", "gravatar.com", "wordpress.org", "histats.com", "statcounter.com", "dmca.com",
               "begambleaware.org", "gamcare.org.uk", "pagcor.ph", "livechat.com", "zendesk.com", "crisp.chat",
               "intercom.io", "tidio.com", "jivosite.com", "jivochat.com", "smartsupp.com", "olark.com", "chatra.io",
               "lnk.bio", "heylink.me", "beacons.ai", "msha.ke"}
PENDEK = {"t.ly", "bit.ly", "s.id", "cutt.ly", "tinyurl.com", "rebrand.ly", "shorturl.at", "is.gd", "rb.gy", "ow.ly",
          "v.gd", "tiny.cc", "shorturl.asia", "short.gy", "bitly.ws", "urlz.fr"}
UMUM = {"slot", "gacor", "login", "daftar", "link", "situs", "resmi", "alternatif", "online", "togel", "judi", "casino",
        "official", "terpercaya", "maxwin", "hari", "terbaru", "games", "game", "play", "bet", "www", "amp", "rtp",
        "toto", "vip", "indo", "indonesia", "apk", "mobile", "app", "web", "site", "home", "club", "live", "info"}
ALT_RX = re.compile(r"alternatif|link[\s_-]*alt|linkalt|mirror|anti[\s_-]*blokir|link\s*(?:login|daftar|resmi)|"
                    r"\b(?:masuk|login|daftar)\b", re.I)
KUAT = {"deklarasi", "favicon", "pelacak", "sertifikat"}
LEMAH = {"infra", "pola_nama", "tema"}
CDN_ASN = {"13335", "209242", "16509", "14618", "54113", "20940", "16625", "15169", "396982", "8075"}

# ---------------- Parser HTML ringan ----------------
_SCRIPTLESS = re.compile(r"<(script|style|noscript|template)\b.*?</\1\s*>", re.I | re.S)
_NODE = re.compile(r">([^<>]{2,600})<")
_A = re.compile(r"<a\b([^>]*)>(.*?)</a\s*>", re.I | re.S)
_ATTR = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_LINKTAG = re.compile(r"<link\b[^>]*>", re.I)
_META = re.compile(r"<meta\b[^>]*>", re.I)

def attrs(tag):
    return {k.lower(): _html.unescape(a or b or c) for k, a, b, c in _ATTR.findall(tag)}

def bersih(s):
    return " ".join(_html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())

def nodes(doc):
    """Teks yang terlihat, sebagai potongan mentah (substring persis respons) + versi bersih."""
    d = _SCRIPTLESS.sub(" ", doc)
    out = []
    for raw in _NODE.findall(d):
        b = " ".join(_html.unescape(raw).split())
        if len(b) >= 2: out.append((raw, b))
    return out

def kutipan(raw, rx):
    """Potongan persis dari node mentah di sekitar kecocokan (maks ~160 karakter)."""
    m = re.search(rx, raw, re.I)
    if not m: return None
    a, z = max(0, m.start() - 60), min(len(raw), m.end() + 90)
    while a > 0 and not raw[a - 1].isspace() and m.start() - a < 80: a -= 1
    raw_cut = raw[a:z].strip()
    return {"kutipan": " ".join(_html.unescape(raw_cut).split()), "raw": raw_cut, "cocok": m.group(0)}

def meta(doc):
    m = _TITLE.search(doc)
    out = {"judul": bersih(m.group(1))[:200] if m else "", "deskripsi": "", "og_site": "", "generator": ""}
    for t in _META.findall(doc):
        a = attrs(t)
        n = (a.get("name") or a.get("property") or "").lower()
        v = " ".join((a.get("content") or "").split())[:300]
        if n in ("description", "og:description") and not out["deskripsi"]: out["deskripsi"] = v
        elif n == "og:site_name": out["og_site"] = v
        elif n == "generator": out["generator"] = v
    return out

def anchors(doc, base):
    res = []
    for at, inner in _A.findall(doc):
        a = attrs("<a " + at + ">")
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")): continue
        teks = bersih(inner) or a.get("title", "") or " ".join(re.findall(r'alt=["\']([^"\']+)', inner))
        try:
            url = urljoin(base, href)
            urlparse(url).hostname                       # href rusak (mis. "http://[x") -> ValueError, lewati
        except ValueError:
            continue
        res.append({"url": url, "teks": teks[:120], "rel": a.get("rel", "")})
    return res

def favicon_url(doc, base):
    for t in _LINKTAG.findall(doc):
        a = attrs(t)
        if "icon" in (a.get("rel") or "").lower() and a.get("href"):
            try: return urljoin(base, a["href"])
            except ValueError: break
    return urljoin(base, "/favicon.ico")

# ---------------- Analisis satu halaman ----------------
def analisis(doc):
    ns = nodes(doc)
    elemen = {}
    for kat, rx in ELEMEN.items():
        for raw, b in ns:
            k = kutipan(raw, rx)
            if k and all(k["kutipan"] != x["kutipan"] for x in elemen.get(kat, [])):
                elemen.setdefault(kat, []).append(k)
                if len(elemen[kat]) >= 3: break
    legal = {}
    for kat, rx in LEGAL.items():
        for raw, b in ns:
            k = kutipan(raw, rx)
            if k:
                legal.setdefault(kat, []).append(k)
                if len(legal[kat]) >= 2: break
    pelacak, seen = [], set()
    for jenis, rx in PELACAK.items():
        for m in re.finditer(rx, doc):
            if (jenis, m.group(1)) not in seen:
                seen.add((jenis, m.group(1)))
                pelacak.append({"jenis": jenis, "id": m.group(1)})
    iklan = [{"jaringan": j, "bukti": m.group(0)[:80]} for j, rx in JARINGAN_IKLAN.items()
             for m in [re.search(rx, doc, re.I)] if m]
    vis = " ".join(b for _, b in ns)
    alts = " ".join(re.findall(r'alt=["\']([^"\']{2,60})', doc)) + " " + " ".join(
        re.findall(r'src=["\'][^"\']*?/([\w-]{2,40})\.(?:png|webp|svg|jpe?g|gif)', doc, re.I))
    # teks terlihat: peka huruf besar ("DANA" e-wallet vs "dana" = uang, "Jago" bank vs "jago" = mahir);
    # alt/nama file logo: tidak peka huruf besar, tapi harus kata utuh
    metode = [x for x in METODE if re.search(rf"\b{re.escape(x)}\b", vis)
              or re.search(rf"(?<![a-z]){re.escape(x)}(?![a-z])", alts, re.I)]
    return {"elemen": elemen, "legal": legal, "pelacak": pelacak, "iklan": iklan, "metode_bayar_tercantum": metode,
            "teks": vis}

def kategori_elemen(doc):
    return sorted(k for k, rx in ELEMEN.items() if re.search(rx, _SCRIPTLESS.sub(" ", doc), re.I))

# ---------------- Infrastruktur ----------------
def asn_ip(ip):
    try:
        rev = ".".join(reversed(ip.split(".")))
        txt, _ = doh(f"{rev}.origin.asn.cymru.com", "TXT")
        if not txt: return {"ip": ip}
        asn, prefix, cc = [x.strip() for x in txt[0].split("|")][:3]
        asn = asn.split()[0]
        nm, _ = doh(f"AS{asn}.asn.cymru.com", "TXT")
        nama = nm[0].split("|")[-1].strip() if nm else ""
        return {"ip": ip, "asn": asn, "prefix": prefix, "negara": cc, "nama": nama}
    except Exception as e:
        return {"ip": ip, "error": str(e)[:100]}

def _vcard(ent, field):
    for row in (ent.get("vcardArray") or [None, []])[1]:
        if row and row[0] == field: return row[3] if not isinstance(row[3], list) else " ".join(row[3])
    return ""

def whois43(dom):
    def q(server, s):
        with socket.create_connection((server, 43), timeout=20) as c:
            c.sendall((s + "\r\n").encode())
            buf = b""
            while True:
                x = c.recv(8192)
                if not x: break
                buf += x
        return buf.decode("utf-8", "replace")
    iana = q("whois.iana.org", dom)
    m = re.search(r"refer:\s*(\S+)", iana)
    txt = q(m.group(1), dom) if m else iana
    g = lambda rx: (re.search(rx, txt, re.I | re.M) or [None, ""])[1].strip()
    return {"sumber": f"WHOIS {m.group(1) if m else 'whois.iana.org'}",
            "registrar": g(r"^\s*Registrar(?: Name)?:\s*(.+)$"), "dibuat": g(r"^\s*Creat(?:ion|ed) Date:\s*(.+)$"),
            "diperbarui": g(r"^\s*Updated Date:\s*(.+)$"), "kedaluwarsa": g(r"Expir\w* Date:\s*(.+)$"),
            "abuse_email": g(r"Abuse Contact Email:\s*(.+)$"), "status": g(r"^\s*(?:Domain )?Status:\s*(\S+)")}

def rdap(dom):
    r = ambil(f"https://rdap.org/domain/{dom}", limit=500_000, timeout=30)
    try:
        j = json.loads(teks_body(r))
        out = {"sumber": f"RDAP {r['url_akhir']}", "registrar": "", "abuse_email": "", "status": ", ".join(j.get("status", []))}
        for e in j.get("entities", []):
            if "registrar" in e.get("roles", []):
                out["registrar"] = _vcard(e, "fn")
                for sub in e.get("entities", []):
                    if "abuse" in sub.get("roles", []): out["abuse_email"] = _vcard(sub, "email")
        ev = {x.get("eventAction"): x.get("eventDate") for x in j.get("events", [])}
        out.update(dibuat=ev.get("registration", ""), diperbarui=ev.get("last changed", ""),
                   kedaluwarsa=ev.get("expiration", ""))
        if out["registrar"]: return out
    except Exception:
        pass
    try: return whois43(dom)
    except Exception as e: return {"error": f"RDAP & WHOIS gagal: {e}"[:200]}

def crtsh(dom):
    """SAN dari log Certificate Transparency: crt.sh (sering 502, dicoba ulang), cadangan CertSpotter."""
    import time
    err = ""
    base = f"https://crt.sh/?q={quote(dom)}&output=json"
    for i, u in enumerate([base + "&exclude=expired", base, base + "&exclude=expired"]):
        r = ambil(u, limit=8_000_000, timeout=60)
        try:
            j = json.loads(teks_body(r))
            if not j: raise ValueError("kosong")   # crt.sh kadang membalas [] saat sibuk
            names = sorted({n.strip().lower().lstrip("*.") for x in j for n in str(x.get("name_value", "")).split("\n") if n.strip()})
            lain = sorted({domain_terdaftar(n) for n in names} - {domain_terdaftar(dom)})
            return {"sumber": "crt.sh", "jumlah_sertifikat": len(j), "nama": names[:200], "domain_lain": lain,
                    "terbaru": max((x.get("not_before", "") for x in j), default=""), "url": f"https://crt.sh/?q={dom}"}
        except Exception:
            err = r.get("error") or f"crt.sh status {r.get('status')}"
            time.sleep(4 * (i + 1))
    r = ambil(f"https://api.certspotter.com/v1/issuances?domain={quote(dom)}&include_subdomains=true&expand=dns_names",
              limit=4_000_000, timeout=45)
    try:
        j = json.loads(teks_body(r))
        names = sorted({n.lower().lstrip("*.") for x in j for n in x.get("dns_names", [])})
        lain = sorted({domain_terdaftar(n) for n in names} - {domain_terdaftar(dom)})
        return {"sumber": "CertSpotter", "jumlah_sertifikat": len(j), "nama": names[:200], "domain_lain": lain,
                "terbaru": max((x.get("not_before", "") for x in j), default=""),
                "url": f"https://sslmate.com/certspotter/?domain={dom}"}
    except Exception:
        return {"error": f"{err}; CertSpotter: {r.get('error') or r.get('status')}", "nama": [], "domain_lain": []}

# ---------------- Mirror / klaster ----------------
def token_merek(host):
    lab = domain_terdaftar(host).split(".")[0]
    toks = set(re.split(r"[-_.]", lab)) | {lab}
    toks |= set(re.findall(r"[a-z]{3,}\d{2,4}|[a-z]{4,}", lab))
    return {t for t in toks if len(t) >= 5 and t not in UMUM and not t.isdigit()}

def judul_inti(j, hosts):
    """Judul tanpa nama merek/domain: kata yang mengandung angka atau muncul di label domain dibuang."""
    labels = " ".join(domain_terdaftar(h).split(".")[0] for h in hosts)
    kata = [w for w in re.findall(r"[a-z0-9]+", (j or "").lower())
            if len(w) >= 3 and not re.search(r"\d", w) and w not in labels]
    return " ".join(kata)[:80]

def profil_host(host, deep=False):
    """Profil ringan satu host (mirror): hidup, judul, elemen judol, favicon, pelacak, NS, IP."""
    r = ambil(f"https://{host}/", timeout=25, limit=1_500_000)
    if not hidup(r): r = ambil(f"http://{host}/", timeout=20, limit=1_500_000)
    doc = teks_body(r) if hidup(r) else ""
    p = {"host": host, "domain": domain_terdaftar(host), "hidup": hidup(r), "status": r.get("status"),
         "url_akhir": r.get("url_akhir"), "error": r.get("error", ""), "waktu": r.get("waktu")}
    if doc:
        a = analisis(doc)
        m = meta(doc)
        p.update(judul=m["judul"], og_site=m["og_site"], kw_kategori=sorted(a["elemen"]),
                 pelacak=a["pelacak"], sha256_html=sha256(r["body"]))
        fu = favicon_url(doc, r["url_akhir"])
        fr = ambil(fu, timeout=15, limit=300_000)
        if fr.get("status") == 200 and len(fr["body"]) >= 100 and b"<html" not in fr["body"][:300].lower():
            p["favicon"] = {"url": fu, "mmh3": favicon_hash(fr["body"]), "sha256": sha256(fr["body"]), "ukuran": len(fr["body"])}
        if host_of(r["url_akhir"]) and domain_terdaftar(host_of(r["url_akhir"])) != p["domain"]:
            p["redirect_ke"] = host_of(r["url_akhir"])
    p["ns"] = sorted(doh(p["domain"], "NS")[0])
    p["ip"] = sorted(i for i in doh(host, "A")[0] if re.fullmatch(r"[\d.]+", i))
    return p

def sinyal(seed_prof, m, san_seed, alasan):
    """Kelas sinyal yang sama antara seed dan mirror m."""
    k = {}
    if alasan in ("halaman_alternatif", "anchor_alternatif"):
        k["deklarasi"] = f"ditautkan seed sebagai link {'di halaman link alternatif' if alasan == 'halaman_alternatif' else 'login/daftar/alternatif'}"
    fs, fm = (seed_prof.get("favicon") or {}).get("mmh3"), (m.get("favicon") or {}).get("mmh3")
    if fs is not None and fs == fm: k["favicon"] = f"favicon mmh3 sama ({fs})"
    ids = {x["id"] for x in seed_prof.get("pelacak", [])} & {x["id"] for x in m.get("pelacak", [])}
    if ids: k["pelacak"] = "ID pelacak sama: " + ", ".join(sorted(ids))
    if m["domain"] in san_seed or any(h == m["host"] or h.endswith("." + m["domain"]) for h in san_seed):
        k["sertifikat"] = "ada di SAN sertifikat seed"
    inf = []
    if m.get("ns") and m["ns"] == seed_prof.get("ns"): inf.append("NS pair sama")
    ip_s = {x["ip"] for x in seed_prof.get("asn", []) if x.get("asn") not in CDN_ASN}
    if ip_s & set(m.get("ip", [])): inf.append("IP non-CDN sama")
    if inf: k["infra"] = ", ".join(inf)
    tk = token_merek(seed_prof["host"]) & token_merek(m["host"])
    if tk: k["pola_nama"] = "token nama sama: " + ", ".join(sorted(tk))
    hosts = [seed_prof["host"], m["host"]]
    js, jm = judul_inti(seed_prof.get("judul"), hosts), judul_inti(m.get("judul"), hosts)
    if js and len(js) > 10 and js == jm: k["tema"] = "judul halaman identik (tanpa nama merek/domain)"
    elif seed_prof.get("og_site") and seed_prof.get("og_site") == m.get("og_site"): k["tema"] = f"og:site_name sama ({m['og_site']})"
    return k

def anggota_sah(m, kelas):
    return bool(m.get("hidup") and len(m.get("kw_kategori", [])) >= 2 and len(kelas) >= 2 and (set(kelas) & KUAT))

# ---------------- Arsip ----------------
def arsip(seed, url, kirim=False):
    out = {"urlscan": [], "wayback": None, "dikirim": []}
    r = ambil(f"https://urlscan.io/api/v1/search/?q=domain:{seed}&size=5", timeout=30, limit=2_000_000)
    try:
        for x in json.loads(teks_body(r)).get("results", [])[:5]:
            out["urlscan"].append({"waktu": x.get("task", {}).get("time"), "url": x.get("page", {}).get("url"),
                                   "permalink": f"https://urlscan.io/result/{x.get('_id')}/"})
    except Exception:
        pass
    r = ambil(f"https://archive.org/wayback/available?url={quote(seed)}", timeout=30)
    try:
        s = json.loads(teks_body(r)).get("archived_snapshots", {}).get("closest")
        if s: out["wayback"] = {"url": s.get("url"), "waktu": s.get("timestamp")}
    except Exception:
        pass
    if kirim:
        import os
        from urllib.request import Request, urlopen
        key = os.environ.get("URLSCAN_API_KEY", "").strip()
        if key:
            try:
                rq = Request("https://urlscan.io/api/v1/scan/", method="POST",
                             data=json.dumps({"url": url, "visibility": "public"}).encode(),
                             headers={"API-Key": key, "Content-Type": "application/json"})
                j = json.loads(urlopen(rq, timeout=30).read().decode())
                out["dikirim"].append({"layanan": "urlscan.io", "permalink": j.get("result"), "waktu": iso(now())})
            except Exception as e:
                out["dikirim"].append({"layanan": "urlscan.io", "error": str(e)[:150]})
        w = ambil(f"https://web.archive.org/save/{url}", timeout=120, limit=50_000)
        loc = next((v for k, v in w.get("headers", []) if k.lower() == "content-location"), "")
        perm = ("https://web.archive.org" + loc) if loc else (w["url_akhir"] if "/web/" in w.get("url_akhir", "") else "")
        out["dikirim"].append({"layanan": "web.archive.org", "permalink": perm, "status": w.get("status"),
                               "waktu": iso(now()), "error": w.get("error", "")})
    return out

# ---------------- Manual template ----------------
MANUAL_TEMPLATE = {
    "_petunjuk": ("Isi hanya fakta yang benar-benar kamu lihat/kerjakan. Semua yang diisi di sini akan diverifikasi panitia. "
                  "Screenshot taruh di folder ss/ lalu tulis nama filenya. Waktu format ISO, contoh 2026-12-06T10:15:00+07:00."),
    "kategori": None,
    "submission_id": "",
    "ringkasan": "",
    "ringkasan_ditinjau": False,
    "pembayaran": [
        {"_contoh": True, "metode": "Bank", "penyedia": "BCA", "nomor": "", "atas_nama": "", "url": "", "screenshot": "",
         "diambil": "", "catatan": "Hanya yang terpampang publik di halaman deposit, tanpa login/daftar akun."}],
    "va_prefix": {"prefix": "", "payment_gateway": "", "dasar": "", "screenshot": ""},
    "tindakan": [
        {"_contoh": True, "item_code": "ACT_TICKET", "jalur": "Abuse registrar", "tujuan": "", "ref_id": "",
         "waktu": "", "status": "Terkirim", "screenshot": "", "catatan": "Nomor tiket ditulis PERSIS seperti di sumbernya."}],
    "layar_manual": {"home": "", "link_alt": "", "_catatan": "Opsional: ganti screenshot otomatis dengan buatanmu (bar URL + jam terlihat)."},
    "kecualikan_item": [],
    "kecualikan_anggota_klaster": [],
    "catatan_penutup": "",
}

# ---------------- Utama ----------------
def main():
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("seed")
    ap.add_argument("--tanpa-layar", action="store_true", help="lewati screenshot Edge")
    ap.add_argument("--arsip", action="store_true", help="kirim scan urlscan (perlu URLSCAN_API_KEY) & simpan Wayback")
    ap.add_argument("--maks-mirror", type=int, default=25)
    ap.add_argument("--tunggu", type=int, default=10, help="detik menunggu halaman dimuat sebelum screenshot")
    ap.add_argument("--tanpa-ai", action="store_true")
    a = ap.parse_args()
    pakai_doh()

    seed = normalisasi_seed(a.seed)
    if not valid_seed(seed): sys.exit(f"seed tidak valid: {a.seed!r} -> {seed!r}")
    d = folder_seed(seed)
    (d / "raw").mkdir(parents=True, exist_ok=True)
    (d / "ss").mkdir(exist_ok=True)
    log = lambda *x: print(f"[{seed}]", *x, flush=True)
    catatan = []

    # 1. halaman utama
    log("1/7 mengambil halaman utama ...")
    home = None
    for u in (f"https://{seed}/", f"https://www.{seed}/", f"http://{seed}/"):
        r = ambil(u)
        if hidup(r): home = r; break
    if not home:
        sys.exit(f"[{seed}] situs TIDAK aktif ({r.get('status')} {r.get('error')}). Jangan disubmit "
                 "(handbook 9.1 #6: lapor domain mati = -2 poin).")
    doc = teks_body(home)
    (d / "raw" / "home.html").write_bytes(home["body"])
    hdr_txt = "\n".join(f"{x['status']} {x['url']}" + (f"  -> {x['location']}" if x["location"] else "") for x in home["rantai"])
    hdr_txt += "\n\n" + "\n".join(f"{k}: {v}" for k, v in home["headers"])
    (d / "raw" / "home_headers.txt").write_text(hdr_txt, encoding="utf-8")
    found_at = home["waktu"]
    an = analisis(doc)
    mt = meta(doc)
    hdr = {k.lower(): v for k, v in home["headers"]}
    host_akhir = host_of(home["url_akhir"])
    if domain_terdaftar(host_akhir) != domain_terdaftar(seed):
        catatan.append(f"Halaman utama me-redirect ke domain lain ({host_akhir}). Pertimbangkan domain itu sebagai seed.")

    # 2. infrastruktur
    log("2/7 DNS, ASN, RDAP, sertifikat, crt.sh ...")
    reg = domain_terdaftar(seed)
    dns = {t: doh(seed if t in ("A", "AAAA") else reg, t)[0] for t in ("A", "AAAA", "NS", "MX")}
    dns["status"] = doh(seed, "A")[1]
    asn = [asn_ip(ip) for ip in dns["A"][:3] if re.fullmatch(r"[\d.]+", ip)]
    whois = rdap(reg)
    cert = sertifikat_live(host_akhir or seed)
    crt = crtsh(reg)
    cdn = sorted({n for h, n in CDN_HDR if h in hdr} | ({"Cloudflare"} if "cloudflare" in hdr.get("server", "").lower() else set()))
    tek = sorted(t for t, rx in TEKNOLOGI.items() if re.search(rx, doc + " " + hdr.get("set-cookie", ""), re.I))
    fingerprint = {"server": hdr.get("server", ""), "powered_by": hdr.get("x-powered-by", ""), "cdn": cdn,
                   "generator": mt["generator"], "teknologi": tek,
                   "hosting": ", ".join(sorted({f"AS{x['asn']} {x.get('nama','')}" for x in asn if x.get("asn")})),
                   "registrar": whois.get("registrar", "")}

    # 3. favicon
    fu = favicon_url(doc, home["url_akhir"])
    fr = ambil(fu, timeout=15, limit=300_000)
    favicon = None
    if fr.get("status") == 200 and len(fr["body"]) >= 100 and b"<html" not in fr["body"][:300].lower():
        favicon = {"url": fu, "mmh3": favicon_hash(fr["body"]), "sha256": sha256(fr["body"]), "ukuran": len(fr["body"])}
        (d / "raw" / ("favicon" + (Path(urlparse(fu).path).suffix or ".ico"))).write_bytes(fr["body"])

    # 4. link alternatif & mirror
    log("3/7 link alternatif & mirror ...")
    anc = anchors(doc, home["url_akhir"])
    alt_page, alt_doc, alt_raw = None, "", None
    for x in anc:
        if host_of(x["url"]) in (seed, "www." + seed, host_akhir) and re.search(r"alternatif|link[\s_-]*alt|mirror",
                                                                              x["teks"] + " " + x["url"], re.I):
            r = ambil(x["url"])
            if hidup(r):
                alt_page, alt_doc = r["url_akhir"], teks_body(r)
                alt_raw = "link_alt.html"
                (d / "raw" / alt_raw).write_bytes(r["body"])
                break
    kand = {}
    def tambah(lst, sumber):
        for x in lst:
            h = host_of(x["url"])
            if re.search(r"\.apk(\?|$)", x["url"], re.I) or "play.google.com" in x["url"]:
                continue                                   # link aplikasi dicatat di store, bukan mirror
            if h in PENDEK:                                # URL pendek: ikuti redirect-nya, pakai host tujuan
                rr = ambil(x["url"], limit=100_000, timeout=20)
                tujuan = host_of(rr.get("url_akhir", "")) if rr.get("rantai") else ""
                if not tujuan or tujuan == h: continue
                x = {**x, "url": rr["url_akhir"], "teks": f"{x['teks']} (via {h})"}
                h = tujuan
            if not h or domain_terdaftar(h) == reg or domain_terdaftar(h) in LEWATI_HOST or h in LEWATI_HOST: continue
            if re.fullmatch(r"[\d.]+", h): continue
            alasan = "halaman_alternatif" if sumber == "alt" else ("anchor_alternatif" if ALT_RX.search(x["teks"] + " " + x["url"]) else "link_lain")
            lama = kand.get(domain_terdaftar(h))
            rank = {"halaman_alternatif": 0, "anchor_alternatif": 1, "link_lain": 2}
            if not lama or rank[alasan] < rank[lama["alasan"]]:
                kand[domain_terdaftar(h)] = {"host": h, "url": x["url"], "teks": x["teks"], "alasan": alasan}
    if alt_doc: tambah(anchors(alt_doc, alt_page), "alt")
    tambah(anc, "home")
    store = []
    for x in anc + (anchors(alt_doc, alt_page) if alt_doc else []):
        if "play.google.com/store/apps" in x["url"] or re.search(r"\.apk(\?|$)", x["url"], re.I):
            if any(s["url"] == x["url"] for s in store): continue
            rs = ambil(x["url"], limit=2048, timeout=20)
            ct = next((v for k, v in rs.get("headers", []) if k.lower() == "content-type"), "")
            pkg = (parse_qs(urlparse(x["url"]).query).get("id") or [""])[0]
            store.append({"jenis": "Play Store" if "play.google" in x["url"] else "APK", "url": x["url"], "paket": pkg,
                          "status": rs.get("status"), "content_type": ct, "waktu": rs.get("waktu")})
    urut = sorted(kand.values(), key=lambda k: {"halaman_alternatif": 0, "anchor_alternatif": 1, "link_lain": 2}[k["alasan"]])
    urut = urut[: a.maks_mirror]
    seed_prof = {"host": seed, "domain": reg, "favicon": favicon, "pelacak": an["pelacak"], "ns": sorted(dns["NS"]),
                 "asn": asn, "judul": mt["judul"], "og_site": mt["og_site"]}
    san_seed = set(cert.get("san", [])) | set(crt.get("nama", []))
    log(f"4/7 memprofilkan {len(urut)} kandidat mirror ...")
    with ThreadPoolExecutor(8) as ex:
        profs = list(ex.map(lambda k: profil_host(k["host"]), urut))
    mirror = []
    for k, p in zip(urut, profs):
        p.update(alasan=k["alasan"], teks_link=k["teks"], url_link=k["url"])
        kelas = sinyal(seed_prof, p, san_seed, k["alasan"]) if p["hidup"] else {}
        p["kelas"] = kelas
        p["anggota"] = anggota_sah(p, kelas)
        mirror.append(p)
    # anggota dari SAN sertifikat yang tidak ditautkan (mis. mirror cadangan)
    sudah = {m["domain"] for m in mirror}
    ekstra = [h for h in crt.get("domain_lain", []) if h not in sudah and h not in LEWATI_HOST][:10]
    if ekstra:
        with ThreadPoolExecutor(8) as ex:
            for p in ex.map(profil_host, ekstra):
                p.update(alasan="san_sertifikat", teks_link="", url_link="")
                kelas = sinyal(seed_prof, p, san_seed, "san_sertifikat") if p["hidup"] else {}
                p["kelas"], p["anggota"] = kelas, anggota_sah(p, kelas)
                mirror.append(p)

    # 5. arsip
    log("5/7 arsip publik" + (" (mengirim scan/simpan baru)" if a.arsip else "") + " ...")
    ars = arsip(seed, home["url_akhir"], kirim=a.arsip)

    # 6. screenshot
    layar = []
    if not a.tanpa_layar:
        log("6/7 screenshot Edge (jangan sentuh mouse/keyboard) ...")
        from layar import ambil_layar
        hashes = baca_json(SUB / "_hash_layar.json", {})
        for jenis, url in [("home", home["url_akhir"])] + ([("link_alt", alt_page)] if alt_page else []):
            try:
                info = ambil_layar(url, d / "ss" / f"{jenis}.png", tunggu=a.tunggu)
                info["jenis"] = jenis
                lain = hashes.get(info["sha256"])
                if lain and lain != seed:
                    info["peringatan"].append(f"GAMBAR IDENTIK dengan screenshot seed {lain} (dilarang, 9.1 #3)")
                hashes[info["sha256"]] = seed
                layar.append(info)
                for w in info["peringatan"]: log("   !", w)
            except Exception as e:
                catatan.append(f"screenshot {jenis} gagal: {e}")
        tulis_json(SUB / "_hash_layar.json", hashes)
    else:
        catatan.append("screenshot dilewati (--tanpa-layar); EVID_BASIC butuh screenshot")

    b = {"seed": seed, "domain_terdaftar": reg, "versi_tools": VERSI, "dikumpulkan": iso(now()), "found_at": found_at,
         "home": {"url": home["url_awal"], "url_akhir": home["url_akhir"], "status": home["status"],
                  "rantai": home["rantai"], "headers": home["headers"], "sha256": sha256(home["body"]),
                  "ukuran": len(home["body"]), "waktu": home["waktu"], "tls_tidak_valid": home["tls_tidak_valid"],
                  "file_raw": "raw/home.html", **mt},
         "dns": dns, "asn": asn, "rdap": whois, "sertifikat": cert, "crtsh": crt, "favicon": favicon,
         "fingerprint": fingerprint, "elemen": an["elemen"], "legal": an["legal"], "pelacak": an["pelacak"],
         "iklan": an["iklan"], "metode_bayar_tercantum": an["metode_bayar_tercantum"], "store": store,
         "afiliasi": {"rel_sponsored": len(re.findall(r'rel=["\'][^"\']*sponsored', doc, re.I)),
                      "param_ref": sorted({p for x in anc for p in parse_qs(urlparse(x["url"]).query)
                                           if p.lower() in ("ref", "aff", "affiliate", "clickid", "referral", "reff", "kode")})},
         "link_alt": {"halaman": alt_page, "file_raw": f"raw/{alt_raw}" if alt_raw else None},
         "mirror": mirror, "arsip": ars, "layar": layar, "ai": {}, "catatan": catatan}

    # 7. AI Netra
    import netra
    if a.tanpa_ai or not netra.ada_key():
        msg = "AI Netra dilewati (" + ("--tanpa-ai" if a.tanpa_ai else "NETRA_API_KEY belum diset") + "). WAJIB sebelum submit."
        log("7/7", msg); catatan.append(msg)
    else:
        log("7/7 AI Netra: klasifikasi, ekstraksi pembayaran, nama klaster, ringkasan ...")
        b["ai"]["klasifikasi"] = netra.klasifikasi(seed, mt["judul"], an["teks"])
        b["ai"]["pembayaran"] = netra.ekstrak_pembayaran(seed, an["teks"] + " " + (analisis(alt_doc)["teks"] if alt_doc else ""))
        ang = [m["domain"] for m in mirror if m["anggota"]]
        if len(ang) >= 2:
            b["ai"]["nama_klaster"] = netra.nama_klaster(seed, [seed] + ang, [mt["judul"]] + [m.get("judul", "") for m in mirror if m["anggota"]])
        fakta = {"seed": seed, "judul": mt["judul"], "elemen_judol": {k: [x["kutipan"] for x in v] for k, v in an["elemen"].items()},
                 "metode_bayar_tercantum": an["metode_bayar_tercantum"], "mirror_terverifikasi": ang,
                 "link_alternatif": bool(alt_page), "pelacak": [f"{x['jenis']} {x['id']}" for x in an["pelacak"]],
                 "registrar": whois.get("registrar"), "cdn": cdn, "hosting": fingerprint["hosting"]}
        b["ai"]["ringkasan"] = netra.ringkasan(seed, fakta)

    tulis_json(d / "bukti.json", b)
    if not (d / "manual.json").exists():
        tulis_json(d / "manual.json", MANUAL_TEMPLATE)

    # ringkasan konsol
    from dossier import tentukan_klaim
    kl = tentukan_klaim(b, baca_json(d / "manual.json", {}))
    log("selesai ->", d / "bukti.json")
    log(f"   hidup {home['status']} | elemen judol: {', '.join(sorted(an['elemen'])) or '-'}")
    log(f"   mirror diperiksa {len(mirror)}, anggota klaster sah {sum(m['anggota'] for m in mirror)}")
    log(f"   klaim yang didukung bukti: {', '.join(k['code'] for k in kl) or '-'}")
    for c in catatan: log("   catatan:", c)
    log("lanjut: isi manual.json bila perlu, lalu  python -I 3_SCRIPT/h303/dossier.py", seed)

if __name__ == "__main__":
    main()
