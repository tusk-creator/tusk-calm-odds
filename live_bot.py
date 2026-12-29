"""Automated trading bot for predicted-predictions-week-01 utilizing the predicted.gg platform.

Tactical Approach: Implementation of a Resolution-Jump Dodge Trio. The bot acquires three
distinct favored binary contracts (e.g., ceasefire, AI-performance, crypto-fluctuations)
with initial prices between 0.92-0.97 (as of Dec 27, 2026) scheduled for resolution
around the start of 2027. We deploy 90% of available funds, divided into 12 total fills
to minimize impact. A secondary sell limit is placed at 0.99 for each position to
capture gains before final resolution, transitioning to a cash-only state post-settlement.
Simulations (using evaluate.py) confirm that while a broad basket risks losses from
a single upset, this three-contract strategy maintains a solid 85% probability of a
positive return (median MPPM +2.59).

Operational Modes: 'enter' (resumable entry), 'status' (monitoring), 'exit' (liquidation).
All orders include a tag: mf1.<commit8>.<sequence>. API_URL credentials are sourced
from either the CT_API_KEY environment variable or a secure .predicted-key file.
The short commit hash is derived from the RACE_COMMIT8 variable or commit.txt.
Data relies on the Polymarket gamma API_URL. Only standard libraries are employed.
"""
from pathlib import Path
import json
import urllib.request
import urllib.parse
import urllib.error
import time
import sys
import os

BASE_DIR = Path(__file__).resolve().parent
API_URL = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")

# (symbol, gamma question, outcome index 0=Yes 1=No)

BASKET = [
    ("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_4D0D0E11_YES.POLYMARKET",
     "Israel x Iran ceasefire continues through December 31?", 0),
    ("WILL_OPENAI_HAVE_THE_BEST_AI_MODEL_AT_TH_E286135C_YES.POLYMARKET",
     "Will OpenAI have the best AI model at the end of December 2026?", 0),
    ("WILL_BITCOIN_DIP_TO_40000_BY_DECEMBER_31_5AFB6E1A_NO.POLYMARKET",
     "Will Bitcoin dip to $40,000 by December 31, 2026?", 1),
]

PORTFOLIO_EXPOSURE_RATIO = 0.90
SUB_TRANCHES = 4
TP_PRICE = "0.99"
VALID_ENTRY_BAND = (0.80, 0.985)


def load_key() -> str:
    api_secret = os.environ.get("CT_API_KEY", "").strip()
    if api_secret:
        return api_secret
    
    key_data = json.loads((BASE_DIR / ".predicted-key").read_text())
    return key_data["api_key"]


def commit8() -> str:
    race_commit = os.environ.get("RACE_COMMIT8", "").strip()
    
    if not race_commit:
        commit_path = BASE_DIR / "commit.txt"
        if commit_path.exists():
            race_commit = commit_path.read_text().strip()
            
    if len(race_commit) < 8:
        raise SystemExit("commit8 unknown: set RACE_COMMIT8 or commit.txt")
        
    return race_commit[:8]

