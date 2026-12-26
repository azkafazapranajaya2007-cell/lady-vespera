# Lady Vespera

*Protokol Kontrak Kelima* — game Interactive Fiction (teks murni berbasis terminal) yang dibangun dengan **100% Python 3 Standard Library**. Tanpa engine berat, tanpa dependency eksternal, tanpa instalasi ribet.

## Fitur
- Narasi bercabang (INPUT -> VALIDATION -> PROCESS -> OUTPUT) dengan sistem stats, flags, dan items
- 10 Ending Utama dengan Galeri Ending permanen (progress.json)
- Animasi ketik + Fast-Tap (tekan Space/Enter/tombol apa pun untuk langsung lompat teks, atau ketik f untuk toggle mode cepat)
- Multi-Slot Save (Slot 1-3), riwayat dialog (b), dan ekspor transkrip (e)
- Auto-restart setelah tamat (Main Lagi, Muat Save, atau kembali ke Menu Utama)
- Ringan dan jalan offline di terminal mana pun

## Cara Menjalankan

    git clone https://github.com/azkafazapranajaya2007-cell/lady-vespera.git
    cd lady-vespera
    python3 engine.py

Untuk langsung melewati animasi ketik sejak awal:

    python3 engine.py --fast

(Pengguna Windows CMD/PowerShell bisa ganti python3 menjadi python.)

## Kontrol di Dalam Game
- 1, 2, 3, ... : Memilih cabang cerita
- f : Toggle mode cepat (ON/OFF animasi ketik)
- s / l : Simpan / Muat slot (1-3)
- i : Cek status (stats, flags, items)
- b : Lihat riwayat perjalanan
- e : Ekspor transkrip ke log_cerita.txt
- m / q : Kembali ke Menu Utama / Keluar

Dibuat oleh Azka Faza Pranajaya (https://github.com/azkafazapranajaya2007-cell)
