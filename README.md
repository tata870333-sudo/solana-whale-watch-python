# Solana Whale Alert & Auto-Buy Bot (Python, runs on Android Termux)

**Get a phone notification the moment big Solana wallets buy a token, and optionally buy automatically when several whales agree.** Watch any list of wallets, filter out small trades, and only act on real conviction. One Python file, best execution via [Jupiter](https://jup.ag), runs on your phone with Termux or on a VPS.

- ✅ Watches **many** whale wallets at once
- ✅ 📱 **Phone notifications** on Termux (via `termux-api`)
- ✅ Ignores small trades (`MIN_USD`) and sells, and never reacts to old history
- ✅ **Consensus mode:** auto-buy only when 2+ whales buy the same token within N minutes
- ✅ Alerts-only by default; auto-buy is opt-in, with paper mode to test risk-free
- ✅ Pure Python: **no Rust, no solders, no compiling**

## ⚡ Fastest install (one command)

```bash
pip install solana-termux-bots
pkg install termux-api   # for phone notifications (also install the Termux:API app)
```

Then run **`sol-whale-watch`** with the settings below. It's also on [PyPI](https://pypi.org/project/solana-termux-bots/).

## 📱 Install from source (Android Termux or any Linux)

```bash
pkg install python git termux-api -y
pip install pure25519
git clone https://github.com/tata870333-sudo/solana-whale-watch-python
cd solana-whale-watch-python
```

## ▶️ Run

**Alerts only (no wallet needed):**

```bash
export WHALES="WalletAddress1,WalletAddress2,WalletAddress3"
export MIN_USD="1000"          # only alert on buys of $1,000+
export SOL_RPC_URL="https://mainnet.helius-rpc.com/?api-key=YOUR_FREE_KEY"   # recommended
python3 whale_watch.py
```

**Alerts + auto-buy when 2 whales agree:**

```bash
read -rsp "Private key (hidden): " SOL_PRIVATE_KEY && export SOL_PRIVATE_KEY   # never type the key into a command
read -rsp "Jupiter API key (hidden): " JUP_API_KEY && export JUP_API_KEY
export WHALES="WalletAddress1,WalletAddress2,WalletAddress3"
export AUTO_BUY=1 CONSENSUS=2 WINDOW_MIN=30 BUY_SOL=0.02
export DRY_RUN=1               # paper mode first: remove when you're happy
python3 whale_watch.py
```

| Setting | Default | Meaning |
|---|---|---|
| `WHALES` | (required) | Comma-separated wallet addresses to watch |
| `MIN_USD` | `1000` | Ignore buys smaller than this (in USD) |
| `AUTO_BUY` | `0` | `1` = buy automatically when the consensus rule is met |
| `CONSENSUS` | `1` | How many different whales must buy the same token |
| `WINDOW_MIN` | `30` | ...within this many minutes |
| `BUY_SOL` | `0.02` | SOL spent per auto-buy (each token is bought at most once per run) |
| `NOTIFY` | `1` | Phone notifications via `termux-notification` |
| `POLL_SEC` | `10` | Seconds between checks |
| `DRY_RUN` | `0` | `1` = paper mode: real alerts, no transactions sent |
| `SOL_RPC_URL` | public mainnet | **Use a free Helius/QuickNode URL**: the public RPC rate-limits when watching several wallets |

**Exit plan:** this bot only *buys*. Pair it with [solana-trailing-stop-python](https://github.com/tata870333-sudo/solana-trailing-stop-python) (`sol-trailing-stop`) to sell automatically if the token drops from its high.

**Finding whales:** look up top traders of a token on Solscan or DEX Screener and copy their wallet addresses. Watch wallets with a long, consistent record, because big wallets lose money too.

Keep it running after you close Termux: `pkg install tmux`, run `tmux`, start the bot, then press `Ctrl+B` then `D`.

## ⚠️ Read before running

- **Use a fresh wallet** with only what you can afford to lose. Your private key stays on your device and is only used to sign locally.
- Trading bots can and do lose money. Memecoins are extremely volatile. This is not financial advice.
- Start small (the defaults are tiny on purpose) and watch it for a day.

## 💸 Fee transparency

Swaps routed through this bot include a **0.50% (50 bps) platform fee** on pairs involving SOL or USDC, collected on-chain by Jupiter. It supports continued development. You can see it in the code (`FEE_BPS`) and in every quote. Nothing else is charged.

## 🔗 More free Solana bots (same setup, all Termux-ready)

| Bot | What it does |
|---|---|
| [solana-auto-dca-python](https://github.com/tata870333-sudo/solana-auto-dca-python) | Buy any token on a schedule (dollar-cost averaging) |
| [solana-copy-trader-python](https://github.com/tata870333-sudo/solana-copy-trader-python) | Mirror a wallet's buys and sells automatically |
| [solana-dip-sniper-python](https://github.com/tata870333-sudo/solana-dip-sniper-python) | Buy dips, auto take-profit |
| [solana-trailing-stop-python](https://github.com/tata870333-sudo/solana-trailing-stop-python) | Trailing stop-loss: lock in gains automatically |
| [solana-whale-watch-python](https://github.com/tata870333-sudo/solana-whale-watch-python) | Whale alerts on your phone + optional auto-buy |
| [solana-rebalancer-python](https://github.com/tata870333-sudo/solana-rebalancer-python) | Keep your wallet at fixed % (e.g. 50% SOL / 50% USDC) |

Prefer tapping to typing? Swap in your browser: **https://web-rosy-five-czezijxz7z.vercel.app**

⭐ **If this saved you time, star the repo** so other Termux traders can find it.
