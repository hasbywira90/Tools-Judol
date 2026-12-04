"""Susun dossier PDF + claims.json untuk satu seed (struktur Lampiran D handbook).

Usage: python -I 3_SCRIPT/h303/dossier.py <seed>

Input : 6_SUBMISSION/tim.json (team, contact), 6_SUBMISSION/<seed>/bukti.json (dari bukti.py), manual.json (isian tim)
Output: 6_SUBMISSION/<seed>/dossier.pdf, claims.json, dossier.html

Klaim diputuskan ATURAN DETERMINISTIK di tentukan_klaim() - bukan AI (handbook 4.3 #2). Item hanya diklaim kalau
buktinya ada di dossier. DEEP_* tidak pernah diklaim (deck TM: pasif). evidence_page dihitung dari PDF yang sudah jadi
(teks per halaman dibaca ulang), bukan ditulis tangan - contoh resmi panitia meleset 1 halaman karena itu.
"""
import sys, re, json, shutil, tempfile, subprocess
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import (ITEMS, DILARANG_DECK, KATEGORI, CAP_KLASTER, AI_USED, SUB, EDGE, now, iso, wib_teks, esc,
                    baca_json, tulis_json, folder_seed, normalisasi_seed, utf8_console, domain_terdaftar)

MARK = "Item dibuktikan di halaman ini:"
KUAT = {"deklarasi", "favicon", "pelacak", "sertifikat"}
NAMA_KELAS = {"deklarasi": "deklarasi situs", "favicon": "favicon", "pelacak": "pelacak", "sertifikat": "sertifikat",
              "infra": "infra (lemah)", "pola_nama": "pola nama (lemah)", "tema": "tema (lemah)"}
TINDAKAN = [c for c in ITEMS if c.startswith("ACT_")]
NAMA_ELEMEN = {"kata_kunci": "kata kunci judi", "rtp": "RTP", "deposit_wd": "deposit/withdraw", "bonus": "bonus",
               "pasaran": "pasaran togel", "provider": "provider game"}

def _isi(rows):
    return [r for r in (rows or []) if isinstance(r, dict) and not r.get("_contoh")]

def layar(b, m, jenis):
    """Screenshot yang dipakai: manual (kalau diisi) atau otomatis."""
    man = (m.get("layar_manual") or {}).get(jenis)
    if man:
        return {"file": man, "url": "", "waktu": "", "sumber": "manual (tim)", "jenis": jenis}
    return next((x for x in b.get("layar", []) if x.get("jenis") == jenis), None)

def anggota(b, m):
    kec = {normalisasi_seed(x) for x in m.get("kecualikan_anggota_klaster", [])}
    out, seen = [], set()
    for x in b.get("mirror", []):
        if x.get("anggota") and x["domain"] not in kec and x["domain"] not in seen and x["domain"] != b["domain_terdaftar"]:
            seen.add(x["domain"]); out.append(x)
    return out

def timeline_klaster(b, ang):
    """Entri timeline klaster.py untuk seed + anggota sah saat ini (anggota yang dikecualikan tim ikut dibuang)."""
    kd = b.get("klaster_dossier") or {}
    dom = {b["domain_terdaftar"]} | {x["domain"] for x in ang}
    tl = [e for e in kd.get("timeline", []) if e["domain"] in dom]
    return tl if {e["domain"] for e in tl} == dom else []

def mirror_alt(b):
    return [x for x in b.get("mirror", []) if x.get("hidup") and len(x.get("kw_kategori", [])) >= 2
            and x.get("alasan") in ("halaman_alternatif", "anchor_alternatif")]

