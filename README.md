# DMD (Digital Microplastic Detector) - versi Python online

Aplikasi web yang bisa dibuka di HP (Android dan iPhone) lewat peramban. Foto dianalisis di server oleh Python.
Bank data referensi disimpan di server, jadi dipakai bersama oleh semua pengguna.

Made by Niki harjilah

## A. Coba di komputermu dulu (5 menit)

1. Pasang Python 3.10 atau lebih baru dari python.org. Saat memasang, centang "Add Python to PATH".
2. Ekstrak zip ini. Klik dua kali `JALANKAN_DMD_ONLINE.bat` (Windows).
   Cara lain, di terminal dalam folder ini:
   ```
   pip install -r requirements.txt
   streamlit run app.py
   ```
3. Peramban terbuka di http://localhost:8501. Jika tidak, buka alamat itu sendiri.
4. Dari HP di Wi-Fi yang sama, buka alamat "Network URL" yang tampil di terminal.
   Kamera HP hanya bisa dipakai lewat alamat https (lihat bagian B). Di jaringan lokal, pakai "Pilih dari galeri".

## B. Taruh online agar semua orang bisa memakai

Cara paling mudah dan gratis: Streamlit Community Cloud.

1. Buat akun di github.com, buat repositori baru, lalu unggah seluruh isi folder ini (jangan unggah `data/bank.db`).
2. Buka share.streamlit.io, masuk dengan GitHub, pilih "Create app", pilih repositori tadi, berkas utama `app.py`, lalu Deploy.
3. Di Settings > Secrets aplikasi, isi: `ADMIN_PASSWORD = "kata-sandi-kamu"` (untuk menghapus entri dan memulihkan cadangan).
4. Bagikan tautan https aplikasi. Kamera HP berfungsi karena alamatnya https.

Catatan penting soal bank data di layanan gratis:
- Penyimpanan layanan gratis bisa direset saat aplikasi dimulai ulang atau diperbarui, sehingga bank bisa kosong lagi.
  Dua pengaman: (1) unduh cadangan rutin di halaman Bank data > Admin, lalu pulihkan jika kosong;
  (2) taruh foto referensi pentingmu di folder `bank_data/` di repositori, karena dibaca otomatis saat bank kosong.
- Untuk bank yang benar-benar permanen, pakai hosting yang punya disk tetap (mis. server pribadi atau layanan dengan volume
  tetap), lalu atur variabel `DMD_DB` ke lokasi berkas di disk itu, mis. `DMD_DB=/data/bank.db`.
- Aplikasi di layanan ini bisa dibuka siapa saja yang punya tautan. Jika kamu tidak ingin tampil di pencarian atau ingin
  membatasi pengguna, atur aplikasi menjadi privat di menu Share milik Streamlit dan undang penggunanya. Aku belum bisa
  memeriksa batas paket gratisnya, jadi cek di sana.

## C. Cara pakai

1. Halaman utama: ambil foto atau pilih dari galeri.
2. Buka "Pengaturan foto dan skala": pilih kurkumin, Nile Red, atau latar terang, dan isi lebar bidang foto yang sebenarnya (mm).
   Nilai awal 3 mm hanya contoh dan menentukan ukuran partikel.
3. Halaman hasil: jumlah, bentuk, warna, ukuran, diagnosis, dan kemiripan dengan bank data. Tombol kembali ada di atas dan bawah.
4. Menambah referensi: dari halaman hasil ("Jadikan foto ini referensi") atau halaman Bank data (sampai 8 foto sekaligus).
   Foto langsung dianalisis dan langsung dipakai pembanding oleh semua pengguna.

## D. Admin dan mutu bank

- Siapa pun bisa menambah referensi. Label yang salah merusak diagnosis semua orang. Sebarkan tautan hanya ke orang yang kamu percaya.
- Hapus entri, pulihkan cadangan, dan unduh cadangan ada di Bank data > Admin. Hapus dan pulihkan butuh kata sandi admin;
  tanpa `ADMIN_PASSWORD` di server, fitur itu mati.
- Yang tersimpan di server: pratinjau kecil 160 px dan angka ukuran, bentuk, serta rasio partikel. Foto asli tidak disimpan.
  (Foto yang kamu unggah dikirim ke server untuk dianalisis.)

## E. Batasan yang jujur

- Hasil adalah penapisan awal. Jenis plastik tidak bisa dipastikan dari foto; itu hanya dugaan dari bentuk dan ukuran.
- Aplikasi belum divalidasi dengan sampel nyata. Lakukan validasi (kalibrasi skala, pengulangan, blanko, perolehan kembali)
  sebelum angkanya dipakai sebagai data.
- Kemiripan bank dihitung dari sebaran bentuk, ukuran, dan kebulatan. Bukan kepastian.
- Kurkumin sebagai pewarna plastik baru punya bukti awal (PE) dan perlu dibuktikan lewat eksperimenmu.

## Isi folder

- `app.py` tampilan Streamlit
- `dmd_core.py` algoritma analisis foto
- `bank.py` bank data bersama (SQLite)
- `requirements.txt`, `.streamlit/config.toml`, `JALANKAN_DMD_ONLINE.bat`
