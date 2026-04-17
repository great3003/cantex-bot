import asyncio
import os
import sys
from decimal import Decimal
from dotenv import load_dotenv

from cantex_sdk import (
    CantexSDK,
    OperatorKeySigner,
    IntentTradingKeySigner,
)

# ── Load env ───────────────────────────
load_dotenv()

# ── CONFIG ─────────────────────────────
MAX_GAS = Decimal("0.09")
TOTAL_LIMIT = 50

CC_SWAP_AMOUNT = Decimal("11")
USDCX_SWAP_AMOUNT = Decimal("2.5")

def display(gas, action, count):
    sys.stdout.write(
        f"\r⛽ Gas: {gas} | Action: {action} | Trades: {count}/50"
    )
    sys.stdout.flush()

# ── MAIN BOT ───────────────────────────
async def run_bot():
    operator = OperatorKeySigner.from_hex(os.environ["CANTEX_OPERATOR_KEY"])
    trading = IntentTradingKeySigner.from_hex(os.environ["CANTEX_TRADING_KEY"])
    base_url = os.environ.get("CANTEX_BASE_URL", "https://api.cantex.io")

    async with CantexSDK(operator, trading, base_url=base_url) as sdk:
        await sdk.authenticate()

        trade_count = 0

        while trade_count < TOTAL_LIMIT:
            try:
                # ── Get balances ──
                account = await sdk.get_account_info()

                cc_balance = Decimal("0")
                usdcx_balance = Decimal("0")

                for token in account.tokens:
                    if token.instrument_symbol == "CC":
                        cc_balance = Decimal(token.unlocked_amount)
                    elif token.instrument_symbol == "USDCx":
                        usdcx_balance = Decimal(token.unlocked_amount)

                # ── Decide action ──
                if cc_balance < Decimal("11"):
                    action = "USDCX_TO_CC"
                    amount = USDCX_SWAP_AMOUNT

                    if usdcx_balance < amount:
                        await asyncio.sleep(1)
                        continue
                else:
                    action = "CC_TO_USDCX"
                    amount = CC_SWAP_AMOUNT

                    if cc_balance < amount:
                        await asyncio.sleep(1)
                        continue

                # ── Find pool ──
                pools = await sdk.get_pool_info()
                target_pool = None

                for p in pools.pools:
                    if (
                        (p.token_a.id == "CC" and p.token_b.id == "USDCx") or
                        (p.token_a.id == "USDCx" and p.token_b.id == "CC")
                    ):
                        target_pool = p
                        break

                if not target_pool:
                    await asyncio.sleep(1)
                    continue

                # ── Set direction ──
                if action == "USDCX_TO_CC":
                    sell = target_pool.token_a if target_pool.token_a.id == "USDCx" else target_pool.token_b
                    buy = target_pool.token_b if sell == target_pool.token_a else target_pool.token_a
                else:
                    sell = target_pool.token_a if target_pool.token_a.id == "CC" else target_pool.token_b
                    buy = target_pool.token_b if sell == target_pool.token_a else target_pool.token_a

                # ── Quote ──
                quote = await sdk.get_swap_quote(
                    sell_amount=amount,
                    sell_instrument=sell,
                    buy_instrument=buy,
                )

                gas_fee = quote.fees.network_fee.amount

                display(gas_fee, action, trade_count)

                # ── Execute ──
                if gas_fee <= MAX_GAS:
                    print(f"\n🚀 Swap {trade_count+1}/50 ({action}) at gas {gas_fee}")

                    await sdk.swap(
                        sell_amount=amount,
                        sell_instrument=sell,
                        buy_instrument=buy,
                    )

                    trade_count += 1
                    print("✅ Done")

                    # Immediate re-check
                    continue

            except Exception:
                pass

            await asyncio.sleep(1)

        print("\n🎯 Completed 50 trades. Bot stopped.")

# ── RUN ────────────────────────────────
if __name__ == "__main__":
    asyncio.run(run_bot())
