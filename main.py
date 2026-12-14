"""Arus Tenang: bot paper-trading pump.fun konservatif untuk replay 6 jam.

Strategi: ikut arus beli yang sehat, jangan kejar yang sudah vertikal.
Koin hanya dibeli bila likuiditasnya nyata (real reserve cukup sehingga cap
ukuran order 1% reserve mengizinkan posisi berarti), harga naik moderat
dalam jendela pendek (momentum ada, belum meledak), dan mayoritas trade
terakhir adalah buy. Posisi kecil terdiversifikasi (maksimum mengikuti cap
harness), keluar tegas lewat take-profit, stop-loss, trailing lock, atau
timeout. Setiap mint hanya disentuh sekali supaya rotasi menyebar ke banyak
koin (guardrail round trip >= 0.01 SOL di >= 20 mint) dan kas hampir selalu
menganggur jauh di atas kebutuhan, sehingga drawdown terjaga kecil.

Deterministik penuh: tanpa clock, tanpa random, iterasi kandidat terurut.
Protokol agent-fun/replay/v2 lewat shim vendor/makefun_bot.py: hello membuka
sesi, tiap batch (satu slot) dijawab satu reply berisi orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL

# --- parameter strategi ---
STAKE_LAMPORTS = 20 * SOL // 100          # target 0.20 SOL per posisi
MIN_BUY_LAMPORTS = 2 * SOL // 100         # 0.02 SOL: di atas minimum round trip 0.01
MAX_EXPOSURE_LAMPORTS = SOL               # total posisi terbuka <= 1 SOL dari modal 10
MIN_REAL_RESERVE = 3 * SOL                # likuiditas nyata minimum
MAX_REAL_RESERVE = 55 * SOL               # hindari kurva yang hampir complete
MIN_TRADES_SEEN = 12                      # koin harus sudah ramai diperdagangkan
MOMENTUM_WINDOW_SLOTS = 240               # jendela momentum (~1,5 menit)
MOMENTUM_MIN = 1.015                      # arus mulai terbentuk: naik +1,5%
MOMENTUM_MAX = 1.18                       # masuk dini; di atas +18% sudah telat
BUY_SHARE_MIN = 0.65                      # arus beli harus dominan jelas
ENTRY_COOLDOWN_SLOTS = 45                 # jeda minimum antar entry baru
TAKE_PROFIT = 1.35                        # jual di +35% dari harga masuk
STOP_LOSS = 0.90                          # jual di -10% dari harga masuk
TRAIL_ARM = 1.15                          # trailing aktif setelah pernah +15%
TRAIL_LOCK = 1.05                         # ...lalu jual bila turun ke +5%
TIMEOUT_SLOTS = 1200                      # keluar paksa setelah ~8 menit
BUY_SLIPPAGE_BPS = 800
SELL_SLIPPAGE_BPS = 1200

# --- state strategi (di luar BotState milik shim) ---
price_hist = {}    # mint -> list[(slot, price)] sampel dari event trade
flow_hist = {}     # mint -> list[(slot, is_buy)] untuk buy-share jendela
entry_price = {}   # mint -> harga saat order beli dikirim
entry_slot = {}    # mint -> slot saat order beli dikirim
peak_ratio = {}    # mint -> rasio harga tertinggi vs entry selama dipegang
touched = set()    # mint yang sudah pernah dibeli: tidak disentuh lagi
sell_sent = set()  # mint yang order jualnya sudah dikirim
last_entry_slot = -10**9  # slot entry terakhir, untuk cooldown


def curve_price(curve):
    """Harga marjinal token dalam lamports dari reserve virtual kurva."""
    if curve is None or curve.virtual_token_reserves <= 0:
        return None
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def record_events(state, batch):
    """Catat sampel harga dan arah trade dari event batch ini."""
    slot = batch["slot"]
    for e in batch["events"]:
        if e["event"] != "TradeEvent":
            continue
        mint = e["mint"]
        price = curve_price(state.curves.get(mint))
        if price is not None:
            hist = price_hist.setdefault(mint, [])
            if not hist or hist[-1][0] != slot:
                hist.append((slot, price))
            else:
                hist[-1] = (slot, price)
            # pangkas sampel tua agar memori tetap kecil
            cutoff = slot - MOMENTUM_WINDOW_SLOTS - 60
            while len(hist) > 2 and hist[1][0] < cutoff:
                hist.pop(0)
        flow = flow_hist.setdefault(mint, [])
        flow.append((slot, bool(e.get("is_buy"))))
        cutoff = slot - MOMENTUM_WINDOW_SLOTS
        while flow and flow[0][0] < cutoff:
            flow.pop(0)


def momentum_ratio(mint, slot, price):
    """Rasio harga kini vs harga tertua dalam jendela momentum; None bila data kurang."""
    hist = price_hist.get(mint) or []
    if len(hist) < 3:
        return None
    oldest_slot, oldest_price = hist[0]
    if slot - oldest_slot < MOMENTUM_WINDOW_SLOTS // 3 or oldest_price <= 0:
        return None
    return price / oldest_price


def buy_share(mint):
    flow = flow_hist.get(mint) or []
    if len(flow) < 6:
        return None
    buys = sum(1 for _, is_buy in flow if is_buy)
    return buys / len(flow)


def exit_orders(state, batch):
    """Jual posisi yang kena take-profit, stop-loss, trailing, atau timeout."""
    slot = batch["slot"]
    orders = []
    for mint in sorted(state.positions):
        if mint in sell_sent:
            continue
        holding = state.positions[mint]
        price = curve_price(state.curves.get(mint))
        base = entry_price.get(mint)
        reason = None
        if price is not None and base:
            ratio = price / base
            peak_ratio[mint] = max(peak_ratio.get(mint, ratio), ratio)
            if ratio >= TAKE_PROFIT:
                reason = "tp"
            elif ratio <= STOP_LOSS:
                reason = "sl"
            elif peak_ratio[mint] >= TRAIL_ARM and ratio <= TRAIL_LOCK:
                reason = "trail"
        if reason is None and slot - entry_slot.get(mint, slot) >= TIMEOUT_SLOTS:
            reason = "timeout"
        if reason is not None:
            sell_sent.add(mint)
            orders.append({
                "side": "sell",
                "mint": mint,
                "token_amount": holding.token_amount,
                "max_slippage_bps": SELL_SLIPPAGE_BPS,
            })
    return orders


def entry_candidates(state, batch):
    """Mint layak beli batch ini, terurut deterministik: momentum terkuat dulu."""
    slot = batch["slot"]
    scored = []
    for mint in sorted(state.curves):
        if mint in touched or mint in state.positions:
            continue
        curve = state.curves[mint]
        if curve.complete or curve.trades < MIN_TRADES_SEEN:
            continue
        if not (MIN_REAL_RESERVE <= curve.real_quote_reserves <= MAX_REAL_RESERVE):
            continue
        if state.max_buy_lamports(mint) < MIN_BUY_LAMPORTS:
            continue
        price = curve_price(curve)
        if price is None:
            continue
        mom = momentum_ratio(mint, slot, price)
        if mom is None or not (MOMENTUM_MIN <= mom <= MOMENTUM_MAX):
            continue
        share = buy_share(mint)
        if share is None or share < BUY_SHARE_MIN:
            continue
        scored.append((mom, mint, price))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return scored


def entry_orders(state, batch, budget_orders):
    """Beli kandidat terbaik selama slot posisi, kas, dan eksposur mengizinkan."""
    global last_entry_slot
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    open_slots = caps["max_open_positions"] - state.committed_position_count()
    exposure = sum(h.cost_lamports for h in state.positions.values())
    exposure += sum(
        int(p.order["quote_lamports"])
        for p in state.pending.values() if p.order["side"] == "buy"
    )
    orders = []
    if batch["slot"] - last_entry_slot < ENTRY_COOLDOWN_SLOTS:
        return orders
    for _mom, mint, price in entry_candidates(state, batch):
        if len(orders) >= budget_orders or open_slots <= 0:
            break
        amount = min(STAKE_LAMPORTS, state.max_buy_lamports(mint))
        if amount < MIN_BUY_LAMPORTS:
            continue
        if free < amount + tx or exposure + amount > MAX_EXPOSURE_LAMPORTS:
            continue
        touched.add(mint)
        last_entry_slot = batch["slot"]
        entry_price[mint] = price
        entry_slot[mint] = batch["slot"]
        peak_ratio[mint] = 1.0
        orders.append({
            "side": "buy",
            "mint": mint,
            "quote_lamports": amount,
            "max_slippage_bps": BUY_SLIPPAGE_BPS,
        })
        free -= amount + tx
        exposure += amount
        open_slots -= 1
    return orders


def on_batch(state, batch):
    """Satu reply per batch: exit dulu, sisa kuota orders untuk entry baru."""
    record_events(state, batch)
    cap = state.hello["caps"]["max_orders_per_batch"]
    orders = exit_orders(state, batch)[:cap]
    if len(orders) < cap:
        orders += entry_orders(state, batch, cap - len(orders))
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
