# lucians-ascii-motion

> Dokumentasi utama studio dan galeri preview tersedia di [../README.md](../README.md).

Engine animasi ASCII art berwarna real-time berbasis Python (`pygame` + `numpy` + `opencv-python` + `pillow`) dengan dua karya utama: **Sunset Meadow** (`main.py`) dan **7-Cat Afternoon Street** (`cat_room.py`).

## Fitur Utama

- **Renderer ASCII Vectorized (`src/renderer.py`)**: glyph atlas dirender sekali lewat `pygame.font`, lalu dikomposit per frame dengan NumPy + OpenCV dalam mode true-color (`bg`/`fg`) maupun mode klasik (`C`).
- **Sunset Meadow (`main.py`)**: masker float `0..1` untuk `sky`, `plane`, `figure`, `hair`, `trees`, dan `grass`, lengkap dengan awan parallax dua lapis, lampu pesawat berkedip, hembusan angin, mode `--terminal` (true-color ANSI), dan ekspor `--loop` mulus.
- **7-Cat Afternoon Street (`cat_room.py`)**: adegan jalanan sore 35mm format 1:1 dengan 7 kucing animasi (termasuk Evil Larry yang mengintip dari balik batang pohon), goyangan kanopi pohon, berkas cahaya matahari diagonal, daun berguguran, serta penskalaan loop otomatis agar durasi panjang (misal `--seconds 30`) tetap menjaga kecepatan animasi.
- **Ekspor Headless IG Feed & Reels**: ekspor `.mp4` H.264 native (`1080×1080` pada `--cols 270`, atau `1080×1920` dengan `--reels`) dan `.gif` (`main.py`) tanpa membuka jendela.

## Instalasi

```bash
cd lucians-ascii-motion
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

## Cara Menjalankan

```bash
# Scene 1: Sunset Meadow
python main.py
python main.py --terminal
python main.py --cols 220 --fps 30

# Scene 2: 7-Cat Afternoon Street
python cat_room.py
python cat_room.py --cols 270 --fps 30
```

## Kontrol Keyboard

| Tombol | Fungsi |
|---|---|
| `SPACE` | Pause / lanjutkan animasi |
| `UP` / `DOWN` | Naikkan / turunkan kecepatan awan (`main.py`) |
| `LEFT` / `RIGHT` | Kurangi / tambah jumlah partikel (`main.py`) |
| `M` | Tampilkan / sembunyikan debug view masker (`main.py`) |
| `C` | Toggle mode warna true-color vs mode klasik |
| `H` | Sembunyikan / tampilkan HUD |
| `S` | Simpan screenshot ke `output/` |
| `R` | Mulai / hentikan rekaman video MP4 ke `output/` |
| `ESC` | Keluar |

## Cara Ganti Foto & Edit Masker Manual (`main.py`)

1. Ganti file `assets/reference.jpg` dengan foto baru, atau jalankan dengan `--image path/ke/foto.jpg`.
2. Untuk mengedit masker manual, ekspor masker otomatis ke PNG:
   ```bash
   python tools/make_masks.py
   ```
3. Edit file grayscale di `assets/masks/` (`sky.png`, `plane.png`, `figure.png`, `hair.png`, `trees.png`, `grass.png`). Putih (`255`) = bergerak penuh, hitam (`0`) = diam.
4. Jalankan ulang `python main.py`. Jika file `assets/masks/<nama>.png` ada, program otomatis memakainya.

## Cara Ekspor Video & GIF

Ekspor headless (tanpa membuka jendela):

```bash
# Sunset Meadow - IG Feed (1080x1080) & IG Reels (1080x1920) loop mulus
python main.py --cols 270 --fps 30 --seconds 10 --loop --export output/sunset_feed.mp4
python main.py --cols 270 --fps 30 --seconds 10 --loop --reels --export output/sunset_reels.mp4

# Sunset Meadow - GIF
python main.py --export output/lucians.gif --seconds 6

# 7-Cat Afternoon Street - IG Feed (1080x1080) & IG Reels (1080x1920) 30 detik
python cat_room.py --cols 270 --fps 30 --seconds 30 --export output/cat_street_feed_30s.mp4
python cat_room.py --cols 270 --fps 30 --seconds 30 --reels --export output/cat_street_reels_30s.mp4
```

## Kredit

by Lucians (@lucians.ascii)
