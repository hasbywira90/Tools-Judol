"""Tes unit modul Hackathon 303 (tanpa internet). Jalankan: python -I 3_SCRIPT/h303/tes_h303.py"""
import sys, os, json, copy, random, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import common
from common import normalisasi_seed, valid_seed, domain_terdaftar, mmh3_32, favicon_hash, ITEMS
import bukti, dossier, validasi

HTML = """<html><head><title>SLOT123 - Situs Slot Gacor Hari Ini</title>
<link rel="icon" href="/fav.png"><meta name="generator" content="WordPress 6.4">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-7XK9QW2LMP"></script>
<script>gtag('config', 'G-7XK9QW2LMP'); fbq('init', '112233445566778');</script>
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-4192837561029384"></script>
</head><body><h1>Slot Gacor Hari Ini &amp; Maxwin</h1><p>RTP Live 97.5% untuk Pragmatic Play</p>
<a href="/deposit">Deposit</a> <a href="/wd">Withdraw</a><p>Bonus New Member 100%</p>
<p>Pasaran: Singapore, Hongkong, Sydney</p><p>Berlisensi resmi PAGCOR</p><p>18+</p>
<a href="https://slot123-login.com/">Link Alternatif 1</a> <a href="https://hoki123-slot.net/daftar">Daftar</a>
<a href="https://facebook.com/x">FB</a><img alt="BCA"><img src="/img/dana.png"></body></html>"""

def bukti_dasar(**kw):
    b = {"seed": "slot123.xyz", "domain_terdaftar": "slot123.xyz", "found_at": "2026-12-06T01:00:00+07:00",
         "home": {"url": "https://slot123.xyz/", "url_akhir": "https://slot123.xyz/", "status": 200, "rantai": [],
                  "headers": [["server", "cloudflare"]], "sha256": "a" * 64, "waktu": "2026-12-06T01:00:00+07:00"},
         "dns": {"A": ["104.21.1.1"], "NS": ["a.ns.cloudflare.com"], "status": "NOERROR"},
         "asn": [{"ip": "104.21.1.1", "asn": "13335", "nama": "CLOUDFLARENET"}],
         "rdap": {"registrar": "Namecheap"}, "sertifikat": {"san": []}, "crtsh": {"nama": [], "domain_lain": []},
         "favicon": {"mmh3": 123}, "fingerprint": {"registrar": "Namecheap", "cdn": ["Cloudflare"], "hosting": "AS13335", "server": "cloudflare"},
         "elemen": {"kata_kunci": [1], "rtp": [1], "bonus": [1]}, "legal": {}, "pelacak": [], "iklan": [], "store": [],
         "link_alt": {"halaman": None}, "mirror": [], "arsip": {"urlscan": [{"permalink": "https://urlscan.io/result/x/"}]},
         "layar": [{"jenis": "home", "file": "home.png", "sha256": "b" * 64}], "ai": {}}
    b.update(kw)
    return b

def mirror(dom, kelas, hidup=True, kw=("kata_kunci", "rtp"), alasan="halaman_alternatif"):
    m = {"host": dom, "domain": dom, "hidup": hidup, "kw_kategori": list(kw), "kelas": kelas, "alasan": alasan}
    m["anggota"] = bukti.anggota_sah(m, kelas)
    return m

