# Changelog

Versi tools ada di file [`VERSION`](VERSION).

## v0.4.0 (4 Des 2026)

Fokus: menyesuaikan tools ke **Handbook Hackathon 303 v1.0** dan **deck TM revisi**. Satu submission sekarang terdiri
dari seed domain, `claims.json`, dan dossier PDF. Yang dinilai kualitas bukti per `item_code`, bukan jumlah URL.

- Pipeline baru `3_SCRIPT/h303/` + panduan `6_SUBMISSION/PANDUAN.md`:
  - `bukti.py`: pengumpulan bukti **pasif**: GET halaman & link yang ditautkan, DNS via DoH, ASN (Team Cymru), RDAP/WHOIS,
    sertifikat TLS live + crt.sh/CertSpotter, favicon mmh3, ID pelacak, jaringan iklan, klaim legal, link APK,
    halaman link alternatif, profil mirror dan sinyal klaster per kelas (kuat/lemah), arsip urlscan/Wayback.
  - `layar.py`: screenshot jendela Edge sungguhan (bar URL asli terlihat) dengan profil sementara terpisah dan DoH.
  - `netra.py`: klien AI wajib (DeepSeek Uncensored via Netra), batas 30 RPM, log jejak `_log_ai.jsonl`. Hasil
    ekstraksi AI dicocokkan ulang ke teks sumber. AI tidak menentukan klaim.
  - `dossier.py`: klaim diputuskan aturan deterministik, struktur Lampiran D, HTML→PDF via Edge headless.
    `evidence_page` dihitung dari teks PDF yang sudah jadi.
  - `validasi.py`: checklist Lampiran C + simulasi verifikasi panitia: item_code, halaman bukti, `found_at` ≤24 jam,
    text layer, ≤25 MB, kutipan ada di respons mentah, screenshot unik, NIK/HP/kredensial, jejak AI, situs masih aktif.
  - `pilih_seed.py`: mengelompokkan ±6.000 kandidat tim per operator (merek ber-angka di nama domain, label sama,
    judul yang menyebut satu merek; merek generik seperti `slot88` diabaikan). Memilih satu seed per operator
    (diutamakan domain bermerek milik sendiri, bukan situs sah yang diretas) dan mengecek langsung N teratas.
    Hasilnya `_antrian_seed.csv`, bisa dibagi per anggota.
  - `klaster.py`: pivot pasif dari arsip urlscan (favicon SHA-256 dan judul sama), data kandidat tim, dan crt.sh
    (opsional). Kandidat diuji dengan aturan anggota yang sama dengan bukti.py. Timeline rotasi per domain dari
    RDAP, urlscan, dan Wayback CDX, plus peta sinyal bersama. KLASTER_DOSSIER diklaim hanya kalau setiap domain
    punya tanggal dan arsip. Opsi `--arsip` untuk mengarsipkan domain yang belum punya.
  - `log_submit.py`: log submission tim (`_log_submit.json`, di-push). Mengecek jendela 6 Des, jeda 5 menit, kuota
    60, update maks 5x, klaster ke-5 (x0,5), seed yang beririsan dengan klaster lain, dan PDF dobel. Juga dipanggil
    oleh validasi.py.
  - Dossier: bagian 4b "Timeline rotasi domain dan peta jaringan" dengan marker KLASTER_DOSSIER sendiri.
  - `tes_h303.py`: 29 tes unit.
- DEEP_* tidak pernah diklaim (deck TM: pasif, tanpa uji celah atau akses).
- `requirements.txt` (pypdf, Pillow) khusus pipeline baru. `.gitignore`: `6_SUBMISSION/tim.json`, `.env`.

## v0.3.0 (26 Nov 2026)

Fokus: lebih banyak entri **Valid** dan lebih sedikit **Duplikat** sesuai aturan IMPHNEN, plus sumber pencarian baru.

### Aturan lomba & duplikat
- **Kunci duplikat sesuai aturan resmi** (`rules.norm_key`). Yang dibuang: http/https, `www.`, query, fragmen, dan `/` di akhir.
  Huruf kecil hanya di nama domain. **Path tetap dihitung dan peka huruf besar-kecil.**
  Versi lama membuang path, sehingga `a.id/produk` dianggap sama dengan `a.id`.
- **Link yang dikirim mempertahankan bentuk asli** (`www.`, skema, path). Versi lama mengirim `https://<domain>/`
  tanpa `www.`, sehingga situs yang hanya jalan di `www.` tidak bisa dibuka panitia.
