<div align="center">

```text
  _            _    _    ____   ____ ___ ___
 | |_   _  ___(_)  / \  / ___| / ___|_ _|_ _|
 | | | | |/ __| | / _ \ \___ \| |    | | | |
 | | |_| | (__| |/ ___ \ ___) | |___ | | | |
 |_|\__,_|\___|_|_/   \_\____/ \____|___|___|
             by @lucians.ascii
```

**Studio animasi ASCII art berwarna real-time berbasis Python** (`pygame` + `numpy` + `opencv-python` + `pillow`) dengan dukungan jendela interaktif, playback ANSI true-color di terminal, dan ekspor headless MP4 H.264 loop mulus untuk **Instagram Feed (`1080×1080`)** dan **Reels (`1080×1920`)**.

</div>

---

## Showcase Karya

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/previews/sunset_meadow.jpg" alt="Sunset Meadow ASCII Motion" width="100%" />
      <br />
      <strong>1. Sunset Meadow</strong> (<code>lucians-ascii-motion/main.py</code>)
      <br />
      <sub>Senja berkabut dengan awan parallax dua lapis, pesawat siluet dengan lampu berkedip, hembusan rambut/pohon/rumput berbasis masker, mode terminal ANSI (<code>--terminal</code>), serta ekspor loop mulus IG Feed &amp; Reels.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/previews/cat_street.jpg" alt="7-Cat Afternoon Street ASCII Motion" width="100%" />
      <br />
      <strong>2. 7-Cat Afternoon Street</strong> (<code>lucians-ascii-motion/cat_room.py</code>)
      <br />
      <sub>Jalanan sore nuansa film 35mm format 1:1 dengan 7 kucing animasi (termasuk Evil Larry yang mengintip dari balik batang pohon), kanopi pohon bergoyang, berkas cahaya matahari diagonal, daun berguguran, dan ekspor loop 30 detik IG Feed &amp; Reels.</sub>
    </td>
  </tr>
</table>

---

## Struktur Repositori

```text
luciASCII/
├── docs/
│   └── previews/                 # Gambar preview ringan (720x720) untuk README
│       ├── sunset_meadow.jpg
│       └── cat_street.jpg
└── lucians-ascii-motion/
    ├── main.py                   # Scene 1: Sunset Meadow + ANSI terminal + exporter IG
    ├── cat_room.py               # Scene 2: 7-Cat Afternoon Street (1:1 Feed & Reels)
    ├── config.py                 # Konfigurasi grid, ramp karakter, color grading, dan path
    ├── requirements.txt          # Dependensi Python
    ├── README.md                 # Dokumentasi teknis modul & masker manual
    ├── src/
    │   ├── renderer.py           # Vectorized ASCII glyph renderer & true-color grading
    │   ├── effects.py            # Efek animasi berbasis masker & hembusan angin
    │   ├── masks.py              # Generator & loader masker otomatis / manual PNG
    │   ├── particles.py          # Partikel cahaya & butiran film
    │   └── hud.py                # Overlay HUD terminal transparan
    ├── tools/
    │   └── make_masks.py         # Tool ekspor masker otomatis ke assets/masks/*.png
    ├── assets/                   # Foto referensi & sprite GIF kucing
    └── output/                   # Hasil ekspor video/screenshot lokal (di-ignore Git)
```

---

## Instalasi

```bash
git clone https://github.com/luciaans/luciASCII.git
cd luciASCII/lucians-ascii-motion

python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

---

## Cara Menjalankan & Ekspor Video

Jalankan perintah berikut dari dalam direktori `lucians-ascii-motion/`:

### 1. Sunset Meadow (`main.py`)

```bash
# Jalankan jendela interaktif
python main.py

# Playback live true-color ANSI langsung di terminal
python main.py --terminal

# Ekspor headless MP4 H.264 loop mulus untuk IG Feed (1080x1080)
python main.py --cols 270 --fps 30 --seconds 10 --loop --export output/sunset_feed.mp4

# Ekspor headless MP4 H.264 loop mulus untuk IG Reels (1080x1920)
python main.py --cols 270 --fps 30 --seconds 10 --loop --reels --export output/sunset_reels.mp4
```

### 2. 7-Cat Afternoon Street (`cat_room.py`)

```bash
# Jalankan jendela interaktif
python cat_room.py

# Ekspor headless MP4 H.264 loop mulus 30 detik untuk IG Feed (1080x1080)
python cat_room.py --cols 270 --fps 30 --seconds 30 --export output/cat_street_feed_30s.mp4

# Ekspor headless MP4 H.264 loop mulus 30 detik untuk IG Reels (1080x1920)
python cat_room.py --cols 270 --fps 30 --seconds 30 --reels --export output/cat_street_reels_30s.mp4
```

---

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

---

## Alur Menambah Karya ASCII Baru

1. Simpan aset latar (foto/ilustrasi) dan sprite GIF/PNG ke dalam `lucians-ascii-motion/assets/`.
2. Buat skrip scene baru di `lucians-ascii-motion/` (mengikuti pola `cat_room.py`) dengan memanfaatkan `AsciiRenderer`, `TerminalHud`, serta `_open_mp4_writer` / `_frame_for_reels` agar langsung mendukung ekspor IG Feed & Reels.
3. Simpan hasil render berat di `lucians-ascii-motion/output/` (otomatis diabaikan Git), lalu ambil satu thumbnail ringan ke `docs/previews/`.
4. Tambahkan preview dan perintah CLI karya baru ke tabel Showcase di `README.md`, lalu commit dan push ke GitHub.

---

<div align="center">
  <sub>by Lucians (<strong>@lucians.ascii</strong>)</sub>
</div>
