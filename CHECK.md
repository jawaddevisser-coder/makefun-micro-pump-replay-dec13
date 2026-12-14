# CHECK — hasil tes lokal

## Tes protokol gaya grader (sintetik)

Input sintetik hello → 43 batch → done: satu koin real reserve 10 SOL,
harga naik moderat (semua trade buy), lalu posisi terisi dan harga
melonjak melewati take-profit.

- Dijalankan dari salinan read-only, sebagai user `nobody`, cwd `/`,
  `PYTHONHASHSEED=0 python3 -P -s main.py`, dua kali.
- Kedua run exit 0, output byte-identical (`cmp` bersih), 43 reply
  (satu per batch).
- Order yang keluar persis dua: buy 0,1 SOL (target 0,20 dibatasi cap 1%
  real reserve) saat momentum memenuhi syarat, lalu sell seluruh token
  saat take-profit tercapai.

## Grade-local dev (kit resmi, dataset src-calib 128.058 event)

Driver `process` (docker tidak tersedia di mesin ini; python3.12 dipakai
sebagai pengganti python3.13 — shim dan bot murni stdlib). Dua eksekusi,
L1 regrade reproduced byte for byte. Iterasi parameter:

| Versi | Net PnL dev | Round trip | Win rate | Max DD | Fee total |
| --- | --- | --- | --- | --- | --- |
| v1 momentum +3–45%, TP30/SL16 | −0,631 SOL | 189 | 31,2% | 7,3% | 0,402 SOL |
| v2 entry dini +1,5–18%, buy-share 65%, cooldown | −0,278 SOL | 82 | 31,7% | 4,4% | 0,209 SOL |
| v3 (final) TP35, trailing 15/5, timeout 1200 | −0,169 SOL | 68 | 27,9% | 2,8% | 0,176 SOL |

Hasil final apa adanya: net PnL dev **−0,168916893 SOL** (return −1,69%,
interval 90% −0,663 s.d. +0,257 SOL), 131 fills di 68 koin, guardrail
terpenuhi (68 mint round trip ≥ 0,01 SOL, drawdown 2,77% ≤ 50%). Dev
negatif berarti di jendela dev bot belum mengalahkan hold-cash; parameter
dipilih dari arah perbaikan yang konsisten (masuk lebih dini, lebih
selektif, beri pemenang ruang), bukan hasil tuning halus per angka.
