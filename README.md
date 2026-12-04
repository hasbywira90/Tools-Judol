# Tools Deteksi Link Judol & Pinjol

> **Hackathon 303 (5–6 Des 2026) memakai format baru: 1 submission = 1 seed domain + `claims.json` + dossier PDF.**
> Pipeline-nya ada di `3_SCRIPT/h303/`. Panduan lengkap: **[6_SUBMISSION/PANDUAN.md](6_SUBMISSION/PANDUAN.md)**.
> Submit: **Minggu 6 Des 2026, 00.01–23.59 WIB** (deck TM revisi). Alur "kirim massal URL / 20 link per form" di bawah
> **tidak berlaku lagi**. Data di `1_HASIL_SIAP_SUBMIT/` dan `2_DATA_MENTAH/` tetap berguna sebagai kandidat seed.
>
> ```
> python -I -u 3_SCRIPT/h303/pilih_seed.py --cek 30 # antrian 1 seed per operator dari data kandidat tim
> python -I -u 3_SCRIPT/h303/bukti.py   <domain>   # kumpulkan bukti pasif + screenshot Edge + AI Netra
> python -I -u 3_SCRIPT/h303/klaster.py <domain>   # pivot klaster (urlscan favicon/judul, data tim) + timeline rotasi
> python -I    3_SCRIPT/h303/dossier.py <domain>   # dossier.pdf + claims.json (evidence_page dihitung otomatis)
> python -I    3_SCRIPT/h303/validasi.py <domain>  # checklist Lampiran C, 0 FAIL = siap submit
> python -I    3_SCRIPT/h303/log_submit.py cek|catat|update|status <domain>   # jeda 5 menit, kuota 60, 5 update
> ```

Mencari, memverifikasi, dan mengumpulkan link/domain judi online (judol) dan pinjaman online (pinjol) mencurigakan dari beberapa sumber publik: urlscan.io, link di dalam situs judol (snowball), log sertifikat HTTPS (crt.sh), index Common Crawl, dan (opsional, berbayar) mesin pencari Brave. Hasilnya disusun rapi per 1000 link dan tanpa duplikat.

Panduan lengkap isi folder ada di [BACA_SAYA.txt](BACA_SAYA.txt).

## Struktur

| Folder | Isi |
|---|---|
| `1_HASIL_SIAP_SUBMIT/` | Hasil akhir yang sudah diverifikasi: `1_JUDOL`, `2_PINJOL`, `3_GABUNGAN` (per 1000 link) |
| `2_DATA_MENTAH/<nama>/` | Kandidat hasil pencarian tiap anggota, sebelum disaring |
| `3_SCRIPT/` | Program: pencari (`hunt.py`, `snowball.py`, `crt.py`, `commoncrawl.py`, `brave.py`), `mine.py`, `finalize.py`, `rules.py`, `db.py`, `seeds.txt`, `detect_collect.py` |
| `4_CEK_URL_MANUAL/` | Cek daftar URL sendiri terhadap blocklist |
| `6_SUBMISSION/` | **Hackathon 303**: `tim.json` (isi sendiri, tidak di-push), satu folder per seed (`bukti.json`, `manual.json`, `ss/`, `raw/`, `dossier.pdf`, `claims.json`), `_log_ai.jsonl` |
| `5_SUDAH_DISUBMIT/<nama>/` | Catatan link yang sudah dikirim tiap anggota (`tandai_submit.py`). Tidak dibagikan lagi oleh `finalize.py` |

## Persiapan (WAJIB, sekali saja)

> **⚠️ Wajib `git clone` tiga repo blocklist di bawah sebelum mencari link lagi.**
> Tanpa blocklist, script tidak bisa mengenali domain yang sudah ada di daftar publik.
> Semua domain akan ditandai `NEW`, padahal banyak yang sudah dikenal dan kemungkinan besar
> sudah disubmit tim lain, jadi berisiko dihitung **Duplikat** oleh panitia.

Script memakai blocklist dari tiga repo publik. Jalankan dari folder utama repo ini:

```
git clone --depth 1 https://github.com/arfshl/anti-gambling-domains
git clone --depth 1 https://github.com/hagezi/dns-blocklists
git clone --depth 1 https://github.com/azzandwi1/identifying-indonesian-gambling-websites-using-multimodal-late-fusion-technique
```