def tentukan_klaim(b, m):
    """-> list klaim {code, poin, kelas, bagian, dasar, ref_id?}. Konservatif: ragu = tidak diklaim."""
    K = []
    def add(code, dasar, **kw):
        p, kl, bag = ITEMS[code]
        K.append({"code": code, "poin": p, "kelas": kl, "bagian": bag, "dasar": dasar, **kw})
    h = b["home"]
    home_ss = layar(b, m, "home")
    if h.get("status") and home_ss:
        add("EVID_BASIC", f"HTTP {h['status']} + screenshot ber-waktu + ringkasan")
    perma = [x.get("permalink") for x in b["arsip"].get("dikirim", []) if x.get("permalink")] + \
            [x["permalink"] for x in b["arsip"].get("urlscan", [])] + \
            ([b["arsip"]["wayback"]["url"]] if b["arsip"].get("wayback") else [])
    if h.get("headers") and b["dns"].get("A") and any(x.get("asn") for x in b.get("asn", [])) and perma:
        a0 = next(x for x in b["asn"] if x.get("asn"))
        add("EVID_ACTIVE", f"header + IP {a0['ip']} AS{a0['asn']} + permalink arsip")
    f = b["fingerprint"]
    fp = [x for x in (f.get("registrar"), ", ".join(f.get("cdn", [])), f.get("hosting"),
                      f.get("server") or f.get("generator") or ", ".join(f.get("teknologi", []))) if x]
    if len(fp) >= 3:
        add("EVID_FINGERPRINT", "; ".join(fp)[:90])
    if len(b.get("elemen", {})) >= 3:
        add("EVID_KEYWORD", "elemen: " + ", ".join(NAMA_ELEMEN.get(k, k) for k in sorted(b["elemen"])))
    alt = mirror_alt(b)
    alt_dom = sorted({x["domain"] for x in alt})
    if len(alt_dom) >= 2:
        add("LINK_ALT", f"{len(alt_dom)} mirror aktif ditautkan " + ("halaman link alternatif" if b["link_alt"].get("halaman") else "tombol login/daftar/alternatif"))
    ang = anggota(b, m)
    kelas_u = sorted({k for x in ang for k in x["kelas"]})
    if ang:
        add("KLASTER_SIG2", "kelas: " + ", ".join(NAMA_KELAS[k] for k in kelas_u))
    else:
        satu = [x for x in b.get("mirror", []) if x.get("hidup") and len(x.get("kw_kategori", [])) >= 2 and set(x.get("kelas", {})) & KUAT]
        if satu:
            add("KLASTER_SIG1", "1 sinyal: " + ", ".join(NAMA_KELAS[k] for k in sorted(set(satu[0]["kelas"]) & KUAT)))
    if len(ang) + 1 >= 3:
        add("KLASTER_3", f"{len(ang) + 1} domain, {len(kelas_u)} kelas sinyal, dedup eTLD+1")
    if len(ang) + 1 >= 10:
        add("KLASTER_10", f"{len(ang) + 1} domain terverifikasi")
    kd = timeline_klaster(b, ang)
    if len(ang) + 1 >= 3 and kd and all(e.get("muncul_pertama") and e.get("arsip") for e in kd):
        add("KLASTER_DOSSIER", f"timeline rotasi {len(kd)} domain + peta {len(b['klaster_dossier'].get('peta', []))} hub sinyal + arsip per domain")
    ads = [x for x in b.get("iklan", []) if x["jaringan"] != "Meta Ads (Pixel)"]
    pub = [x["id"] for x in b.get("pelacak", []) if x["jenis"] == "Google AdSense"]
    if ads or pub:
        jar = {x["jaringan"] for x in ads} | ({"AdSense " + pub[0]} if pub else set())
        add("ADS_NETWORK", ", ".join(sorted(jar)))
    jenis_pel = sorted({x["jenis"] for x in b.get("pelacak", [])})
    if len(jenis_pel) >= 2:
        add("ADS_AUDIT", ", ".join(jenis_pel)[:90])
    st = [x for x in b.get("store", []) if x.get("status") == 200]
    if st:
        add("ADS_STORE", "; ".join(f"{x['jenis']} {x.get('paket') or x['url']}" for x in st)[:90])
    lg = b.get("legal", {})
    if "lisensi" in lg or len(lg) >= 2:
        add("LEGAL_CLAIM", ", ".join(sorted(lg)))
    bayar = [r for r in _isi(m.get("pembayaran")) if r.get("nomor") and r.get("screenshot")]
    for code, rx in (("PAY_BANK", r"bank"), ("PAY_EWALLET", r"e-?wallet|dompet"), ("PAY_QRIS", r"qris")):
        rows = [r for r in bayar if re.search(rx, str(r.get("metode", "")), re.I)
                and (code == "PAY_QRIS" or r.get("atas_nama"))]
        if rows:
            add(code, "; ".join(f"{r.get('penyedia','')} {r['nomor']}" + (f" a/n {r['atas_nama']}" if r.get("atas_nama") else "") for r in rows)[:90])
    va = m.get("va_prefix") or {}
    if va.get("prefix") and va.get("screenshot"):
        add("PAY_VA", f"prefix VA {va['prefix']}" + (f" ({va['payment_gateway']})" if va.get("payment_gateway") else ""))
    tind = [t for t in _isi(m.get("tindakan")) if t.get("item_code") in TINDAKAN and t.get("ref_id") and t.get("waktu") and t.get("screenshot")]
    if tind:
        t = max(tind, key=lambda t: ITEMS[t["item_code"]][0])
        add(t["item_code"], f"{t.get('jalur','')} {t.get('tujuan','')}: {t['ref_id']}".strip(), ref_id=t["ref_id"])
    kec = set(m.get("kecualikan_item", [])) | DILARANG_DECK
    K = [k for k in K if k["code"] not in kec]
    if any(k["poin"] == 5 for k in K) and not any(1 <= k["poin"] <= 4 for k in K):
        K = [k for k in K if k["poin"] != 5]
    if not any(k["kelas"] == "AUTO" for k in K):
        K = [k for k in K if k["kelas"] != "JURI"]
    return K

def kategori(b, m):
    if m.get("kategori") in KATEGORI: return m["kategori"], "ditetapkan tim (manual.json)"
    n = len(b.get("elemen", {}))
    if n >= 3: return "judol", f"{n} kelompok elemen judol ditemukan di respons mentah"
    return "tidak_yakin", f"hanya {n} kelompok elemen judol; ditandai ragu (FAQ 13.11)"

def tools_used(b, tim):
    t = ["Python urllib (GET pasif)", "Microsoft Edge", "Cloudflare DoH"]
    if b["rdap"].get("sumber"): t.append(b["rdap"]["sumber"].split()[0] if b["rdap"]["sumber"].startswith("WHOIS") else "rdap.org")
    if not b["crtsh"].get("error"): t.append("crt.sh")
    if any(x.get("asn") for x in b.get("asn", [])): t.append("Team Cymru IP-to-ASN")
    if b["arsip"].get("urlscan") or any(x.get("layanan") == "urlscan.io" for x in b["arsip"].get("dikirim", [])): t.append("urlscan.io")
    if b["arsip"].get("wayback") or any(x.get("layanan") == "web.archive.org" for x in b["arsip"].get("dikirim", [])): t.append("Wayback Machine")
    kd = b.get("klaster_dossier") or {}
    if kd:
        if "urlscan.io" not in t and any((e.get("urlscan") or {}).get("jumlah") for e in kd.get("timeline", [])): t.append("urlscan.io")
        if any((e.get("wayback") or {}).get("pertama") for e in kd.get("timeline", [])): t.append("Wayback CDX")
    return t + [x for x in tim.get("tools_tambahan", []) if x not in t]

