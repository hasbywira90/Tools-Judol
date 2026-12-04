# Panduan submission Hackathon 303 (format seed + claims.json + dossier PDF)

Dasar aturan: **Deck Technical Meeting (revisi)**, dipakai untuk semua hal yang bertentangan dengan handbook, serta
**Handbook Peserta v1.0** untuk format dan penilaian.

## Jadwal

**Submit: Minggu, 6 Desember 2026, 00.01 sampai 23.59 WIB.** Tidak ada perpanjangan.

- `found_at` maksimal **24 jam** sebelum submit. Artinya `bukti.py` **wajib dijalankan pada hari H**, bukan sebelumnya.
- Jeda **5 menit** antar-submission baru per tim. Menambah atau memperbarui bukti tidak memotong jeda, maksimal 5 kali per submission.
- **60** submission pertama mendapat poin penuh. Setelah itu poin dikali 0,5.

## Sekali saja (persiapan)

```powershell
pip install -r requirements.txt                    # pypdf, Pillow
Copy-Item 6_SUBMISSION\tim.contoh.json 6_SUBMISSION\tim.json   # lalu isi team & contact (email ketua)
$env:NETRA_API_KEY="isi-key"                       # dari dashboard imphnen. JANGAN ditulis ke file/repo, jangan dibagikan ke luar tim ([DQ])
python -I 3_SCRIPT/h303/netra.py --tes             # harus membalas "siap"
python -I 3_SCRIPT/h303/tes_h303.py                # tes unit
```

Matikan **auto-hide taskbar** (Settings > Personalization > Taskbar) supaya jam sistem ikut terekam di screenshot.

## Pilih seed (awal hari H, sekali)

```powershell
git pull
python -I -u 3_SCRIPT/h303/pilih_seed.py --cek 30 --anggota hasby,hammad,hanz,likdevsec
```

Hasilnya `6_SUBMISSION/_antrian_seed.csv`: **satu seed per operator**, diurutkan menurut potensi poin. Faktor yang
dihitung: banyaknya domain, yang masih hidup, status NEW, domain bermerek milik sendiri (bukan situs sah yang diretas
atau subdomain pages.dev), hasil cek langsung, dan adanya link alternatif. Operator yang sudah ada di log submission
otomatis dibuang. Kolom `anggota` membagi siapa menyiapkan seed yang mana.