Butuh Python 3.10 atau lebih baru. Tidak perlu library tambahan.

Kalau blocklist belum di-clone, `hunt.py` akan menampilkan peringatan saat dijalankan.

## Pencegahan duplikat

- **Duplikat dengan data sendiri:** dicegah otomatis oleh `2_DATA_MENTAH/<nama>/database_kandidat.csv`.
  Setiap pencarian baru digabung ke file ini. Domain yang sudah ada, termasuk yang ada di database
  anggota lain, tidak ditambahkan lagi.
  **Jangan hapus folder `2_DATA_MENTAH/`**, dan selalu `git pull` dulu sebelum mencari
  supaya data terbaru dari anggota tim lain ikut terbawa.
- **Duplikat dengan daftar publik:** butuh blocklist hasil `git clone` di atas. Domain yang sudah
  ada di blocklist ditandai `known`, yang belum ditandai `NEW`. Prioritaskan submit yang `NEW`.
- **Cek akhir:** `finalize.py` membaca ulang semua file hasil dan berhenti dengan error jika masih
  ada duplikat. Kunci duplikat (`rules.norm_key`) mengikuti aturan lomba: buang http/https, `www.`,
  query `?`, fragmen `#`, dan `/` di akhir; huruf kecil **hanya** di nama domain; **path tetap dihitung**
  dan peka huruf besar-kecil (`tokobudi.id/produk` ≠ `tokobudi.id`).
- **Duplikat dengan tim lain:** domain `known` sudah ada di blocklist publik, jadi besar kemungkinan
  sudah diklaim tim lain. Hasil dipisah ke file `*_NEW_*` dan `*_known_*`, dan `URUTAN_SUBMIT.txt`
  menaruh NEW lebih dulu. Submit NEW secepatnya saat form dibuka (Sab 5 Des 00.00 WIB).

## Cara pakai

```
python -I -u 3_SCRIPT/hunt.py --nama hasby   # cari kandidat baru, ganti "hasby" dengan namamu
python -I 3_SCRIPT/finalize.py               # KOORDINATOR saja: gabung data semua anggota & susun hasil akhir
```

Semua script pencari (`hunt`, `crt`, `snowball`, `commoncrawl`, `brave`) wajib memakai `--nama`, dan
datanya disimpan di `2_DATA_MENTAH/<nama>/`.

### Sumber pencarian

Semua pencari menulis ke database yang sama (`2_DATA_MENTAH/<nama>/database_kandidat.csv`), saling
dedupe, dan **semua hasilnya wajib lewat `finalize.py`**, yang membuka tiap link dan mengecek isinya.

| Script | Mencari dari | Kuat untuk | Perlu |
|---|---|---|---|
| `hunt.py` | Judul halaman yang terekam di arsip urlscan.io | Situs yang pernah di-scan orang. Banyak `*.pages.dev` | - (API key opsional) |
| `snowball.py` | Link di dalam situs judol terverifikasi (mirror, "link alternatif", situs saudara) | Mirror satu jaringan, juga halaman judol yang disisipkan di situs lain | - |
| `crt.py` | Log sertifikat HTTPS publik (crt.sh), dicocokkan dengan **nama domain** | Domain **baru** yang belum masuk blocklist mana pun, jadi peluang NEW besar | - |
| `commoncrawl.py` | Daftar semua URL `*.go.id`, `*.ac.id`, dll. di Common Crawl, disaring dengan pola judol di path (`/slot-gacor/`, `/AGEN-SBOBET-...`) | Halaman judol yang disisipkan di situs **.go.id, .ac.id, .sch.id, .desa.id** yang diretas | - (**gratis**, tanpa key) |
| `brave.py` | Mesin pencari: `site:go.id "slot gacor"` dan sejenisnya | Sama seperti di atas, tapi lebih segar | `BRAVE_API_KEY`, **berbayar** (lihat catatan) |
| `mine.py` | Judul, `og:site_name`, dan meta situs terverifikasi | Menambang **merek** baru (masuk `seeds.txt`) dan **usulan frasa** kata kunci | - |