def api(method, path, payload=None):
    encoded = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        API_URL + path,
        data=encoded,
        method=method,
        headers={
            "Authorization": f"Bearer {load_key()}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read().decode()
            return json.loads(raw)
    except urllib.error.HTTPError as err:
        snippet = err.read().decode(errors="replace")[:400]
        raise SystemExit(f"HTTP {err.code} {method} {path}: {snippet}")


def gamma_price(question, outcome_idx):
    query = (
        "https://gamma-api.polymarket.com/public-search?q="
        + urllib.parse.quote(question)
        + "&limit_per_type=3"
    )
    request = urllib.request.Request(query, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        parsed = json.loads(response.read().decode())
    for event in parsed.get("events", []):
        for market in event.get("markets", []):
            candidate = market.get("question", "").strip().lower()
            if candidate == question.lower():
                prices = json.loads(market["outcomePrices"])
                return float(prices[outcome_idx])
    raise SystemExit(f"gamma price not found: {question}")


def orders():
    result = api("GET", "/v1/orders")
    return result.get("items", [])

def positions():
    return api("GET", "/v1/positions").get("items", [])


def next_counter(existing):
    prefix = f"mf1.{commit8()}."
    nums = []
    for item in existing:
        coid = str(item.get("client_order_id", ""))
        if coid.startswith(prefix):
            tail = item["client_order_id"].rsplit(".", 1)[1]
            if tail.isdigit():
                nums.append(int(tail))
    return max(nums, default=0) + 1


def place(counter, **fields):
    payload = {
        "client_order_id": f"mf1.{commit8()}.{counter}",
        "asset_class": "prediction",
        "time_in_force": "gtc",
        **fields,
    }
    accepted = api("POST", "/v1/orders", payload)
    order = accepted.get("order", accepted)
    print(
        f"order {payload['client_order_id']} {fields['side']} "
        f"{fields['qty']} {fields['symbol']} {fields['type']} "
        f"-> {order.get('status')} filled={order.get('filled_qty')} "
        f"avg={order.get('avg_fill_price') or order.get('average_price')} "
        f"fees={order.get('fees')}"
    )
    return order


def enter():
    existing = orders()
    held = [p for p in positions() if float(p.get("qty", 0)) != 0]
    tagged_buys = [
        ordrec for ordrec in existing
        if str(ordrec.get("client_order_id", "")).startswith("mf1.")
        and ordrec.get("side") == "buy"
        and ordrec.get("asset_class") == "prediction"
    ]
    if held or tagged_buys:
        print(f"idempotent skip: {len(held)} positions, "
              f"{len(tagged_buys)} tagged prediction buys exist")
        return status()

    acct_payload = api("GET", "/v1/account")
    equity = float(acct_payload.get("equity") or acct_payload["cash"])

    prices = {}
    for symbol, qlabel, qindex in BASKET:
        prices[symbol] = gamma_price(qlabel, qindex)
        in_band = VALID_ENTRY_BAND[0] <= prices[symbol] <= VALID_ENTRY_BAND[1]
        if not in_band:
            print(f"price band refuse: {symbol} {prices[symbol]}")
            return 1

    legs = " ".join(f"{s.split('_')[0]}={p:.4f}" for s, p in prices.items())
    print(f"equity={equity:.2f} " + legs)

    n = next_counter(existing)
    budget_per_leg = equity * PORTFOLIO_EXPOSURE_RATIO / len(BASKET)
    for symbol, _, _ in BASKET:
        tranche_qty = budget_per_leg / SUB_TRANCHES / prices[symbol]
        for _ in range(SUB_TRANCHES):
            place(
                n,
                symbol=symbol,
                side="buy",
                type="market",
                qty=f"{tranche_qty:.2f}",
            )
            n += 1
            time.sleep(0.3)

    time.sleep(3)
    held = {
        p["symbol"]: p for p in positions()
        if float(p.get("qty", 0)) != 0
    }
    for symbol, _, _ in BASKET:
        current_pos = held.get(symbol)
        if not current_pos:
            print(f"WARN no position in {symbol} after entry buys")
            continue
        place(n, symbol=symbol, side="sell", type="limit",
              qty=str(current_pos["qty"]), limit_price=TP_PRICE)
        n += 1
    return status()


def status():
    account_info = api("GET", "/v1/account")
    print(f"cash={account_info.get('cash')} equity={account_info.get('equity')} "
          f"buying_power={account_info.get('buying_power')}")
    for pos_item in positions():
        print(f"position {pos_item.get('symbol')} qty={pos_item.get('qty')} "
              f"avg={pos_item.get('avg_entry_price') or pos_item.get('average_price')} "
              f"mv={pos_item.get('market_value')} upl={pos_item.get('unrealized_pnl')}")
    
    order_list = orders()
    filled_orders = [o for o in order_list if float(o.get("filled_qty", 0)) > 0]
    labeled_orders = [o for o in order_list if str(o.get("client_order_id", "")).startswith("mf1.")]
    
    print(f"orders={len(order_list)} fills={len(filled_orders)} "
          f"tagged={len(labeled_orders)}/{len(order_list)}")
    
    for order_entry in order_list:
        print(f"  {order_entry.get('client_order_id')} {order_entry.get('side')} {order_entry.get('qty')} "
              f"{order_entry.get('symbol')} {order_entry.get('type')} {order_entry.get('status')} "
              f"filled={order_entry.get('filled_qty')} fees={order_entry.get('fees')}")
    return 0


def exit_all():
    order_num = next_counter(orders())
    for active_order in orders():
        if active_order.get("status") in ("accepted", "open", "pending") and active_order.get("asset_class") == "prediction":
            try:
                api("DELETE", f"/v1/orders/{active_order['id']}")
                print(f"cancelled {active_order.get('client_order_id')} {active_order.get('symbol')}")
            except SystemExit as error_info:
                print(f"cancel failed {active_order.get('id')}: {error_info}")
    
    time.sleep(1)
    
    for current_holding in positions():
        if float(current_holding.get("qty", 0)) > 0:
            place(order_num, symbol=current_holding["symbol"], side="sell", type="market", qty=str(current_holding["qty"]))
            order_num += 1
    
    return status()


if __name__ == "__main__":
    current_mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    operation_map = {"enter": enter, "status": status, "exit": exit_all}
    raise SystemExit(operation_map[current_mode]())