def fmt_claims(obj):
    """JSON valid, rapi seperti contoh panitia (satu klaim per baris)."""
    L = ["{"]
    keys = list(obj)
    for i, k in enumerate(keys):
        v, koma = obj[k], "," if i < len(keys) - 1 else ""
        if k == "claims":
            L.append('  "claims": [')
            for j, c in enumerate(v):
                L.append("    " + json.dumps(c, ensure_ascii=False) + ("," if j < len(v) - 1 else ""))
            L.append("  ]" + koma)
        elif isinstance(v, list) and len(json.dumps(v, ensure_ascii=False)) > 70:
            L.append(f'  "{k}": [')
            chunk, rows = [], []
            for s in v:
                chunk.append(json.dumps(s, ensure_ascii=False))
                if len(", ".join(chunk)) > 64: rows.append(chunk); chunk = []
            if chunk: rows.append(chunk)
            for j, r in enumerate(rows):
                L.append("    " + ", ".join(r) + ("," if j < len(rows) - 1 else ""))
            L.append("  ]" + koma)
        else:
            L.append(f'  "{k}": {json.dumps(v, ensure_ascii=False)}{koma}')
    L.append("}")
    s = "\n".join(L)
    assert json.loads(s) == obj
    return s

def susun_claims(b, m, tim, K, hal, kat):
    o = {}
    if m.get("submission_id"): o["submission_id"] = m["submission_id"]
    o.update(team=tim["team"], seed_domain=b["seed"], category_claim=kat, found_at=b["found_at"])
    cl = []
    for k in K:
        c = {"item_code": k["code"], "evidence_page": hal.get(k["code"], 0)}
        if k.get("ref_id"): c["ref_id"] = k["ref_id"]
        cl.append(c)
    o["claims"] = cl
    o["cluster_claim"] = [x["domain"] for x in anggota(b, m)]
    o["tools_used"] = tools_used(b, tim)
    import netra
    o["ai_used"] = [AI_USED] if (netra.jejak(b["seed"]) or any(b.get("ai", {}).values())) else []
    o["contact"] = tim["contact"]
    return o

# ---------------- HTML ----------------
CSS = """
@page { size: A4; margin: 17mm 14mm 17mm 14mm;
  @top-left { content: "%(seed)s  |  Hackathon 303"; font: 8pt Arial, sans-serif; color: #555; }
  @top-right { content: "Tim %(tim)s"; font: 8pt Arial, sans-serif; color: #555; }
  @bottom-left { content: "Dossier disusun %(dibuat)s"; font: 7.5pt Arial, sans-serif; color: #888; }
  @bottom-right { content: "Halaman " counter(page) " / " counter(pages); font: 8pt Arial, sans-serif; color: #555; } }
* { box-sizing: border-box; }
body { font: 9.6pt/1.42 "Segoe UI", Arial, sans-serif; color: #111; margin: 0; }
section { break-before: page; } section.sampul { break-before: auto; }
h1 { font-size: 19pt; margin: 2mm 0 1mm; } h2 { font-size: 12.5pt; border-bottom: 1.5px solid #222; padding-bottom: 1mm; margin: 0 0 2mm; }
h3 { font-size: 10.5pt; margin: 4mm 0 1.5mm; }
.item { background: #eef2f8; border-left: 3px solid #2b5ca8; padding: 1.4mm 2.5mm; font-size: 8.8pt; margin: 0 0 2.5mm; }
.kecil { font-size: 8pt; color: #444; } .muted { color: #666; }
table { border-collapse: collapse; width: 100%%; margin: 1.5mm 0 3mm; font-size: 8.6pt; }
th, td { border-bottom: 1px solid #ccc; padding: 1mm 1.6mm; text-align: left; vertical-align: top; word-break: break-word; }
th { background: #f1f1f1; } table.kv td:first-child { width: 33mm; font-weight: 600; }
pre, code { font: 7.8pt/1.35 Consolas, "Courier New", monospace; } pre { background: #f6f6f6; border: 1px solid #ddd;
  padding: 2mm; white-space: pre-wrap; word-break: break-all; margin: 1.5mm 0 3mm; }
figure { margin: 2mm 0 3mm; break-inside: avoid; } figure img { width: 100%%; max-height: 112mm; object-fit: contain;
  border: 1px solid #999; } figcaption { font-size: 7.8pt; color: #333; margin-top: 1mm; }
.box { border: 1px solid #bbb; background: #fafafa; padding: 2.5mm 3mm; margin: 2mm 0; }
.tot td { font-weight: 700; border-top: 1.5px solid #222; } .warn { color: #8a4b00; }
.rapat table { font-size: 7.4pt; } .rapat th { white-space: nowrap; } .rapat td.tgl { white-space: nowrap; }
.rapat code { font-size: 6.6pt; word-break: break-all; } .rapat td:first-child code { white-space: nowrap; word-break: normal; }
"""

def kv(rows):
    return "<table class='kv'>" + "".join(f"<tr><td>{esc(a)}</td><td>{b}</td></tr>" for a, b in rows if b not in (None, "")) + "</table>"

def tabel(head, rows):
    return ("<table><tr>" + "".join(f"<th>{esc(h)}</th>" for h in head) + "</tr>" +
            "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")

def fig(info, judul, d):
    if not info: return f"<div class='box warn'>Screenshot {esc(judul)} belum ada.</div>"
    f = next((p for p in (d / info["file"], d / "ss" / info["file"], d / "ss" / Path(info["file"]).name) if p.is_file()),
             d / "ss" / Path(info["file"]).name)
    cap = [judul]
    if info.get("url"): cap.append(f"URL: {info['url']}")
    if info.get("waktu"): cap.append(f"diambil {wib_teks(info['waktu'])}")
    if info.get("sha256"): cap.append(f"SHA-256 {info['sha256'][:16]}…")
    cap.append(info.get("sumber", ""))
    rel = f.relative_to(d).as_posix() if f.exists() else ""
    img = f"<img src='{esc(rel)}'>" if rel else "<div class='box warn'>file screenshot tidak ditemukan</div>"
    return f"<figure>{img}<figcaption>{esc(' | '.join(c for c in cap if c))}. Tangkapan jendela browser apa adanya, tidak diedit.</figcaption></figure>"