Catatan per sumber:
- **crt.py** tidak menemukan subdomain `*.pages.dev`, `*.blogspot.com`, dan sejenisnya, karena platform itu
  memakai sertifikat wildcard. Sumber ini melengkapi urlscan, yang hasilnya didominasi `pages.dev`.
- **commoncrawl.py**: gratis, dan menjadi pengganti utama `brave.py`. `.go.id` saja sekitar 280 halaman index
  (±20 menit). Kalau terputus, progres tersimpan di `commoncrawl_sudah.txt`, jadi tinggal jalankan ulang.
  Data Common Crawl berasal dari rayapan beberapa minggu terakhir, jadi banyak halaman sudah dibersihkan.
  Semua hasilnya tetap dicek ulang oleh `finalize.py`. Satu situs yang diretas bisa berisi ratusan halaman judol,
  sehingga dibatasi `--maks-per-host 50`. Tiap path memang dihitung terpisah oleh panitia, tapi ratusan entri dari
  satu situs berisiko dianggap spam. Tanyakan ke panitia kalau ragu.
- **brave.py**: **tidak gratis lagi** sejak Feb 2026. Kreditnya $5/bulan (sekitar 1.000 kueri), wajib kartu kredit
  dan atribusi. Opsional saja: semua script lain tetap jalan tanpanya. Kalau mau dipakai: daftar di
  <https://api-dashboard.search.brave.com>, lalu `$env:BRAVE_API_KEY="isi-key"`. Default-nya 144 permintaan.
- **urlscan (`hunt.py`)**: pencarian masih bisa tanpa key (kuota per IP terbatas). Kalau muncul error 401/403,
  buat akun gratis di urlscan.io lalu `$env:URLSCAN_API_KEY="isi-key"`.
- **Cloaking**: situs yang diretas sering menampilkan judol **hanya ke Googlebot**, sementara pengunjung biasa melihat
  halaman normal. `finalize.py` mengecek ulang halaman ber-path yang tampak bersih dengan identitas Googlebot.
  Yang terbukti cloaking dipisah ke `cadangan_cloaking.txt` beserta usulan catatan, dan **tidak** masuk urutan
  submit, karena panitia membuka link dengan browser biasa dan kemungkinan besar melihat halaman normal.
- Link yang dikirim mempertahankan bentuk aslinya (`www.`, `http`/`https`, dan path). Hanya query dan fragmen
  yang dibuang. Kunci duplikatnya tetap sama, tapi situs yang hanya jalan di `www.` bisa dibuka panitia.
- **Domain terlindungi** (`.go.id`, `.ac.id`, `.sch.id`, `.mil.id`, `.or.id`, `.desa.id`, `.ponpes.id`):
  domainnya sendiri tidak pernah dikirim, hanya **URL halaman ber-path**. Kuncinya per URL, jadi beberapa halaman
  di satu situs yang diretas dihitung terpisah. Verifikasinya lebih ketat: situs harus hidup, isi halaman
  memuat minimal 4 kata judol, dan **judul halaman itu sendiri** berbau judol. Ini supaya artikel resmi
  seperti "Bahaya Judi Online" tidak ikut terkirim.
- **mine.py** menulis `3_SCRIPT/usulan_merek.txt` dan `3_SCRIPT/usulan_kata_kunci.txt`. Frasa **tidak**
  dipakai otomatis: tinjau dulu, lalu salin yang bagus ke `seeds.txt` di bawah `[judol]`.
  `--apply N` menambahkan N merek teratas ke `seeds.txt`. Tiap baris seeds = 1 pencarian urlscan di `hunt.py`
  (tanpa API key maksimal 100 per jam), jadi jangan berlebihan.

### Alur berulang (paling banyak hasil)

Anggota menjalankan putaran ini di komputernya sendiri. `finalize.py` diarahkan ke `3_SCRIPT/out/`
(di-`.gitignore`) supaya tidak bentrok dengan `1_HASIL_SIAP_SUBMIT/` milik koordinator:

