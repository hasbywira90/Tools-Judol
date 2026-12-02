"""Aturan deteksi bersama: query pencarian, kata kunci, klasifikasi, whitelist."""

# ---------------- Query pencarian urlscan ----------------
JUDOL_Q = [f'page.title:"{k}"' for k in [
    "slot gacor", "slot online", "situs judi", "togel", "judi bola", "slot88", "maxwin", "slot zeus",
    "pragmatic play", "rtp slot", "bandar togel", "daftar slot", "situs slot", "agen judi", "slot demo",
    "link alternatif", "gacor hari ini", "slot deposit", "casino online", "sbobet", "live casino",
    "bocoran slot", "slot thailand", "slot gampang menang", "gates of olympus", "sweet bonanza",
    "toto macau", "situs toto", "togel online", "slot dana", "slot pulsa", "scatter hitam",
    "mahjong ways", "bonus new member", "slot777", "judi online", "parlay", "taruhan bola",
]] + ['page.title:"slot gacor" AND page.country:ID', 'page.title:"toto" AND page.title:"togel"']

PINJOL_Q = [f'page.title:"{k}"' for k in [
    "pinjaman online", "pinjol", "pinjaman dana", "pinjaman tanpa jaminan", "dana tunai",
    "pinjaman cepat", "cepat cair", "langsung cair", "pinjaman uang", "aplikasi pinjaman",
    "pinjaman ktp", "pinjaman tanpa bi checking", "kredit tanpa agunan", "pinjaman darurat",
    "dana cepat", "pinjaman mudah", "pinjaman bunga rendah", "pinjol cepat cair", "pinjol legal",
    "pinjaman tanpa ribet", "gadai bpkb", "pinjaman modal usaha", "pinjol tanpa slik",
    "pinjaman 5 menit cair", "limit pinjaman",
]]

# ---------------- Kata kunci ----------------
JUDOL_KW = ["slot", "gacor", "togel", "judi", "judol", "maxwin", "scatter", "jackpot", "bandar",
            "casino", "kasino", "toto", "sbobet", "pragmatic", "zeus", "mahjong", "rtp", "parlay",
            "taruhan", "olympus", "bonanza", "sportsbook", "jp paus", "wd ", "depo"]
JUDOL_STRICT = ["slot", "togel", "judi", "casino", "gacor", "maxwin", "sportsbook", "taruhan",
                "sbobet", "jackpot", "scatter", "bandar", "parlay"]

PINJOL_KW = ["pinjam", "pinjol", "kredit", "dana tunai", "cair", "tenor", "bunga", "limit",
             "tanpa jaminan", "tanpa agunan", "bi checking", "slik", "ktp", "angsuran", "cicilan",
             "dana cepat", "darurat", "gadai", "bpkb", "plafon", "apk"]
PINJOL_STRICT = ["pinjam", "pinjol", "dana tunai", "cair", "tenor", "bunga", "tanpa jaminan",
                 "tanpa agunan", "bi checking", "angsuran", "plafon", "limit pinjaman", "kredit"]

ID_HINT = ["indonesia", "daftar", "login", "resmi", "terpercaya", "link alternatif", "deposit",
           "pulsa", "dana", "gopay", "ovo", "terbaru", "hari ini", "2025", "2026"]

# ---------------- Whitelist (situs resmi / berita / pemerintah) ----------------
# Domain "terlindungi" (pemerintah, kampus, sekolah, desa, ormas). Domainnya sendiri bukan target,
# tapi situs ini sering DIRETAS dan disisipi halaman judol. Sumber tertentu (brave.py, snowball.py)
# boleh memasukkan halaman BER-PATH di domain ini; kuncinya per URL (bukan per domain) dan
# verifikasinya lebih ketat (lihat finalize.py).
WHITE_SUFFIX = (".go.id", ".ac.id", ".sch.id", ".mil.id", ".gov", ".edu", ".or.id",
                ".desa.id", ".ponpes.id")
