# Boring Notch untuk Kali Linux

[**v1.0.0**](https://github.com/Irzox24/boring-notch-kali/releases/tag/v1.0.0) memakai Python, GTK 3 dan GTK Layer Shell pada **KDE Plasma 6 Wayland**. Belum diuji pada sesi XFCE atau X11 sebagai desktop utama.

## Lirik otomatis

Putar lagu di Spotify Desktop, lalu pilih **Lirik** di bawah sampul album. Baris aktif mengikuti posisi pemutaran. Teks panjang dibagi ke beberapa baris atau halaman. Pilih **Kalender** untuk menghentikan pencarian baru.

![Contoh animasi lirik dengan teks simulasi](lyrics.gif)

Lirik nonaktif secara bawaan. Selama panel Lirik dipilih, termasuk saat notch mengecil, aplikasi dapat mengirim judul, artis, dan durasi lagu ke [LRCLIB](https://lrclib.net/) lewat HTTPS. Hasil disimpan sementara di memori. Sebagian lagu hanya memiliki teks biasa atau belum tersedia.

## Tampilan saat musik diputar

Tiga gambar dari RC3 berikut memperlihatkan tahapan animasi yang tetap ada di v1.0.0.

**Dashboard terbuka** · Arahkan kursor ke notch untuk melihat sampul album, kontrol musik, spektrum audio, baterai, dan kalender.

![Dashboard saat memutar VOID oleh hbrp](dashboard.png)

**Bar musik** · Saat kursor menjauh, dashboard merapat hingga setinggi notch kecil. Judul dan artis tetap sejajar selama 1,2 detik.

![Bar musik selebar dashboard dengan judul dan artis dalam satu baris](playback-strip.png)

**Notch ringkas** · Kedua sisi merapat tanpa mengubah ukuran sampul dan spektrum.

![Notch ringkas dengan sampul, judul lagu, dan spektrum audio](compact.png)

## Instalasi pertama

1. Buka Konsole sebagai pengguna biasa. Periksa sesi dan lakukan simulasi dependensi.

```bash
echo "$XDG_CURRENT_DESKTOP / $XDG_SESSION_TYPE"
apt-get -s install git curl librsvg2-common python3 python3-gi gir1.2-glib-2.0 libgtk-3-0t64 libgtk-layer-shell0 libcairo2 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 libgstreamer-plugins-base1.0-0 pulseaudio-utils libnotify-bin
```

2. Jika ada paket yang belum terpasang, gunakan `sudo apt install` hanya untuk paket tersebut. Periksa perubahan yang diajukan APT sebelum melanjutkan. Pastikan sesi systemd pengguna, D-Bus, dan PulseAudio atau PipeWire dengan pipewire-pulse aktif.

3. Simpan proyek di lokasi permanen. Jalankan perintah berikut tanpa sudo.

```bash
git clone --branch v1.0.0 --depth 1 https://github.com/Irzox24/boring-notch-kali.git
cd boring-notch-kali
```

Jika sudah mengunduh arsip rilis, cukup ekstrak ke lokasi permanen. Dari folder utama hasil ekstraksi atau kloning, jalankan

```bash
bash install.sh --dry-run && bash install.sh
bash app/manage.sh doctor
```

Installer mendaftarkan layanan audio dan antarmuka systemd pengguna, entri menu, serta autostart. Jangan pindahkan folder setelah instalasi.

### Pindah dari RC3

Installer akan berhenti jika menemukan instalasi lain. Jalankan `bash rc3/manage.sh uninstall` dari folder **RC3 lama** sebelum memasang v1.0.0 di folder terpisah. Simpan salinan lama jika perlu kembali. Untuk versi lain, ikuti prosedur penghapusan dari versi tersebut.

## Pemakaian

Arahkan kursor ke notch untuk membuka dashboard. Klik untuk menyematkannya. Klik kanan menutup antarmuka. Buka lagi dari menu aplikasi atau jalankan `bash app/manage.sh start`. Atur autostart di **Settings → General**. **Motion** mengatur animasi, sedangkan **Appearance** mengatur ukuran dan posisi. Bahasa Indonesia tersedia di **General**.

- **Notifikasi → Aplikasi** mengatur penerimaan notifikasi desktop dan privasi isi pesan. Penerimaan aktif secara bawaan. Notch menyaring duplikat saat Spotify berganti lagu.
- **Fitur** menyediakan Pomodoro, monitor sistem, dan opsi sembunyikan saat layar penuh. Indikator volume, mikrofon, mute, kecerahan, lampu keyboard dan mode pesawat bergantung pada perangkat. Installer membiarkan pengaturan indikator bawaan Plasma tetap seperti semula.
- Jam siaga memakai Sans dan ikon gelombang jika font dan logo ROG tidak tersedia secara lokal. Keduanya tidak disertakan dalam paket.
- Visualizer memproses audio keluaran di memori. Proses lokal lain dapat mengakses data pemutaran melalui port 18742. Sampul dapat diunduh dari alamat yang disediakan pemutar.

Timer fokus berjalan selama aplikasi terbuka. File Shelf menyimpan referensi ke berkas asli. Kalender lokal membaca `~/.config/boring-notch/calendar.ics` pada konfigurasi standar.

## Menghapus integrasi

Jalankan dari folder utama sebelum menghapus atau memindahkan proyek.

```bash
bash app/manage.sh uninstall
```

Pengaturan, kalender dan data Shelf tetap tersimpan. Untuk pengujian dan catatan privasi, lihat [README](../README.md). Untuk mencoba versi lama dalam lingkungan terpisah, baca [riwayat](../HISTORY.md).
