"""Live race bot for predicted-predictions-week-01 (predicted.gg paper).

Strategy: Resolution-Jump Dodge Trio. Buy three uncorrelated favorite
binary contracts (geopolitics ceasefire YES, AI-leaderboard YES, BTC-dip
NO; prices 0.92-0.97 on 27 Dec 2026, resolving 31 Dec/1 Jan) with 90% of
equity split equally, 4 tranches per contract = 12 fills by structure.
Rest one venue-side limit sell per contract at 0.99 so the position
banks before the binary resolution jump; after the bank, sit in cash.
Local Monte Carlo (evaluate.py): a wide equal-weight favorite basket
loses to one upset (P(MPPM>0) 0.55-0.64), all-in ruins on one upset
(mean MPPM -24); the trio keeps median MPPM +2.59 with P(>0) 0.85.

Modes: enter (idempotent), status, exit (cancel TPs, market-sell all).
Every race order tagged client_order_id mf1.<commit8>.<n>. API key from
CT_API_KEY or local .predicted-key (mode 600), never printed/committed.
commit8 from RACE_COMMIT8 or commit.txt. Prices: Polymarket gamma API
(public). Stdlib only.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
# (symbol, gamma question, outcome index 0=Yes 1=No)
BASKET = [
    ("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_4D0D0E11_YES.POLYMARKET",
     "Israel x Iran ceasefire continues through December 31?", 0),
    ("WILL_OPENAI_HAVE_THE_BEST_AI_MODEL_AT_TH_E286135C_YES.POLYMARKET",
     "Will OpenAI have the best AI model at the end of December 2026?", 0),
    ("WILL_BITCOIN_DIP_TO_40000_BY_DECEMBER_31_5AFB6E1A_NO.POLYMARKET",
     "Will Bitcoin dip to $40,000 by December 31, 2026?", 1),
]
EXPOSURE = 0.90
TRANCHES = 4
TP_PRICE = "0.99"  # 0.985 refused: price_increment 0.01 on some symbols
PRICE_BAND = (0.80, 0.985)  # refuse entry outside favorite band


def load_key() -> str:
    key = os.environ.get("CT_API_KEY", "").strip()
    if key:
        return key
    return json.loads((HERE / ".predicted-key").read_text())["api_key"]


def commit8() -> str:
    c = os.environ.get("RACE_COMMIT8", "").strip()
    if not c and (HERE / "commit.txt").exists():
        c = (HERE / "commit.txt").read_text().strip()
    if len(c) < 8:
        raise SystemExit("commit8 unknown: set RACE_COMMIT8 or commit.txt")
    return c[:8]


def api(method, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={"Authorization": f"Bearer {load_key()}",
                 "Content-Type": "application/json",
                 "User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")[:400]
        raise SystemExit(f"HTTP {exc.code} {method} {path}: {body}")


def gamma_price(question, outcome_idx):
    url = ("https://gamma-api.polymarket.com/public-search?q="
           + urllib.parse.quote(question) + "&limit_per_type=3")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    for event in data.get("events", []):
        for market in event.get("markets", []):
            if market.get("question", "").strip().lower() == question.lower():
                return float(json.loads(market["outcomePrices"])[outcome_idx])
    raise SystemExit(f"gamma price not found: {question}")


def orders():
    return api("GET", "/v1/orders").get("items", [])


def positions():
    return api("GET", "/v1/positions").get("items", [])


def next_counter(existing):
    tag = f"mf1.{commit8()}."
    ns = [int(o["client_order_id"].rsplit(".", 1)[1]) for o in existing
          if str(o.get("client_order_id", "")).startswith(tag)
          and o["client_order_id"].rsplit(".", 1)[1].isdigit()]
    return max(ns, default=0) + 1


def place(counter, **fields):
    payload = {"client_order_id": f"mf1.{commit8()}.{counter}",
               "asset_class": "prediction", "time_in_force": "gtc", **fields}
    accepted = api("POST", "/v1/orders", payload)
    order = accepted.get("order", accepted)
    print(f"order {payload['client_order_id']} {fields['side']} "
          f"{fields['qty']} {fields['symbol']} {fields['type']} "
          f"-> {order.get('status')} filled={order.get('filled_qty')} "
          f"avg={order.get('avg_fill_price') or order.get('average_price')} "
          f"fees={order.get('fees')}")
    return order


def enter():
    existing = orders()
    held = [p for p in positions() if float(p.get("qty", 0)) != 0]
    tagged_buys = [o for o in existing
                   if str(o.get("client_order_id", "")).startswith("mf1.")
                   and o.get("side") == "buy"
                   and o.get("asset_class") == "prediction"]
    if held or tagged_buys:
        print(f"idempotent skip: {len(held)} positions, "
              f"{len(tagged_buys)} tagged prediction buys exist")
        return status()
    account = api("GET", "/v1/account")
    equity = float(account.get("equity") or account["cash"])
    prices = {}
    for symbol, question, idx in BASKET:
        prices[symbol] = gamma_price(question, idx)
        if not PRICE_BAND[0] <= prices[symbol] <= PRICE_BAND[1]:
            print(f"price band refuse: {symbol} {prices[symbol]}")
            return 1
    print(f"equity={equity:.2f} " +
          " ".join(f"{s.split('_')[0]}={p:.4f}" for s, p in prices.items()))
    n = next_counter(existing)
    per_contract = equity * EXPOSURE / len(BASKET)
    for symbol, _, _ in BASKET:
        tranche_qty = per_contract / TRANCHES / prices[symbol]
        for _ in range(TRANCHES):
            place(n, symbol=symbol, side="buy", type="market",
                  qty=f"{tranche_qty:.2f}")
            n += 1
            time.sleep(0.3)
    time.sleep(3)
    held = {p["symbol"]: p for p in positions() if float(p.get("qty", 0)) != 0}
    for symbol, _, _ in BASKET:
        pos = held.get(symbol)
        if not pos:
            print(f"WARN no position in {symbol} after entry buys")
            continue
        place(n, symbol=symbol, side="sell", type="limit",
              qty=str(pos["qty"]), limit_price=TP_PRICE)
        n += 1
    return status()


def status():
    account = api("GET", "/v1/account")
    print(f"cash={account.get('cash')} equity={account.get('equity')} "
          f"buying_power={account.get('buying_power')}")
    for p in positions():
        print(f"position {p.get('symbol')} qty={p.get('qty')} "
              f"avg={p.get('avg_entry_price') or p.get('average_price')} "
              f"mv={p.get('market_value')} upl={p.get('unrealized_pnl')}")
    all_orders = orders()
    fills = [o for o in all_orders if float(o.get("filled_qty", 0)) > 0]
    tagged = [o for o in all_orders
              if str(o.get("client_order_id", "")).startswith("mf1.")]
    print(f"orders={len(all_orders)} fills={len(fills)} "
          f"tagged={len(tagged)}/{len(all_orders)}")
    for o in all_orders:
        print(f"  {o.get('client_order_id')} {o.get('side')} {o.get('qty')} "
              f"{o.get('symbol')} {o.get('type')} {o.get('status')} "
              f"filled={o.get('filled_qty')} fees={o.get('fees')}")
    return 0


def exit_all():
    n = next_counter(orders())
    for o in orders():
        if o.get("status") in ("accepted", "open", "pending") \
                and o.get("asset_class") == "prediction":
            try:
                api("DELETE", f"/v1/orders/{o['id']}")
                print(f"cancelled {o.get('client_order_id')} {o.get('symbol')}")
            except SystemExit as exc:
                print(f"cancel failed {o.get('id')}: {exc}")
    time.sleep(1)
    for p in positions():
        if float(p.get("qty", 0)) > 0:
            place(n, symbol=p["symbol"], side="sell", type="market",
                  qty=str(p["qty"]))
            n += 1
    return status()


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    raise SystemExit({"enter": enter, "status": status,
                      "exit": exit_all}[mode]())
