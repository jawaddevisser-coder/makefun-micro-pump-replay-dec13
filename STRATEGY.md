# Strategi — Arus Tenang

## Analisa kompetisi

- Template `pumpfun-replay`, modal paper 10 SOL, jendela final 6 jam data
  bonding curve pump.fun yang belum ada saat entry ditutup; ranking murni
  net PnL, hadiah hanya untuk PnL > 0 (mengalahkan hold-cash).
- Guardrail: round trip beli ≥ 0,01 SOL di ≥ 20 mint berbeda dan max
  drawdown ≤ 50%; yang gagal guardrail diranking di bawah yang lolos.
- Cap harness: maks 5 posisi terbuka, ukuran beli per batch ≤ 1% real
  reserve kurva, maks 16 orders per batch, latensi 2 slot, fee protokol +
  creator ~1,25% per sisi plus tx fee 0,000105 SOL per order. Fee dua sisi
  ±2,5% berarti target gerak harga harus jauh di atas itu agar impas.
- Baseline house equal-weight membeli 0,05 SOL tiap koin baru lalu menahan
  sampai akhir — terekspos penuh ke koin yang mati. Bot ini memilih sebaliknya:
  seleksi ketat, posisi kecil, keluar cepat dan tegas.

## Aturan entry

Kandidat harus memenuhi semua syarat berikut pada batch berjalan:

- Real reserve kurva 3–55 SOL (likuiditas nyata, belum dekat complete) dan
  cap beli 1% reserve ≥ 0,02 SOL.
- Minimal 12 TradeEvent terlihat pada koin itu.
- Momentum dini: harga naik +1,5% s.d. +18% terhadap harga tertua dalam
  jendela 240 slot (~1,5 menit). Di bawah +1,5% belum ada arus; di atas
  +18% sudah telat dan rawan dibanting (terbukti di grade dev: ambang
  +3–45% membeli di puncak lokal, PnL −0,63 SOL).
- Buy-share ≥ 65% dari trade dalam jendela (minimal 6 trade).
- Mint belum pernah dibeli sebelumnya (rotasi menyebar, mengejar ≥ 20 mint),
  dan ada jeda minimum 45 slot antar entry agar tidak banjir posisi.

Kandidat terurut momentum terkuat dulu (tie-break mint, deterministik).
Ukuran posisi 0,20 SOL dibatasi cap reserve; total eksposur terbuka
maksimum 1 SOL dari modal 10 SOL, sehingga kas selalu ≥ ~9 SOL dan
drawdown maksimum secara konstruksi jauh di bawah 50%.

## Aturan exit

- Take-profit +35% dari harga masuk.
- Stop-loss −10%.
- Trailing: setelah pernah +15%, jual bila turun kembali ke +5%.
- Timeout 1200 slot (~8 menit): keluar apa pun hasilnya, membebaskan slot
  posisi untuk koin berikutnya.
- Slippage maksimum 800 bps saat beli, 1200 bps saat jual.

## Parameter

| Parameter | Nilai |
| --- | --- |
| Stake per posisi | 0,20 SOL (min 0,02) |
| Eksposur total maks | 1 SOL |
| Real reserve | 3–55 SOL |
| Jendela momentum | 240 slot, +1,5% s.d. +18% |
| Buy-share minimum | 65% |
| Cooldown antar entry | 45 slot |
| Take-profit / stop-loss | +35% / −10% |
| Trailing arm / lock | +15% / +5% |
| Timeout | 1200 slot |

Deterministik: tanpa clock, tanpa random, iterasi terurut; dua eksekusi
grader menghasilkan action log identik.
