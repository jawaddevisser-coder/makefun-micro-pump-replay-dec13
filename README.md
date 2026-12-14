# Arus Tenang — Pump.fun Paper Replay Bot

![competition](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750.svg)
![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/jawaddevisser-coder/makefun-micro-pump-replay-dec13/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750/jawaddevisser-coder/makefun-micro-pump-replay-dec13/reward.svg)

Entry untuk kompetisi [Pump.fun 6h Free Paper Replay](https://make.fun/bounty/u-bryanphan-pump-fun-6h-free-paper-replay-top-c7a42750) di make.fun: bot paper-trading deterministik (Python stdlib + shim SDK di `vendor/`) yang berdagang 10 SOL uang kertas di replay 6 jam data bonding curve pump.fun, dinilai dari net PnL.

Strategi "arus tenang": hanya membeli koin berlikuiditas nyata (real reserve 3–55 SOL) yang arusnya baru terbentuk (harga naik +1,5% s.d. +18% dalam ~240 slot, buy-share ≥ 65%) — masuk dini mengikuti arus sehat, tidak mengejar pump vertikal. Posisi 0,20 SOL, total eksposur maksimum 1 SOL, keluar tegas di take-profit +35%, stop-loss −10%, trailing lock, atau timeout ~8 menit. Setiap mint disentuh sekali agar rotasi menyebar ke banyak koin.

Lihat `STRATEGY.md` untuk parameter lengkap dan `CHECK.md` untuk hasil tes lokal.