- Hanya **4 klaster pertama** yang dihitung penuh. Jadi 4 operator teratas yang paling penting: kerjakan dengan teliti.
- Jangan submit dua seed dari operator yang sama (farming, 9.2 #12). Tambahkan domain lainnya ke klaster lewat `klaster.py`.

## Per seed (satu submission)

```powershell
python -I -u 3_SCRIPT/h303/bukti.py   <domain>      # ±1-3 menit; jangan sentuh mouse saat Edge muncul
python -I -u 3_SCRIPT/h303/klaster.py <domain>      # pivot klaster + timeline rotasi (±3-10 menit)
#   cek 6_SUBMISSION/<domain>/bukti.json & ss/*.png; isi manual.json bila ada data manual (lihat bawah)
python -I    3_SCRIPT/h303/dossier.py  <domain>     # -> dossier.pdf + claims.json
python -I    3_SCRIPT/h303/validasi.py <domain>     # 0 FAIL = boleh submit; baca semua WARN
python -I    3_SCRIPT/h303/log_submit.py cek <domain>   # jeda 5 menit, kuota, klaster beririsan, PDF dobel
```

Unggah ke dashboard: **seed domain**, `claims.json`, dan `dossier.pdf`. **Langsung setelah berhasil**:

```powershell
python -I 3_SCRIPT/h303/log_submit.py catat <domain> --id <submission-id> --oleh <nama>
git add 6_SUBMISSION/_log_submit.json; git commit -m "submit <domain>"; git push
```

Untuk memperbarui bukti, isi `submission_id` di `manual.json`, jalankan ulang `dossier.py` + `validasi.py`, unggah,
lalu `log_submit.py update <domain>` (maks 5x). Karena akun tim cuma satu, sebaiknya **satu orang yang menekan submit**.
Anggota lain menyiapkan folder seed, lalu mengirimkannya ke pengirim itu. Dengan begitu jeda 5 menit dan log tidak bentrok.

### Klaster (`klaster.py`)

Pivot pasif dari sumber publik:
- **arsip urlscan**: scan lain yang memuat favicon yang sama persis (SHA-256) atau judul halaman yang sama;
- **data kandidat tim**: token merek atau judul yang sama;
- **crt.sh**, opsional dengan `--crt`.

Setiap kandidat hanya di-GET halaman utamanya, lalu diuji dengan aturan anggota yang sama dengan `bukti.py`. Nama
mirip saja tidak pernah cukup. Contoh uji: `visabet88-hoki.com` naik dari 4 ke 44 domain (semua berbagi favicon + ID
GA4/GTM/LiveChat), sehingga KLASTER_10 dan KLASTER_DOSSIER bisa diklaim.

**KLASTER_DOSSIER** (timeline rotasi + peta jaringan + arsip) hanya diklaim kalau *setiap* domain klaster punya tanggal
(registrasi/scan/snapshot pertama) **dan** permalink arsip. Domain yang kurang ditampilkan di konsol. Ada dua pilihan:
- `klaster.py <domain> --arsip`: menyimpan domain itu ke Wayback (dan urlscan bila ada key). URL-nya keluar ke layanan publik.
- Keluarkan domain itu lewat `kecualikan_anggota_klaster` di `manual.json`.

Cap 20 poin per klaster: klaster besar biasanya sudah mencapai 20 dari item EVID + LINK_ALT + KLASTER_*.

`--arsip` pada `bukti.py` mengirim scan baru ke urlscan.io (perlu `$env:URLSCAN_API_KEY`) dan menyimpan snapshot ke
Wayback. Ini membuat permalink arsip yang segar untuk EVID_ACTIVE. Konsekuensinya, URL tersebut dikirim ke layanan publik.

## Apa yang diklaim otomatis (hanya kalau buktinya ada)

| Item | Syarat di tools |
|---|---|
| EVID_BASIC | HTTP aktif + screenshot halaman utama |
| EVID_ACTIVE | header + IP + ASN + permalink arsip (urlscan/Wayback) |
| EVID_FINGERPRINT | ≥3 dari: registrar, CDN, hosting/ASN, server/teknologi |
| EVID_KEYWORD | ≥3 kelompok elemen judol, dikutip **persis** dari respons mentah |
| LINK_ALT | ≥2 mirror hidup & judol yang ditautkan halaman link alternatif / tombol login-daftar |
| KLASTER_SIG1/SIG2 | sinyal bersama. SIG2 = tiap anggota punya ≥2 kelas, minimal 1 kuat |
| KLASTER_3 / KLASTER_10 | ≥3 / ≥10 domain terverifikasi (dedup eTLD+1) |
| ADS_NETWORK / ADS_AUDIT / ADS_STORE | jaringan iklan / ≥2 jenis pelacak ber-ID / link APK atau Play Store yang aktif |
| LEGAL_CLAIM | klaim lisensi yang menyebut lembaga, atau ≥2 jenis klaim legal |
| PAY_* , ACT_* | **hanya dari `manual.json`** (lihat bawah) |
| DEEP_* | **tidak pernah**. Deck TM: alur pasif, tanpa uji celah atau akses |

Kelas sinyal kuat: deklarasi situs (ditautkan sebagai link alternatif), favicon mmh3, ID pelacak, SAN sertifikat.
Kelas sinyal lemah (tidak pernah berdiri sendiri): NS pair/IP, pola nama, tema judul.

## Isian manual (`6_SUBMISSION/<domain>/manual.json`)

Hapus baris `"_contoh": true` di entri yang kamu isi. Screenshot taruh di `ss/`.

- **pembayaran**: hanya yang **terpampang publik** di halaman deposit **tanpa login/daftar akun**. Butuh nomor, atas nama, dan screenshot.
  - Bank → PAY_BANK, E-wallet → PAY_EWALLET, QRIS (NMID di `nomor`) → PAY_QRIS.
  - Saran ekstraksi AI ada di `bukti.json > ai.pembayaran`. Tidak diklaim sebelum kamu konfirmasi dan isi sendiri.
- **va_prefix** → PAY_VA (prefix + payment gateway + dasar + screenshot).
- **tindakan** → ACT_TICKET / ACT_ADUAN / ACT_ACK / ...
  - Wajib diisi: `ref_id` **persis seperti di sumbernya**, `waktu` ISO, dan screenshot konfirmasi.
  - Hanya yang poinnya tertinggi yang diklaim (milestone).
  - Memalsukan tiket = **[DQ]**. Waktu tiket tidak boleh setelah waktu submit.
  - Kontak abuse registrar ada di `bukti.json > rdap.abuse_email`.
- **kategori**: isi kalau perlu override (`judol` / `penipuan` / `ilegal_lain` / `tidak_yakin`). Kalau ragu, `tidak_yakin` (FAQ 13.11).
- **ringkasan**: tinjau draf, lalu set `"ringkasan_ditinjau": true`.
- **kecualikan_item** / **kecualikan_anggota_klaster**: buang klaim atau anggota yang kamu ragukan.
- **layar_manual**: ganti screenshot otomatis dengan screenshot buatanmu (bar URL + jam terlihat).

## Jangan

- Kirim domain mati/parkir/non-judol (−2 per temuan, 3x = DQ). `bukti.py` menolak situs mati, `validasi.py` mengecek ulang.
- Pakai ulang screenshot untuk domain lain (tools mendeteksi hash yang sama).
- Mendaftarkan banyak subdomain satu operator sebagai seed terpisah (farming). Pilih satu seed per operator, mirror masuk `cluster_claim`.
- Pakai model AI selain Netra untuk memproses bukti (deck: model lain atau tanpa jejak = diskualifikasi).
- Biarkan AI memutuskan klaim. Tools memutuskan klaim dengan aturan, AI hanya membantu.
- Cantumkan NIK, nomor HP pribadi, atau kredensial (`validasi.py` memindai PDF).
- Mengedit dossier setelah submit untuk "memperbaiki citra" ([KOREKSI]). Pakai fitur tambah bukti.

## Setelah submit

Fase audit 6–14 Des: **balas email/WA panitia dalam 2x24 jam** (tidak membalas = DQ).
Kalau masuk Top 20: daftar tools, write-up 500–1500 kata, dan feedback dalam 3x24 jam.
Bahan write-up: `bukti.json`, `_log_ai.jsonl`, dan bagian Metode di dossier.