def marker(K, bagian, hanya=None, kecuali=()):
    codes = [k["code"] for k in K if k["bagian"] == bagian and (hanya is None or k["code"] in hanya) and k["code"] not in kecuali]
    return f"<p class='item'>{MARK} {', '.join(codes)}</p>" if codes else "<p class='item muted'>Tidak ada item yang diklaim dari bagian ini.</p>"

def ringkasan_teks(b, m, kat):
    if m.get("ringkasan"): return m["ringkasan"]
    if (b.get("ai") or {}).get("ringkasan"): return b["ai"]["ringkasan"]
    el = ", ".join(NAMA_ELEMEN.get(k, k) for k in sorted(b.get("elemen", {}))) or "tidak ada"
    ang = len(anggota(b, m))
    return (f"Situs {b['seed']} aktif saat diperiksa (HTTP {b['home']['status']}) dengan judul \"{b['home'].get('judul','')}\". "
            f"Halaman utama memuat elemen judi daring: {el}. "
            + (f"Situs menautkan {ang} domain lain yang berbagi sinyal klaster lintas kelas. " if ang else "")
            + (f"Metode pembayaran yang tercantum: {', '.join(b.get('metode_bayar_tercantum', []))}." if b.get("metode_bayar_tercantum") else ""))

def html_dossier(b, m, tim, K, hal, kat, kat_alasan, d, claims_txt):
    seed, h, dns = b["seed"], b["home"], b["dns"]
    dibuat = wib_teks(iso(now()))
    ang = anggota(b, m)
    pola = sorted({t.strip() for x in ang for t in x["kelas"].get("pola_nama", "").split(":")[-1].split(",")} - {""})
    nama_kl = (b.get("ai") or {}).get("nama_klaster") or ", ".join(pola)
    tot = sum(k["poin"] for k in K)
    import netra
    jejak = netra.jejak(seed)
    S = []

    # ---- 1. sampul
    baris = []
    for k in K:
        baris.append([k["code"], esc(k["dasar"]), k["kelas"], str(k["poin"]), "Hal. " + str(hal.get(k["code"], "?"))])
    tabel_klaim = tabel(["item_code", "Dasar klaim", "Kelas", "Poin", "Bukti"], baris)
    tabel_klaim = tabel_klaim.replace("</table>", "<tr class='tot'><td colspan='3'>Total klaim</td><td>%d</td><td></td></tr>"
                                      "<tr class='tot'><td colspan='3'>Setelah cap %d poin/klaster</td><td>%d</td><td></td></tr></table>"
                                      % (tot, CAP_KLASTER, min(tot, CAP_KLASTER)))
    ewallet = any(re.search(r"wallet", str(r.get("metode", "")), re.I) for r in _isi(m.get("pembayaran")))
    n_ang = len(tim.get("anggota", []))
    teks_tim = "%s (%d anggota)" % (tim["team"], n_ang) if n_ang else tim["team"]
    teks_klaster = "tidak diklaim"
    if ang:
        teks_klaster = (nama_kl + " - " if nama_kl else "") + "%d domain terverifikasi (seed + %d)" % (len(ang) + 1, len(ang))
    klas_data = "Publik. Tanpa NIK, nomor HP pengguna, atau kredensial."
    if ewallet:
        klas_data += " Nomor e-wallet yang tercantum adalah akun deposit yang dipublikasikan situs."
    info = kv([("Submission ID", esc(m.get("submission_id") or "(diberikan dashboard saat submit)")),
               ("Tim", esc(teks_tim)), ("Seed domain", "<code>" + esc(seed) + "</code>"),
               ("Kategori", esc(kat) + " <span class='kecil'>(" + esc(kat_alasan) + ")</span>"),
               ("Waktu temuan", esc(wib_teks(b["found_at"]))), ("Dossier disusun", esc(dibuat)),
               ("Klaster", esc(teks_klaster)), ("Klasifikasi data", esc(klas_data))])
    ringkas = esc(ringkasan_teks(b, m, kat))
    sha16 = h["sha256"][:16]
    waktu_home = esc(wib_teks(h["waktu"]))
    tugas_ai = esc(", ".join(sorted(jejak)) or "belum ada jejak")
    S.append(f"""<section class='sampul'>
<p class='kecil'>HACKATHON 303 | BERANTAS WEB ILEGAL DI INDO</p><h1>Dossier Temuan<br>{esc(seed)}</h1>
{info}<h3>Ringkasan</h3><p>{ringkas}</p><h3>Klaim item dan poin</h3>{tabel_klaim}
<h3>Pernyataan integritas</h3><ul class='kecil'>
<li>Seluruh bukti diambil dari halaman publik dengan permintaan GET biasa dan sumber terbuka (DNS, RDAP/WHOIS, crt.sh, arsip). Tidak ada uji celah, probing path, login, pendaftaran akun, atau perubahan apa pun pada sistem target.</li>
<li>Screenshot adalah tangkapan jendela browser apa adanya (bar URL asli terlihat), tidak diedit; waktu pengambilan dan SHA-256 tercatat pada keterangan.</li>
<li>Kutipan teks disalin persis dari respons HTTP mentah (SHA-256 {sha16}…, diambil {waktu_home}).</li>
<li>DeepSeek Uncensored (Netra) dipakai sebagai alat bantu ({tugas_ai}). Setiap klaim diputuskan aturan tools dan tinjauan tim terhadap bukti mentah, bukan oleh AI.</li></ul>
</section>""")

    # ---- 2. claims.json
    blok = esc(claims_txt)
    S.append(f"""<section><h2>1. Blok klaim terstruktur (claims.json)</h2>
<p>Disalin persis dari <code>claims.json</code> yang dikirim bersama dossier ini.</p><pre>{blok}</pre></section>""")

    # ---- 3. bukti aktif
    hdr_l = []
    for x in h["rantai"]:
        hdr_l.append("%s %s" % (x["status"], x["url"]) + (" -> " + x["location"] if x["location"] else ""))
    pilih = ("date", "server", "content-type", "cf-ray", "x-powered-by", "via", "x-cache", "location", "x-vercel-id", "x-served-by")
    hdr_l += ["%s: %s" % (k, v) for k, v in h["headers"] if k.lower() in pilih]
    hdr = esc("\n".join(hdr_l))
    get_line = esc("$ GET %s   (diambil %s)" % (h["url"], wib_teks(h["waktu"])))
    asn = "<br>".join(esc("%s - AS%s %s (%s)" % (x["ip"], x.get("asn", "?"), x.get("nama", ""), x.get("negara", ""))) for x in b["asn"])
    r, c, f = b["rdap"], b["sertifikat"], b["fingerprint"]
    perma = [(x["layanan"], x["permalink"]) for x in b["arsip"].get("dikirim", []) if x.get("permalink")]
    perma += [("urlscan.io", "%s (%s)" % (x["permalink"], (x.get("waktu") or "")[:16])) for x in b["arsip"].get("urlscan", [])[:2]]
    if b["arsip"].get("wayback"):
        perma.append(("Wayback", b["arsip"]["wayback"]["url"]))
    perma_html = "<br>".join(esc(a) + ": <code>" + esc(u) + "</code>" for a, u in perma) or "<span class='warn'>belum ada</span>"
    cert_txt = ("%s | berlaku %s - %s" % (c.get("issuer", ""), c.get("mulai", ""), c.get("berakhir", ""))) if c.get("valid") else c.get("error", "")
    cdn_txt = ", ".join(f.get("cdn", [])) + (" | " + f["server"] if f.get("server") else "")
    tek_txt = ", ".join(f.get("teknologi", [])) + (" | generator " + f["generator"] if f.get("generator") else "")
    info = kv([("IP (A, via DoH)", esc(", ".join(dns.get("A", [])))), ("ASN", asn), ("NS", esc(", ".join(dns.get("NS", [])))),
               ("Registrar", esc(r.get("registrar") or r.get("error", ""))), ("Abuse registrar", esc(r.get("abuse_email", ""))),
               ("Dibuat / diperbarui", esc("%s / %s" % (r.get("dibuat", ""), r.get("diperbarui", "")))),
               ("Sertifikat TLS", esc(cert_txt)), ("CDN / server", esc(cdn_txt)), ("Teknologi", esc(tek_txt)),
               ("Hosting", esc(f.get("hosting", ""))), ("Permalink arsip", perma_html)])
    mk = marker(K, "aktif")
    ss = fig(layar(b, m, "home"), "Screenshot 01 | halaman utama", d)
    S.append(f"""<section><h2>2. Bukti situs aktif saat diperiksa</h2>{mk}
<pre>{get_line}
{hdr}</pre>{info}{ss}</section>""")

    # ---- 4. elemen judol
    nm = {"kata_kunci": "Kata kunci", "rtp": "RTP", "deposit_wd": "Deposit/WD", "bonus": "Bonus",
          "pasaran": "Pasaran togel", "provider": "Provider game"}
    rows = [[esc(nm.get(k, k)), "<br>".join("&ldquo;" + esc(x["kutipan"]) + "&rdquo;" for x in v)]
            for k, v in sorted(b.get("elemen", {}).items())]
    tbl = tabel(["Elemen", "Kutipan dari respons mentah"], rows) if rows else "<p class='warn'>Tidak ada elemen judol terdeteksi.</p>"
    info = kv([("Judul halaman", esc(h.get("judul", ""))), ("Deskripsi meta", esc(h.get("deskripsi", ""))),
               ("Metode bayar tercantum", esc(", ".join(b.get("metode_bayar_tercantum", []))))])
    url_akhir, sha_full, mk = esc(h["url_akhir"]), h["sha256"], marker(K, "judol")
    S.append(f"""<section><h2>3. Elemen judi daring yang terverifikasi</h2>{mk}
<p class='kecil'>Kutipan berikut adalah potongan persis dari respons HTTP mentah halaman utama (<code>{url_akhir}</code>, SHA-256 <code>{sha_full}</code>).</p>
{tbl}{info}</section>""")

    # ---- 5. klaster
    alt = mirror_alt(b)
    fav_seed = str((b.get("favicon") or {}).get("mmh3", "-"))
    pel_seed = ", ".join(x["id"] for x in b.get("pelacak", [])[:3]) or "-"
    ang_rows = [["<code>" + esc(seed) + "</code>", "seed", esc(fav_seed), esc(pel_seed), "-"]]
    for x in ang:
        sig = "<br>".join("<b>" + esc(NAMA_KELAS[k]) + "</b>: " + esc(v) for k, v in x["kelas"].items())
        ang_rows.append(["<code>" + esc(x["host"]) + "</code>", esc(x["alasan"].replace("_", " ")),
                         esc(str((x.get("favicon") or {}).get("mmh3", "-"))),
                         esc(", ".join(p["id"] for p in x.get("pelacak", [])[:3]) or "-"), sig])
    lain_rows = []
    for x in [x for x in b.get("mirror", []) if x not in ang][:20]:
        stt = "hidup" if x.get("hidup") else "mati (%s)" % (x.get("status") or (x.get("error") or "")[:40])
        lain_rows.append(["<code>" + esc(x["host"]) + "</code>", esc(stt), esc(", ".join(x.get("kw_kategori", [])) or "-"),
                          esc(", ".join(NAMA_KELAS[k] for k in x.get("kelas", {})) or "-")])
    cr = b["crtsh"]
    crt_txt = cr["error"] if cr.get("error") else "%s sertifikat; domain lain di SAN: %s" % (
        cr.get("jumlah_sertifikat", 0), ", ".join(cr.get("domain_lain", [])[:10]) or "-")
    info = kv([("Halaman link alternatif", "<code>" + esc(b["link_alt"].get("halaman") or "-") + "</code>"),
               ("Mirror aktif ditautkan", esc(", ".join(sorted({x["host"] for x in alt})) or "-")),
               ("SAN sertifikat live", esc(", ".join(b["sertifikat"].get("san", [])[:12]))), ("crt.sh", esc(crt_txt))])
    t_ang = tabel(["Domain", "Ditemukan dari", "Favicon mmh3", "Pelacak", "Sinyal bersama seed"], ang_rows)
    t_lain = ("<h3>Kandidat yang tidak dihitung</h3>" + tabel(["Host", "Status", "Elemen judol", "Sinyal"], lain_rows)) if lain_rows else ""
    ss = fig(layar(b, m, "link_alt"), "Screenshot 02 | halaman link alternatif", d) if b["link_alt"].get("halaman") else ""
    n_dom, mk = len(ang) + 1, marker(K, "klaster", kecuali=("KLASTER_DOSSIER",))
    S.append(f"""<section><h2>4. Link alternatif dan klaster operator</h2>{mk}{info}
<h3>Anggota klaster terverifikasi ({n_dom} domain)</h3>
<p class='kecil'>Syarat anggota: situs hidup, memuat ≥2 kelompok elemen judol, dan berbagi ≥2 kelas sinyal dengan seed, minimal satu kelas kuat (deklarasi situs, favicon, pelacak, sertifikat). Subdomain dikelompokkan per domain terdaftar (eTLD+1).</p>
{t_ang}
<p class='kecil'><i>Peringatan metodologis: NS pair, IP, pola nama, dan kemiripan tema adalah sinyal lemah dan tidak dipakai sebagai bukti tunggal. Setiap anggota di atas memiliki minimal satu sinyal kuat.</i></p>
{t_lain}{ss}</section>""")

    # ---- 4b. timeline rotasi & peta jaringan (klaster.py)
    tl = timeline_klaster(b, ang)
    if tl:
        kdo = b["klaster_dossier"]
        tgl = lambda x: esc(str(x)[:10]) if x else "-"
        rentang = lambda a, b: f"<span style='white-space:nowrap'>{tgl(a)}</span> s.d. <span style='white-space:nowrap'>{tgl(b)}</span>"
        t_rows = []
        for e in tl:
            us, wb = e.get("urlscan") or {}, e.get("wayback") or {}
            arsip_l = "<br>".join("<code>" + esc(u) + "</code>" for u in e.get("arsip", [])) or "-"
            t_rows.append(["<code>" + esc(e["domain"]) + "</code>", f"<span style='white-space:nowrap'>{tgl(e.get('registrasi'))}</span>",
                           rentang((us.get("pertama") or {}).get("waktu"), (us.get("terakhir") or {}).get("waktu")),
                           rentang((wb.get("pertama") or {}).get("waktu"), (wb.get("terakhir") or {}).get("waktu")),
                           "aktif" if e.get("hidup_sekarang") else "mati", arsip_l])
        t_tl = tabel(["Domain", "Registrasi", "urlscan (pertama s.d. terakhir)", "Wayback (pertama s.d. terakhir)",
                      "Status", "Arsip"], t_rows)
        hub = kdo.get("peta", [])
        t_hub = tabel(["Sinyal bersama", "Nilai", "Domain"], [[esc(h["jenis"]), "<code>" + esc(h["nilai"]) + "</code>",
                                                            esc(", ".join(h["domain"]))] for h in hub]) if hub else             "<p class='muted'>Tidak ada nilai sinyal yang dipakai bersama lebih dari satu domain.</p>"
        mk2 = marker(K, "klaster", hanya=("KLASTER_DOSSIER",))
        S.append(f"""<section><h2>4b. Timeline rotasi domain dan peta jaringan</h2>{mk2}
<p class='kecil'>Disusun {esc(wib_teks(kdo['dibuat']))} dari sumber publik: {esc(', '.join(kdo.get('sumber', [])))}. Tanggal registrasi tidak tersedia untuk subdomain platform hosting gratis.</p>
<div class='rapat'><h3>Timeline</h3>{t_tl}<h3>Peta jaringan: nilai sinyal yang dipakai bersama</h3>{t_hub}</div></section>""")

    # ---- 6. pembayaran
    bayar = _isi(m.get("pembayaran"))
    va = m.get("va_prefix") or {}
    ai_p = (b.get("ai") or {}).get("pembayaran")
    ai_pay = ai_p.get("instrumen", []) if isinstance(ai_p, dict) else []
    if bayar:
        t_bayar = tabel(["Metode", "Penyedia", "Nomor", "Atas nama", "Catatan"],
                        [[esc(r.get(k, "")) for k in ("metode", "penyedia", "nomor", "atas_nama", "catatan")] for r in bayar])
    else:
        t_bayar = "<p class='muted'>Tidak ada data rekening/e-wallet/QRIS yang terpampang publik tanpa login.</p>"
    va_txt = "%s - %s (%s)" % (va.get("prefix"), va.get("payment_gateway", ""), va.get("dasar", "")) if va.get("prefix") else ""
    info = kv([("Prefix VA", esc(va_txt)), ("Metode tercantum di halaman utama", esc(", ".join(b.get("metode_bayar_tercantum", []))))])
    saran = ""
    if ai_pay:
        s_ai = "; ".join(" ".join(str(x.get(k) or "") for k in ("metode", "penyedia", "nomor")).strip() for x in ai_pay)
        saran = ("<p class='kecil'>Saran ekstraksi AI (Netra) dari teks halaman, sudah dicocokkan ke teks sumber; "
                 "<b>tidak diklaim</b> kecuali dikonfirmasi tim di atas: " + esc(s_ai) + "</p>")
    figs = "".join(fig({"file": r["screenshot"], "url": r.get("url", ""), "waktu": r.get("diambil", ""), "sumber": "tim"},
                       "Screenshot | pembayaran " + str(r.get("penyedia", "")), d) for r in bayar if r.get("screenshot"))
    if va.get("screenshot"):
        figs += fig({"file": va["screenshot"], "sumber": "tim"}, "Screenshot | prefix VA", d)
    mk = marker(K, "bayar")
    S.append(f"""<section><h2>5. Instrumen pembayaran (halaman deposit publik)</h2>{mk}
<p class='kecil'>Hanya data yang terpampang publik. Tim tidak mendaftar akun atau login ke situs target.</p>
{t_bayar}{info}{saran}{figs}</section>""")

    # ---- 7. iklan, pelacak, legal, store
    pel = tabel(["Jenis", "ID"], [[esc(x["jenis"]), "<code>" + esc(x["id"]) + "</code>"] for x in b.get("pelacak", [])]) \
        if b.get("pelacak") else "<p class='muted'>Tidak ada ID pelacak di HTML.</p>"
    ikl = tabel(["Jaringan", "Bukti di HTML"], [[esc(x["jaringan"]), "<code>" + esc(x["bukti"]) + "</code>"] for x in b.get("iklan", [])]) \
        if b.get("iklan") else "<p class='muted'>Tidak ada skrip jaringan iklan terdeteksi.</p>"
    lg_rows = [[esc(k.replace("_", " ")), "<br>".join("&ldquo;" + esc(x["kutipan"]) + "&rdquo;" for x in v)]
               for k, v in sorted(b.get("legal", {}).items())]
    lg = tabel(["Klaim", "Kutipan dari respons mentah"], lg_rows) if lg_rows else "<p class='muted'>Tidak ada klaim legal di halaman utama.</p>"
    st_rows = [[esc(x["jenis"]), "<code>" + esc(x["url"]) + "</code>", esc(x.get("paket", "")),
                esc("%s %s" % (x.get("status"), x.get("content_type", "")))] for x in b.get("store", [])]
    stt = ("<h3>Aplikasi / APK</h3>" + tabel(["Jenis", "URL", "Paket", "Status"], st_rows)) if st_rows else ""
    af = b.get("afiliasi", {})
    info = kv([("Atribut sponsored", esc("%s tautan rel=sponsored" % af.get("rel_sponsored", 0))),
               ("Parameter afiliasi", esc(", ".join(af.get("param_ref", []))))])
    mk = marker(K, "iklan")
    S.append(f"""<section><h2>6. Iklan, pelacak, aplikasi, dan klaim legal</h2>{mk}
<h3>Pelacak</h3>{pel}<h3>Jaringan iklan</h3>{ikl}{info}{stt}<h3>Klaim legal yang tercantum</h3>{lg}</section>""")

    # ---- 8. tindakan
    tind = _isi(m.get("tindakan"))
    if tind:
        t_rows = [[esc(t.get("item_code", "")), esc(t.get("jalur", "")), esc(t.get("tujuan", "")),
                   "<code>" + esc(t.get("ref_id", "")) + "</code>", esc(wib_teks(t["waktu"]) if t.get("waktu") else ""),
                   esc(t.get("status", ""))] for t in tind]
        t_tind = tabel(["Item", "Jalur", "Tujuan", "Ref ID", "Waktu", "Status"], t_rows)
    else:
        t_tind = "<p class='muted'>Belum ada laporan abuse/aduan yang diklaim.</p>"
    tfig = "".join(fig({"file": t["screenshot"], "url": "", "waktu": t.get("waktu", ""), "sumber": "tim"},
                       "Screenshot | bukti %s %s" % (t.get("item_code", ""), t.get("ref_id", "")), d) for t in tind if t.get("screenshot"))
    base = kv([("HTTP", esc("%s pada %s" % (h["status"], wib_teks(h["waktu"])))),
               ("DNS", esc("%s - A record %s" % (dns.get("status"), "ada" if dns.get("A") else "tidak ada"))),
               ("Catatan", "Item poin 5 hanya diklaim bila ada perubahan status yang terbukti dibanding baseline ini.")])
    mk = marker(K, "tindakan")
    S.append(f"""<section><h2>7. Laporan dan tindakan</h2>{mk}{t_tind}
<h3>Status efek pada saat dossier disusun (baseline)</h3>{base}{tfig}</section>""")

    # ---- 9. metode & penutup
    t_ai = tabel(["Tugas", "Jumlah panggilan berhasil"], [[esc(k.replace("_", " ")), str(v)] for k, v in sorted(jejak.items())]) \
        if jejak else "<p class='warn'>Belum ada jejak pemakaian AI untuk seed ini.</p>"
    versi, model = esc(b.get("versi_tools", "?")), esc(AI_USED)
    tambahan = (" " + esc(m["catatan_penutup"])) if m.get("catatan_penutup") else ""
    ttd = esc("%s | %s | %s" % (tim["team"], tim["contact"], dibuat))
    S.append(f"""<section><h2>8. Metode, pemakaian AI, dan pernyataan penutup</h2>
<h3>Metode</h3><p>Seed diperiksa dengan tools tim (Tools-Judol v{versi}): GET halaman utama dan halaman yang ditautkan situs, resolusi DNS lewat DoH, RDAP/WHOIS, ASN (Team Cymru), sertifikat TLS live dan crt.sh, hash favicon mmh3, ekstraksi ID pelacak dari HTML, dan screenshot jendela Microsoft Edge. Klaster dibentuk dari mirror yang ditautkan situs, SAN sertifikat, dan pivot arsip publik (urlscan: favicon/judul sama; data kandidat tim), lalu tiap kandidat diprofilkan ulang dan hanya dihitung bila berbagi ≥2 kelas sinyal termasuk minimal satu kelas kuat.</p>
<h3>Pemakaian AI (DeepSeek Uncensored via Netra)</h3>{t_ai}
<p class='kecil'>Model: <code>{model}</code>. AI dipakai untuk saran klasifikasi kategori, ekstraksi field pembayaran dari teks halaman, penamaan klaster, dan draf ringkasan. Hasil ekstraksi dicocokkan ulang ke teks sumber; keputusan klaim tidak diserahkan ke AI.</p>
<h3>Yang sengaja tidak dilakukan</h3><p class='kecil'>Sesuai arahan technical meeting (alur pasif, tanpa uji celah atau akses), tim tidak memeriksa path tersembunyi (.env, .git, panel admin), tidak login atau mendaftar akun, dan tidak mengklaim item DEEP_*.{tambahan}</p>
<div class='box'><b>Pernyataan penutup.</b> Kami menyatakan seluruh bukti dalam dossier ini diambil langsung dari sumber publik pada waktu yang tercatat, tanpa diubah. Artefak mentah (respons HTTP, header, screenshot resolusi penuh, log AI) tersimpan pada tim dan tersedia bila panitia memerlukan.<br><br>{ttd}</div>
</section>""")
    style = CSS % {"seed": seed.replace('"', ""), "tim": tim["team"].replace('"', ""), "dibuat": dibuat}
    judul = esc(seed)
    isi = "".join(S)
    return f"<!DOCTYPE html><html lang='id'><head><meta charset='utf-8'><title>Dossier {judul}</title><style>{style}</style></head><body>{isi}</body></html>"