class T(unittest.TestCase):
    def test_mmh3_sama_dengan_library(self):
        try:
            import mmh3
        except ImportError:
            self.skipTest("library mmh3 tidak ada")
        rnd = random.Random(1)
        for n in list(range(0, 20)) + [1000, 4096]:
            data = bytes(rnd.randrange(256) for _ in range(n))
            self.assertEqual(mmh3_32(data), mmh3.hash(data))
        self.assertEqual(favicon_hash(b"\x00\x01icon" * 50), mmh3.hash(__import__("base64").encodebytes(b"\x00\x01icon" * 50)))

    def test_normalisasi_seed(self):
        self.assertEqual(normalisasi_seed("HTTPS://WWW.Slot123.XYZ:8443/path?x=1"), "slot123.xyz")
        self.assertEqual(normalisasi_seed("sub.Gacor88.com/"), "sub.gacor88.com")
        self.assertTrue(valid_seed("slot123.xyz"))
        for bad in ("www.slot.com", "slot", "1.2.3.4", "-a.com"):
            self.assertFalse(valid_seed(bad), bad)

    def test_domain_terdaftar(self):
        self.assertEqual(domain_terdaftar("a.b.example.com"), "example.com")
        self.assertEqual(domain_terdaftar("www.toko.co.id"), "toko.co.id")
        self.assertEqual(domain_terdaftar("x.y.pages.dev"), "y.pages.dev")
        self.assertEqual(domain_terdaftar("slot.blogspot.com"), "slot.blogspot.com")

    def test_analisis_kutipan_persis_dari_raw(self):
        a = bukti.analisis(HTML)
        self.assertGreaterEqual(len(a["elemen"]), 5)
        for v in a["elemen"].values():
            for x in v:
                self.assertIn(x["raw"], HTML)
        self.assertIn({"jenis": "Google Analytics 4", "id": "G-7XK9QW2LMP"}, a["pelacak"])
        self.assertIn({"jenis": "Google AdSense", "id": "ca-pub-4192837561029384"}, a["pelacak"])
        self.assertIn({"jenis": "Meta Pixel", "id": "112233445566778"}, a["pelacak"])
        self.assertIn("lisensi", a["legal"])
        self.assertIn("BCA", a["metode_bayar_tercantum"]); self.assertIn("DANA", a["metode_bayar_tercantum"])

    def test_metode_bayar_tanpa_positif_palsu(self):
        a = bukti.analisis("<html><body><p>Cairkan dana cepat, admin jago melayani</p><p>Deposit via BCA</p></body></html>")
        self.assertEqual(a["metode_bayar_tercantum"], ["BCA"])
        a = bukti.analisis("<html><body><img src='/img/bank/dana.webp'><img alt='Logo OVO'></body></html>")
        self.assertEqual(sorted(a["metode_bayar_tercantum"]), ["DANA", "OVO"])

    def test_anchor_dan_favicon(self):
        an = bukti.anchors(HTML, "https://slot123.xyz/")
        self.assertTrue(any(x["url"] == "https://slot123-login.com/" and "Alternatif" in x["teks"] for x in an))
        self.assertEqual(bukti.favicon_url(HTML, "https://slot123.xyz/"), "https://slot123.xyz/fav.png")

    def test_sinyal_lemah_saja_bukan_anggota(self):
        self.assertFalse(mirror("a.com", {"infra": "NS", "pola_nama": "x"}, alasan="link_lain")["anggota"])
        self.assertFalse(mirror("a.com", {"favicon": "sama"}, alasan="link_lain")["anggota"])  # cuma 1 kelas
        self.assertTrue(mirror("a.com", {"favicon": "sama", "infra": "NS"})["anggota"])
        self.assertFalse(mirror("a.com", {"favicon": "x", "pelacak": "y"}, hidup=False)["anggota"])
        self.assertFalse(mirror("a.com", {"favicon": "x", "pelacak": "y"}, kw=("rtp",))["anggota"])  # bukan judol

    def test_sinyal_antar_kelas(self):
        seed = {"host": "slot123.xyz", "domain": "slot123.xyz", "favicon": {"mmh3": 5}, "pelacak": [{"id": "G-AAAAAA1"}],
                "ns": ["a", "b"], "asn": [], "judul": "SLOT123 Situs Slot Gacor", "og_site": ""}
        m = {"host": "slot123-login.com", "domain": "slot123-login.com", "favicon": {"mmh3": 5},
             "pelacak": [{"id": "G-AAAAAA1"}], "ns": ["a", "b"], "ip": [], "judul": "SLOT123 Situs Slot Gacor"}
        k = bukti.sinyal(seed, m, {"slot123-login.com"}, "halaman_alternatif")
        self.assertEqual(set(k), {"deklarasi", "favicon", "pelacak", "sertifikat", "infra", "pola_nama", "tema"})

    def test_klaim_dasar_dan_klaster(self):
        ms = [mirror(f"m{i}.com", {"deklarasi": "x", "favicon": "y"}) for i in range(3)]
        K = {k["code"] for k in dossier.tentukan_klaim(bukti_dasar(mirror=ms), {})}
        self.assertTrue({"EVID_BASIC", "EVID_ACTIVE", "EVID_FINGERPRINT", "EVID_KEYWORD", "LINK_ALT",
                         "KLASTER_SIG2", "KLASTER_3"} <= K)
        self.assertNotIn("KLASTER_SIG1", K); self.assertNotIn("KLASTER_10", K)
        self.assertFalse(any(k.startswith("DEEP_") for k in K))

    def test_tanpa_screenshot_tanpa_evid_basic(self):
        K = {k["code"] for k in dossier.tentukan_klaim(bukti_dasar(layar=[]), {})}
        self.assertNotIn("EVID_BASIC", K)

    def test_tanpa_arsip_tanpa_evid_active(self):
        K = {k["code"] for k in dossier.tentukan_klaim(bukti_dasar(arsip={"urlscan": []}), {})}
        self.assertNotIn("EVID_ACTIVE", K)

    def test_act_butuh_ref_id_waktu_screenshot_dan_ambil_tertinggi(self):
        m = {"tindakan": [{"item_code": "ACT_TICKET", "ref_id": "", "waktu": "2026-12-06T02:00:00+07:00", "screenshot": "t.png"},
                          {"item_code": "ACT_ADUAN", "ref_id": "ADU-1", "waktu": "2026-12-06T02:00:00+07:00", "screenshot": "a.png"},
                          {"item_code": "ACT_ACK", "ref_id": "ACK-9", "waktu": "2026-12-06T03:00:00+07:00", "screenshot": "k.png"},
                          {"_contoh": True, "item_code": "ACT_FULL", "ref_id": "X", "waktu": "x", "screenshot": "x"}]}
        K = [k for k in dossier.tentukan_klaim(bukti_dasar(), m) if k["code"].startswith("ACT_")]
        self.assertEqual([(k["code"], k["ref_id"]) for k in K], [("ACT_ACK", "ACK-9")])

    def test_poin5_tanpa_poin_1_4_dibuang(self):
        b = bukti_dasar(home={**bukti_dasar()["home"], "status": None, "headers": []}, elemen={}, layar=[],
                        fingerprint={}, arsip={"urlscan": []})
        m = {"tindakan": [{"item_code": "ACT_BLOCK", "ref_id": "B1", "waktu": "2026-12-06T02:00:00+07:00", "screenshot": "b.png"}]}
        self.assertEqual(dossier.tentukan_klaim(b, m), [])

    def test_pay_butuh_nomor_nama_screenshot(self):
        m = {"pembayaran": [{"metode": "Bank", "penyedia": "BCA", "nomor": "7390118842", "atas_nama": "PT X", "screenshot": "d.png"},
                            {"metode": "E-wallet", "penyedia": "DANA", "nomor": "081288991122", "atas_nama": "", "screenshot": "d.png"},
                            {"metode": "QRIS", "penyedia": "QRIS", "nomor": "ID2024339812001", "screenshot": "q.png"}]}
        K = {k["code"] for k in dossier.tentukan_klaim(bukti_dasar(), m)}
        self.assertIn("PAY_BANK", K); self.assertIn("PAY_QRIS", K); self.assertNotIn("PAY_EWALLET", K)

    def test_kecualikan_item(self):
        K = {k["code"] for k in dossier.tentukan_klaim(bukti_dasar(), {"kecualikan_item": ["EVID_KEYWORD"]})}
        self.assertNotIn("EVID_KEYWORD", K)

    def test_fmt_claims_valid_dan_identik(self):
        o = {"team": "Tim", "seed_domain": "slot123.xyz", "category_claim": "judol", "found_at": "2026-12-06T01:00:00+07:00",
             "claims": [{"item_code": "EVID_BASIC", "evidence_page": 3}, {"item_code": "ACT_TICKET", "evidence_page": 8, "ref_id": "HS-1"}],
             "cluster_claim": [f"mirror-domain-{i}.com" for i in range(12)], "tools_used": ["curl"],
             "ai_used": [common.AI_USED], "contact": "k@x.id"}
        self.assertEqual(json.loads(dossier.fmt_claims(o)), o)

    def test_kategori(self):
        self.assertEqual(dossier.kategori(bukti_dasar(), {})[0], "judol")
        self.assertEqual(dossier.kategori(bukti_dasar(elemen={"rtp": [1]}), {})[0], "tidak_yakin")
        self.assertEqual(dossier.kategori(bukti_dasar(), {"kategori": "penipuan"})[0], "penipuan")

    def test_regex_pii(self):
        self.assertTrue(validasi.NIK.search("NIK 3174051203900001 tercatat"))
        self.assertFalse(validasi.NIK.search("rekening 7390118842"))
        self.assertTrue(validasi.HP.search("DANA 0812-8899-1122"))
        self.assertTrue(validasi.HP.search("+62 812 8899 1122"))
        self.assertFalse(validasi.HP.search("NMID ID2024339812001"))
        self.assertTrue(any(rx.search("DB_PASSWORD=rahasia123") for rx, _ in validasi.KREDENSIAL))

    def test_item_codes_lengkap_lampiran_a(self):
        self.assertEqual(len(ITEMS), 40)
        self.assertEqual(ITEMS["PAY_VA"], (4, "AUTO", "bayar"))
        self.assertEqual(ITEMS["ACT_FULL"][:2], (5, "JURI"))