```
python -I -u 3_SCRIPT/hunt.py        --nama <nama>
python -I -u 3_SCRIPT/crt.py         --nama <nama>
python -I -u 3_SCRIPT/commoncrawl.py --nama <nama>      # .go.id/.ac.id dll. yang diretas (gratis)
python -I -u 3_SCRIPT/brave.py       --nama <nama>      # opsional, berbayar
python -I    3_SCRIPT/finalize.py 2_DATA_MENTAH 3_SCRIPT/out
python -I -u 3_SCRIPT/snowball.py    --nama <nama> --from 3_SCRIPT/out/detail_verifikasi.csv
python -I    3_SCRIPT/mine.py --from 3_SCRIPT/out/detail_verifikasi.csv --apply 20
# ulangi: hunt/crt memakai merek baru, snowball memakai situs yang baru terverifikasi
```

Yang di-push hanya `2_DATA_MENTAH/<nama>/` (dan `seeds.txt` kalau ada merek baru). Koordinator lalu
menjalankan `finalize.py --anggota ...` ke `1_HASIL_SIAP_SUBMIT/` seperti di bagian Kerja tim.

`snowball.py` mencatat situs sumber yang sudah diproses di `snowball_sudah.txt`, jadi putaran berikutnya hanya
memproses situs yang baru terverifikasi. `seeds.txt` bisa bentrok kalau dua orang menambah merek bersamaan.
Kalau terjadi konflik, cukup ambil semua baris dari kedua sisi.

### Kerja tim (4 orang: hasby, hammad, hanz, likdevsec)

1. **Data mentah per orang.** Tiap anggota menyimpan ke folder namanya sendiri (`2_DATA_MENTAH/hasby/`, dst.)
   lewat `--nama`. Karena tiap orang hanya mengubah folder miliknya, tidak ada konflik saat push.
   Domain yang sudah ditemukan anggota lain otomatis dilewati.
2. **Hasil akhir hanya oleh koordinator.** Koordinator `git pull`, menjalankan `finalize.py`
   (menggabungkan data semua anggota dan membuang duplikat), lalu push `1_HASIL_SIAP_SUBMIT/`.
   Anggota lain jangan mengubah folder ini, cukup `git pull`. Kalau mau verifikasi sendiri,
   arahkan ke `3_SCRIPT/out` (lihat Alur berulang).
3. **Perubahan kode lewat branch.** `git checkout -b nama-perubahan`, push, lalu buat Pull Request.
4. **Urutan kerja harian:** `git pull`, lalu jalankan pencari dengan `--nama <nama>`, lalu
   `git add 2_DATA_MENTAH/<nama> 3_SCRIPT/seeds.txt`, `git commit`, `git push`.
5. **Bagi tugas submit otomatis.** Koordinator menjalankan:

   ```
   python -I 3_SCRIPT/finalize.py --anggota hasby,hammad,hanz,likdevsec
   ```

   Hasilnya ada di `1_HASIL_SIAP_SUBMIT/4_PER_ANGGOTA/<nama>/kiriman_001.txt`, dan seterusnya. Satu file =
   satu kiriman (maksimal 20 link), tinggal salin ke form. Link dibagi bergiliran supaya semua anggota mulai dari
   prioritas tertinggi (NEW dulu), dan tidak ada link yang dikirim dua orang (duplikat dari tim sendiri juga
   dihitung Duplikat).
6. **Catat setiap kiriman.** Setelah mengirim, tandai supaya link itu tidak pernah dibagikan lagi
   walaupun koordinator menjalankan ulang `finalize.py`:

   ```
   python -I 3_SCRIPT/tandai_submit.py --nama hammad 1 2 3     # kiriman_001..003 sudah dikirim
   git add 5_SUDAH_DISUBMIT/hammad && git commit -m "submit hammad" && git push
   ```
7. **Bagi sumber pencarian, jangan mencari bersamaan dari satu WiFi.** Kuota urlscan dihitung per IP
   (100 pencarian/jam). Contoh pembagian:

   | Anggota | Tugas |
   |---|---|
   | hasby | `hunt.py` (urlscan) + koordinator `finalize.py` |
   | hammad | `crt.py` + `snowball.py` |
   | hanz | `commoncrawl.py --sites go.id,desa.id` |
   | likdevsec | `commoncrawl.py --sites ac.id,sch.id,or.id,ponpes.id` + tinjau `usulan_kata_kunci.txt` |