WHITE_DOMAINS = {
    # pinjol/fintech terdaftar OJK & bank
    "kredivo.com", "kredivo.id", "akulaku.com", "akulaku.co.id", "easycash.id", "adakami.id",
    "rupiahcepat.co.id", "julo.co.id", "danamas.co.id", "modalku.co.id", "investree.id",
    "koinworks.com", "amartha.com", "indodana.id", "homecredit.co.id", "kreditpintar.com",
    "uangme.id", "tunaiku.com", "kredito.id", "finmas.co.id", "danarupiah.id", "spinjam.com",
    "atome.id", "kreditplus.com", "adira.co.id", "fifgroup.co.id", "bfi.co.id", "pegadaian.co.id",
    "bca.co.id", "bri.co.id", "bni.co.id", "bankmandiri.co.id", "cimbniaga.co.id", "btn.co.id",
    "danamon.co.id", "permatabank.com", "ocbc.id", "jenius.com", "dana.id", "ovo.id", "gopay.co.id",
    "shopee.co.id", "tokopedia.com", "bukalapak.com", "traveloka.com", "blibli.com", "lazada.co.id",
    # berita / referensi / platform umum
    "kompas.com", "detik.com", "cnbcindonesia.com", "cnnindonesia.com", "kontan.co.id", "liputan6.com",
    "tribunnews.com", "okezone.com", "tempo.co", "kumparan.com", "idntimes.com", "suara.com",
    "sindonews.com", "antaranews.com", "bisnis.com", "katadata.co.id", "merdeka.com", "viva.co.id",
    "google.com", "youtube.com", "facebook.com", "instagram.com", "twitter.com", "x.com", "tiktok.com",
    "wikipedia.org", "apple.com", "microsoft.com", "linkedin.com", "medium.com", "github.com",
    "urlscan.io", "cloudflare.com",
    # pembiayaan resmi yang tertangkap di pencarian pinjol
    "reksafinance.co.id", "moladinfinance.com", "lenteradana.co.id", "wom.co.id", "mandirifinance.co.id",
    "mtf.co.id", "acc.co.id", "clipan.co.id", "oto.co.id", "mncfinance.com", "megafinance.co.id",
}
# judul yang menandakan situs ANTI judol/pinjol, berita, edukasi, atau luar Indonesia -> bukan target
# (jangan masukkan "blokir": situs judol sering pakai frasa "link anti blokir")
NEGATIVE_TITLE = ["lapor pinjol", "laporkan", "lapor judi", "stop judi", "anti judi", "anti judol",
                  "bahaya", "waspada", "dampak judi", "kecanduan", "cara berhenti", "jerat", "korban",
                  "ditangkap", "polisi", "polda", "polres", "bareskrim", "kominfo", "komdigi",
                  "jauhi", "cegah", "pencegahan", "perangi", "perang melawan", "melawan judi", "sosialisasi",
                  "penyuluhan", "imbauan", "himbauan", "pemberantasan", "razia", "tindak tegas", "ancaman",
                  "menjerat", "rehabilitasi", "sanksi", "hukuman", "pidana", "tersangka", "diblokir",
                  "berantas", "satgas", "edukasi", "berlesen", "kejahatan", "selamatkan",
                  "polri", "kapolsek", "kapolres", "kapolda", "imbau", "perceraian", "malaysia", "singapore", "philippines"]
NEGATIVE_SUFFIX = (".my", ".sg", ".ph", ".com.my", ".com.sg")
# potongan nama domain yang menandakan target luar Indonesia
NEGATIVE_DOMAIN_PART = ("berlesen",)
# platform hosting: blokir subdomain-nya boleh, tapi jangan domain induknya
PLATFORM_ROOTS = {"pages.dev", "workers.dev", "blogspot.com", "github.io", "vercel.app", "netlify.app",
                  "web.app", "firebaseapp.com", "weebly.com", "wixsite.com", "wordpress.com",
                  "launchsoon.app", "glitch.me", "onrender.com", "s3.amazonaws.com"}

# host yang sering ditautkan situs judol tapi BUKAN target (chat, CDN, pemendek link, layanan umum).
# Dicocokkan per akhiran: "cdn.jsdelivr.net" kena "jsdelivr.net".
SKIP_LINK_HOSTS = {
    "wa.me", "whatsapp.com", "api.whatsapp.com", "t.me", "telegram.me", "telegram.org", "line.me", "discord.gg",
    "discord.com", "livechatinc.com", "livechat.com", "lc.chat", "tawk.to", "zopim.com", "zendesk.com", "crisp.chat",
    "tidio.co", "jivosite.com", "smartsupp.com", "jsdelivr.net", "cdnjs.com", "unpkg.com", "googleapis.com",
    "gstatic.com", "googletagmanager.com", "google-analytics.com", "doubleclick.net", "gravatar.com", "w3.org",
    "schema.org", "ogp.me", "wordpress.org", "wp.com", "fontawesome.com", "bootstrapcdn.com", "jquery.com",
    "cloudflareinsights.com", "cloudfront.net", "amazonaws.com", "akamaihd.net", "imgur.com", "postimg.cc",
    "ibb.co", "imgbb.com", "bit.ly", "tinyurl.com", "s.id", "cutt.ly", "rebrand.ly", "linktr.ee", "lynk.id",
    "goo.gl", "shorturl.at", "is.gd", "rb.gy", "pinterest.com", "reddit.com", "threads.net", "snapchat.com",
    "play.google.com", "apps.apple.com", "trustpilot.com", "histats.com", "statcounter.com", "yandex.ru",
    "pagespeed.web.dev", "dmca.com", "begambleaware.org", "gamcare.org.uk", "pgsoft.com", "pragmaticplay.com",
    "habanerosystems.com", "jokergaming.net", "spadegaming.com", "idnplay.com", "w3schools.com",
}

