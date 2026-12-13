# Boring Notch untuk Kali Linux

RC3 memakai Python, GTK 3 dan GTK Layer Shell pada **KDE Plasma 6 Wayland**. Belum diuji pada sesi XFCE atau X11 sebagai desktop utama.

## Tampilan saat musik diputar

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
apt-get -s install git python3 python3-gi gir1.2-glib-2.0 libgtk-3-0t64 libgtk-layer-shell0 libcairo2 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 libgstreamer-plugins-base1.0-0 pulseaudio-utils libnotify-bin
```

2. Jika ada paket yang belum terpasang, gunakan `sudo apt install` hanya untuk paket tersebut. Periksa perubahan yang diajukan APT sebelum melanjutkan. Pastikan sesi systemd pengguna, D-Bus, dan PulseAudio atau PipeWire dengan pipewire-pulse aktif.

3. Simpan proyek di lokasi permanen. Jalankan perintah berikut tanpa sudo.

```bash
git clone https://github.com/Irzox24/boring-notch-kali.git
cd boring-notch-kali
bash install.sh --dry-run && bash install.sh
bash rc3/manage.sh doctor
```

Gunakan **install.sh di folder utama**. Skrip di dalam rc3 untuk perpindahan versi lokal memerlukan instalasi dan cadangan RC2-A. Instalasi pertama mendaftarkan layanan audio dan antarmuka systemd pengguna, entri menu, serta autostart. Jangan pindahkan folder setelah instalasi. Bila ada salinan yang sudah dikelola, periksa dari folder instalasi lama terlebih dahulu.

## Pemakaian

Arahkan kursor ke notch untuk membuka dashboard. Klik untuk menyematkannya. Klik kanan menutup antarmuka. Buka lagi dari menu aplikasi atau jalankan `bash rc3/manage.sh start`. Atur autostart di **Settings → General**. **Motion** mengatur animasi, sedangkan **Style** mengatur warna, visualizer dan tampilan ringkas.

Timer fokus berjalan selama aplikasi terbuka. File Shelf menyimpan referensi ke berkas asli. Kalender lokal membaca `~/.config/boring-notch/calendar.ics` pada konfigurasi standar.

## Menghapus integrasi

Jalankan dari folder utama sebelum menghapus atau memindahkan proyek.

```bash
bash rc3/manage.sh uninstall
```

Pengaturan, kalender dan data Shelf tetap tersimpan. Untuk pengujian dan catatan privasi, lihat [README](../README.md). Untuk mencoba versi lama dalam lingkungan terpisah, baca [riwayat](../HISTORY.md).