### Bagaimana tim tidak saling dobel

| Tahap | Cara mencegah dobel | Syarat |
|---|---|---|
| **Hunting** | Tiap pencari membaca database **semua** anggota (`2_DATA_MENTAH/*/`) dan melewati domain/URL yang sudah ada | `git pull` sebelum hunting dan `git push` setelahnya. Data yang belum di-push tidak terlihat oleh anggota lain |
| Dua orang menemukan link sama di waktu bersamaan (belum sempat pull) | Tidak dicegah saat hunting, tapi **tidak berbahaya**: `finalize.py` menggabungkan semua database lalu menyimpan satu entri per kunci lomba | Hanya membuang sedikit usaha |
| **Pembagian submit** | `finalize.py --anggota` memberi tiap link ke **tepat satu** anggota, dan ini divalidasi otomatis | Hanya **koordinator** yang menjalankan `finalize.py` ke `1_HASIL_SIAP_SUBMIT/`. Tiap orang hanya mengirim file miliknya |
| **Jalankan ulang selama minggu submit** | Link di `5_SUDAH_DISUBMIT/` dikeluarkan dari pembagian baru | Tiap anggota menjalankan `tandai_submit.py` dan push setelah mengirim. Setelah koordinator menjalankan ulang, **semua `git pull`** sebelum lanjut mengirim |
| **Pengaman terakhir** | `tandai_submit.py` memberi peringatan kalau ada link yang sudah dicatat anggota lain. Form IMPHNEN juga memberi tahu kalau link sudah diklaim | Baca peringatannya. Kalau form bilang "sudah diklaim", jangan kirim |

Progres `snowball_sudah.txt` dan `commoncrawl_sudah.txt` dicatat per anggota. Jadi kalau dua orang menjalankan
`commoncrawl.py` untuk akhiran yang sama, pekerjaannya terulang (hasilnya tetap tidak dobel). Itu sebabnya
sumbernya dibagi seperti tabel di atas.

### Menjelang submit (4–5 Des)

Jalankan ulang `hunt.py` lalu `finalize.py` **tanpa** `--pakai-cek-lama`. Situs judol cepat mati dan
berganti domain, sedangkan panitia membuka link saat menilai. Kandidat yang judulnya kuat tapi situsnya
mati dipisah ke `cadangan_situs_mati.txt` dan tidak disubmit (pakai `--ikut-mati` untuk menyertakannya
di urutan paling akhir).

`--pakai-cek-lama` memakai hasil cek di `detail_verifikasi.csv` tanpa membuka situs. Ini hanya untuk
menyusun ulang folder dengan cepat, bukan untuk persiapan submit.

### Link ber-path

Kalau halaman utama tidak menunjukkan konten judi tapi urlscan merekam path tertentu (misalnya situs sah
yang diretas dan disisipi judol di satu halaman), `finalize.py` mengecek URL ber-path itu dan mengirimnya.
Halaman utama situs seperti itu terlihat normal dan berpeluang Ditolak.

API key urlscan.io (opsional, gratis) memberi kuota lebih besar:

```
$env:URLSCAN_API_KEY="isi-key"       # PowerShell
```

## Catatan

- Deteksi berbasis kata kunci. Hasil pinjol perlu ditinjau manual sebelum dipakai, dan tidak ikut
  `URUTAN_SUBMIT.txt` maupun `4_PER_ANGGOTA`. Banyak di antaranya calo gadai BPKB, yang belum tentu pinjol ilegal.
- `finalize.py` membuka tiap kandidat langsung dari koneksimu. Kalau DNS ISP memblokir situs judi
  (Internet Positif), banyak situs akan terbaca "mati". Pakai DNS publik atau DoH supaya hasilnya akurat.
- Repo ini harus tetap **private** sampai submit selesai, supaya daftar NEW tidak diambil tim lain.
- Sumber blocklist: [arfshl/anti-gambling-domains](https://github.com/arfshl/anti-gambling-domains), [hagezi/dns-blocklists](https://github.com/hagezi/dns-blocklists), [azzandwi1/identifying-indonesian-gambling-websites...](https://github.com/azzandwi1/identifying-indonesian-gambling-websites-using-multimodal-late-fusion-technique).