def is_skip_link(host):
    parts = host.lower().rstrip(".").split(".")
    return any(".".join(parts[i:]) in SKIP_LINK_HOSTS for i in range(len(parts) - 1))

def norm_key(dom_or_url):
    """Kunci duplikat sesuai aturan lomba IMPHNEN (bagian Duplikat).
    Dibuang: http/https, www., huruf besar di nama domain, query (?), fragmen (#), / di akhir.
    Path TETAP dihitung dan peka huruf besar-kecil.
      https://www.TokoBudi.id/          -> tokobudi.id
      http://TOKOBUDI.id/?utm=ig#promo  -> tokobudi.id
      tokobudi.id/produk                -> tokobudi.id/produk
      tokobudi.id/Produk/               -> tokobudi.id/Produk
    """
    s = dom_or_url.strip()
    low = s.lower()
    for p in ("https://", "http://"):
        if low.startswith(p): s = s[len(p):]; break
    s = s.split("#")[0].split("?")[0]
    host, _, path = s.partition("/")
    host = host.lower().rstrip(".")
    if host.startswith("www."): host = host[4:]
    path = path.rstrip("/")
    return f"{host}/{path}" if path else host

def host_key(dom_or_url):
    """Nama domain saja (tanpa path), dipakai untuk dedupe kandidat per domain."""
    return norm_key(dom_or_url).split("/")[0]

def submit_url(url_or_dom):
    """Bentuk kunci sebagai link: https://<kunci>/ (tanpa www.). Dipakai bila URL asli tidak diketahui."""
    k = norm_key(url_or_dom)
    return f"https://{k}/" if "/" not in k else f"https://{k}"

def link_of(url_or_dom, keep_path=True):
    """Link yang benar-benar DIKIRIM & dicek: bentuk asli dipertahankan (www., http/https, path apa adanya),
    hanya query & fragmen dibuang. Kunci duplikatnya tetap norm_key(link) (www./skema/slash akhir diabaikan panitia),
    tapi situs yang hanya jalan di www. tetap bisa dibuka panitia."""
    from urllib.parse import urlsplit
    s = url_or_dom.strip()
    if "://" not in s: s = "https://" + s
    p = urlsplit(s)
    scheme = p.scheme.lower() if p.scheme.lower() in ("http", "https") else "https"
    host = (p.hostname or "").rstrip(".")
    path = (p.path or "/") if keep_path else "/"
    return f"{scheme}://{host}{path}"

def toggle_www(link):
    """https://www.a.com/x <-> https://a.com/x"""
    scheme, _, rest = link.partition("://")
    return f"{scheme}://{rest[4:]}" if rest.startswith("www.") else f"{scheme}://www.{rest}"

def has_path(url):
    return "/" in norm_key(url or "")

def is_negative(title):
    t = (title or "").lower()
    return any(k in t for k in NEGATIVE_TITLE)

def is_protected(dom):
    """Domain pemerintah/kampus/sekolah/desa: hanya halaman ber-path yang boleh jadi kandidat."""
    return dom.lower().rstrip(".").endswith(WHITE_SUFFIX)

def is_whitelisted(dom, allow_protected=False):
    """True = buang. allow_protected=True: domain terlindungi (.go.id dll.) tidak dibuang di sini."""
    dom = dom.lower().rstrip(".")
    if dom.endswith(NEGATIVE_SUFFIX) or dom in PLATFORM_ROOTS: return True
    if dom.endswith(WHITE_SUFFIX) and not allow_protected: return True
    if any(x in dom for x in NEGATIVE_DOMAIN_PART): return True
    parts = dom.split(".")
    return any(".".join(parts[i:]) in WHITE_DOMAINS for i in range(len(parts) - 1))

def _score(kw, d, t, u):
    return 2 * sum(k in d for k in kw) + 2 * sum(k in t for k in kw) + sum(k in u for k in kw)

def classify(domain, title, url, seeds=None):
    """-> (kategori, skor)"""
    d, t, u = domain.lower(), title.lower(), url.lower()
    seeds = seeds or {"judol": [], "pinjol": []}
    hint = sum(k in t or k in d for k in ID_HINT)
    j = _score(JUDOL_KW, d, t, u) + hint + 6 * sum(k in d or k in t for k in seeds.get("judol", []))
    p = _score(PINJOL_KW, d, t, u) + hint + 6 * sum(k in d or k in t for k in seeds.get("pinjol", []))
    return ("judol", j) if j >= p else ("pinjol", p)

def body_hits(category, text):
    kw = JUDOL_STRICT if category == "judol" else PINJOL_STRICT
    return sum(k in text for k in kw)