# ---------------- Render & peta halaman ----------------
def render_pdf(html_path, pdf_path):
    if not EDGE: sys.exit("Microsoft Edge tidak ditemukan (dibutuhkan untuk HTML -> PDF)")
    prof = tempfile.mkdtemp(prefix="edge_pdf_")
    try:
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={prof}",
                        "--allow-file-access-from-files", "--run-all-compositor-stages-before-draw",
                        f"--print-to-pdf={pdf_path}", Path(html_path).resolve().as_uri()],
                       capture_output=True, timeout=180)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    if not Path(pdf_path).exists(): sys.exit("gagal membuat PDF")

def teks_halaman(pdf_path):
    from pypdf import PdfReader
    return [(p.extract_text() or "") for p in PdfReader(str(pdf_path)).pages]

def peta_halaman(pages, K):
    hal = {}
    for k in K:
        for i, t in enumerate(pages):
            flat = " ".join(t.split())
            j = flat.find(MARK)
            if i >= 2 and j >= 0 and re.search(rf"\b{k['code']}\b", flat[j:j + 400]):
                hal[k["code"]] = i + 1
                break
    return hal

def main():
    utf8_console()
    if len(sys.argv) < 2: sys.exit(__doc__)
    seed = normalisasi_seed(sys.argv[1])
    d = folder_seed(seed)
    b = baca_json(d / "bukti.json")
    if not b: sys.exit(f"{d / 'bukti.json'} belum ada. Jalankan dulu: python -I -u 3_SCRIPT/h303/bukti.py {seed}")
    tim = baca_json(SUB / "tim.json")
    if not tim or not tim.get("team") or not tim.get("contact") or "ISI" in (tim["team"] + tim["contact"]):
        sys.exit(f"Isi dulu {SUB / 'tim.json'} (salin dari tim.contoh.json): team & contact (email ketua).")
    m = baca_json(d / "manual.json", {}) or {}
    K = tentukan_klaim(b, m)
    kat, kat_alasan = kategori(b, m)
    hal = {k["code"]: 0 for k in K}
    html_p, pdf_p = d / "dossier.html", d / "dossier.pdf"
    for putaran in range(5):
        claims = susun_claims(b, m, tim, K, hal, kat)
        txt = fmt_claims(claims)
        html_p.write_text(html_dossier(b, m, tim, K, hal, kat, kat_alasan, d, txt), encoding="utf-8")
        if pdf_p.exists(): pdf_p.unlink()
        render_pdf(html_p, pdf_p)
        baru = peta_halaman(teks_halaman(pdf_p), K)
        if baru == hal: break
        hal = baru
    else:
        sys.exit("nomor halaman tidak stabil setelah 5 putaran; periksa dossier.html")
    hilang = [k["code"] for k in K if not hal.get(k["code"])]
    (d / "claims.json").write_text(txt + "\n", encoding="utf-8")
    print(f"[{seed}] {pdf_p}  ({pdf_p.stat().st_size / 1e6:.2f} MB, {len(teks_halaman(pdf_p))} halaman)")
    print(f"[{seed}] {d / 'claims.json'}  kategori={kat}")
    for k in K:
        print(f"   {k['code']:<18} {k['poin']}  hal.{hal.get(k['code'], '?'):<3} {k['dasar']}")
    tot = sum(k["poin"] for k in K)
    print(f"   total {tot} -> setelah cap {min(tot, CAP_KLASTER)}")
    if hilang: print("   ! halaman bukti tidak ditemukan untuk:", ", ".join(hilang))
    print(f"lanjut: python -I 3_SCRIPT/h303/validasi.py {seed}")

if __name__ == "__main__":
    main()