- **NEW dan known dipisah.** `known` = sudah ada di blocklist publik, jadi besar kemungkinan diklaim tim lain.
  File baru `URUTAN_SUBMIT.txt` mengurutkan link: NEW dulu, lalu known.
- **Pembagian submit per anggota** (`finalize.py --anggota hasby,hammad,hanz,likdevsec`):
  `4_PER_ANGGOTA/<nama>/kiriman_001.txt`, maksimal 20 link per file (batas form), dibagi bergiliran, tanpa link dobel.
- **Catatan link yang sudah dikirim** (`tandai_submit.py` → `5_SUDAH_DISUBMIT/<nama>/`). `finalize.py` tidak
  membagikan link itu lagi walau dijalankan ulang selama minggu submit. Ada juga peringatan kalau sebuah link sudah
  dicatat anggota lain.
- Dokumentasi untuk tim 4 orang, tabel "Bagaimana tim tidak saling dobel", dan contoh pembagian sumber per anggota.

### Verifikasi (`finalize.py`)
- Kalau halaman utama tampak bersih tapi sumber merekam path tertentu (situs sah yang diretas), URL ber-path itu
  yang dicek dan dikirim.
- Situs mati dengan judul kuat dipisah ke `cadangan_situs_mati.txt` (opsi `--ikut-mati`).
- **Deteksi cloaking**: halaman yang menampilkan judol hanya ke Googlebot dipisah ke `cadangan_cloaking.txt`
  beserta usulan catatan. Halaman ini tidak masuk urutan submit.
- Membaca `<title>`, meta description, `og:title`, dan `og:site_name`.
- Batas waktu 15 → 30 detik (situs `.go.id` bisa butuh sekitar 20 detik). Kalau gagal, dicoba dengan/tanpa `www.`.
- `--pakai-cek-lama`: susun ulang hasil tanpa membuka situs (bukan untuk persiapan submit).
- Tidak crash lagi kalau kandidat kosong. Semua file hasil divalidasi ulang (format, duplikat, kecocokan antar-file).

### Sumber pencarian baru
Semua sumber memakai `--nama <nama>`, menulis ke `2_DATA_MENTAH/<nama>/`, dan saling dedupe.

| Script | Sumber | Biaya |
|---|---|---|
| `snowball.py` | Link di dalam situs judol terverifikasi (mirror, link alternatif) | Gratis |
| `crt.py` | Log sertifikat HTTPS (crt.sh): domain baru, peluang NEW besar | Gratis |
| `commoncrawl.py` | Index URL Common Crawl untuk `.go.id/.ac.id/.sch.id/.desa.id/...`: halaman judol di situs yang diretas | Gratis |
| `brave.py` | Brave Search `site:go.id "..."` | **Berbayar** (opsional) |
| `mine.py` | Tambang merek & frasa dari situs terverifikasi, menghasilkan `usulan_merek.txt` dan `usulan_kata_kunci.txt` | Gratis |

- 30 merek hasil tambang sudah masuk `seeds.txt` (`multibet88`, `badak138`, `raja168`, `olxtoto`, ...).
- **Domain terlindungi** (`.go.id`, `.ac.id`, `.sch.id`, `.mil.id`, `.or.id`, `.desa.id`, `.ponpes.id`): hanya URL
  ber-path yang boleh masuk, kuncinya per URL, dan verifikasinya lebih ketat supaya artikel resmi anti-judi tidak terkirim.

### Lain-lain
- `db.py`: modul database kandidat bersama untuk semua pencari.
- `hunt.py`: status known/NEW diperbarui tiap kali dijalankan.
- Kata negatif untuk berita/edukasi/anti-judi lebih lengkap (`bahaya`, `waspada`, `jauhi`, `cegah`, `satgas`, ...).
  Sengaja tanpa "blokir" (situs judol sering memakai "link anti blokir") dan tanpa "OJK".
- Konsol Windows tidak crash lagi saat mencetak judul berisi emoji.
- README, BACA_SAYA: tabel sumber, alur berulang, persiapan submit, catatan DNS, repo harus tetap private.

## v0.2.0 (26 Nov 2026)
- Data mentah per anggota (`2_DATA_MENTAH/<nama>/`) lewat `hunt.py --nama`.
- `finalize.py` menggabungkan data semua anggota. Panduan kerja tim.

## v0.1.0 (26 Nov 2026)
- Rilis awal: `hunt.py` (urlscan.io), `finalize.py`, `rules.py`, `detect_collect.py`, blocklist publik.