import datetime
import log_submit, klaster, pilih_seed

def sub(seed, menit, cluster=(), pdf=""):
    t = datetime.datetime(2026, 12, 6, 10, 0, tzinfo=common.WIB) + datetime.timedelta(minutes=menit)
    return {"seed": seed, "waktu": common.iso(t), "cluster": list(cluster), "pdf_sha256": pdf, "updates": []}

def jam(menit):
    return datetime.datetime(2026, 12, 6, 10, 0, tzinfo=common.WIB) + datetime.timedelta(minutes=menit)

class T2(unittest.TestCase):
    def test_jeda_5_menit(self):
        log = {"submissions": [sub("a1.com", 0)]}
        self.assertTrue(any(l == "FAIL" and "jeda" in p for l, p in log_submit.cek("b2.com", t=jam(3), log=log)))
        self.assertFalse(any(l == "FAIL" for l, p in log_submit.cek("b2.com", t=jam(5.1), log=log)))

    def test_submit_ulang_idempoten_bukan_jeda(self):
        log = {"submissions": [sub("a1.com", 0)]}
        r = log_submit.cek("a1.com", t=jam(1), log=log)
        self.assertFalse(any(l == "FAIL" for l, _ in r))
        self.assertTrue(any("idempoten" in p for _, p in r))
        log["submissions"][0]["updates"] = [{}] * 5
        self.assertTrue(any(l == "FAIL" and "update" in p for l, p in log_submit.cek("a1.com", t=jam(1), log=log)))

    def test_luar_jendela_dan_kuota(self):
        r = log_submit.cek("x.com", t=datetime.datetime(2026, 12, 5, 23, 0, tzinfo=common.WIB), log={"submissions": []})
        self.assertTrue(any("jendela" in p for _, p in r))
        log = {"submissions": [sub(f"s{i}.com", -600 + i) for i in range(60)]}
        self.assertTrue(any("x0,5" in p for _, p in log_submit.cek("baru.com", t=jam(0), log=log)))

    def test_klaster_beririsan_dan_ke5(self):
        log = {"submissions": [sub("a.com", -60, ["b.com"]), sub("c.com", -50), sub("d.com", -40), sub("e.com", -30)]}
        r = log_submit.cek("x.com", t=jam(0), log=log, cluster=["b.com"])
        self.assertTrue(any("beririsan" in p for _, p in r))
        self.assertEqual(len(log_submit.kelompok_klaster(log["submissions"])), 4)
        self.assertTrue(any("klaster ke-5" in p for _, p in log_submit.cek("f.com", t=jam(0), log=log)))
        log["submissions"].append(sub("b.com", -20))          # seed kedua di klaster a.com
        self.assertEqual(len(log_submit.kelompok_klaster(log["submissions"])), 4)
        self.assertIn("b.com", log_submit.sudah_diklaim(log))

    def test_href_rusak_tidak_menghentikan_proses(self):
        doc = '<a href="http://[rusak/x">a</a><a href="https://ok88.com/">Link Alternatif</a><link rel="icon" href="http://[x">'
        self.assertEqual([x["url"] for x in bukti.anchors(doc, "https://seed.com/")], ["https://ok88.com/"])
        self.assertEqual(bukti.favicon_url(doc, "https://seed.com/"), "https://seed.com/favicon.ico")
        self.assertEqual(common.host_of("http://[rusak/x"), "")
        self.assertEqual(normalisasi_seed("http://[rusak"), "")

    def test_platform_subdomain(self):
        self.assertTrue(klaster.platform("abc.pages.dev"))
        self.assertTrue(klaster.platform("x.blogspot.com"))
        self.assertFalse(klaster.platform("visabet88.co.id"))
        self.assertFalse(klaster.platform("visabet88.com"))

    def test_peta_hub_hanya_nilai_bersama_dan_tanpa_ip_cdn(self):
        b = bukti_dasar(favicon={"mmh3": 77}, pelacak=[{"jenis": "GA4", "id": "G-AAA"}])
        ang = [{"domain": "m1.com", "favicon": {"mmh3": 77}, "pelacak": [{"jenis": "GA4", "id": "G-AAA"}], "ns": ["x"], "ip": ["104.21.1.1"], "asn_cdn": True},
               {"domain": "m2.com", "favicon": {"mmh3": 99}, "pelacak": [], "ns": ["x"], "ip": ["5.5.5.5"], "asn_cdn": False}]
        hub = {(h["jenis"], h["nilai"]): h["domain"] for h in klaster.peta(b, ang)}
        self.assertEqual(hub[("favicon mmh3", "77")], ["m1.com", "slot123.xyz"])
        self.assertEqual(hub[("pelacak", "G-AAA")], ["m1.com", "slot123.xyz"])
        self.assertEqual(hub[("NS pair", "x")], ["m1.com", "m2.com"])
        self.assertFalse(any(j == "IP non-CDN" for j, _ in hub))

    def test_klaster_dossier_butuh_timeline_lengkap(self):
        ms = [mirror(f"m{i}.com", {"deklarasi": "x", "favicon": "y"}) for i in range(3)]
        tl = [{"domain": d, "muncul_pertama": "2026-01-01", "arsip": ["https://web.archive.org/web/1/x"]}
              for d in ["slot123.xyz", "m0.com", "m1.com", "m2.com"]]
        b = bukti_dasar(mirror=ms, klaster_dossier={"dibuat": "2026-12-06T01:00:00+07:00", "timeline": tl, "peta": []})
        self.assertIn("KLASTER_DOSSIER", [k["code"] for k in dossier.tentukan_klaim(b, {})])
        b2 = copy.deepcopy(b); b2["klaster_dossier"]["timeline"][2]["arsip"] = []
        self.assertNotIn("KLASTER_DOSSIER", [k["code"] for k in dossier.tentukan_klaim(b2, {})])
        b3 = copy.deepcopy(b); b3["klaster_dossier"]["timeline"].pop()            # satu anggota tanpa timeline
        self.assertNotIn("KLASTER_DOSSIER", [k["code"] for k in dossier.tentukan_klaim(b3, {})])
        # anggota yang dikecualikan tim tidak membuat timeline "kurang"
        m = {"kecualikan_anggota_klaster": ["m2.com"]}
        self.assertNotIn("KLASTER_3", [k["code"] for k in dossier.tentukan_klaim(b, {"kecualikan_anggota_klaster": ["m2.com", "m1.com"]})])
        self.assertIn("KLASTER_DOSSIER", [k["code"] for k in dossier.tentukan_klaim(b, m)])

    def test_marker_dossier_terpisah(self):
        K = [{"code": "KLASTER_3", "bagian": "klaster"}, {"code": "KLASTER_DOSSIER", "bagian": "klaster"}]
        self.assertNotIn("KLASTER_DOSSIER", dossier.marker(K, "klaster", kecuali=("KLASTER_DOSSIER",)))
        self.assertNotIn("KLASTER_3", dossier.marker(K, "klaster", hanya=("KLASTER_DOSSIER",)))

    def test_kelompok_operator(self):
        def r(h, judul=""):
            return {"domain": domain_terdaftar(h), "host": h, "judul": judul, "skor": 10, "new": True, "hidup": True, "tier": "", "seen": "", "sumber": set()}
        rows = {x["domain"]: x for x in [
            r("visabet88-hoki.com"), r("visabet88play.org"), r("login-visabet88.pages.dev"),
            r("pakong88.com"), r("pakong88-login.pages.dev"),
            r("agregator.pages.dev", "MULTIBET88 TANTE777 SPINBET99 DANATOTO RANS4D"),   # banyak merek: diabaikan
            r("situs-terpercaya.com", "Situs Slot visabet88 resmi")]}                     # 1 merek di judul: ikut
        g = {frozenset(x["domain"] for x in grp) for grp in pilih_seed.kelompokkan(rows)}
        self.assertIn(frozenset({"visabet88-hoki.com", "visabet88play.org", "login-visabet88.pages.dev", "situs-terpercaya.com"}), g)
        self.assertIn(frozenset({"pakong88.com", "pakong88-login.pages.dev"}), g)
        self.assertIn(frozenset({"agregator.pages.dev"}), g)

    def test_urut_seed_utamakan_domain_sendiri_dan_hidup(self):
        a = {"domain": "x.pages.dev", "hidup": True, "new": True, "skor": 30, "seen": "2026-11-30"}
        b = {"domain": "x88.com", "hidup": True, "new": False, "skor": 10, "seen": "2026-11-01"}
        c = {"domain": "x88.net", "hidup": False, "new": True, "skor": 40, "seen": "2026-11-30"}
        self.assertEqual(sorted([a, b, c], key=pilih_seed.urut_seed, reverse=True)[0]["domain"], "x88.com")

if __name__ == "__main__":
    unittest.main(verbosity=1)
