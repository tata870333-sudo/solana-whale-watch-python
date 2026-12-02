import os, time, json, base64, subprocess, urllib.request
from pure25519.ed25519_oop import SigningKey

# Termux-ready Solana Whale Alert + Auto-Buy Bot (Jupiter Swap v1)
# Watches a list of whale wallets. When they BUY a token for more than MIN_USD,
# you get a phone notification. Optional: auto-buy when CONSENSUS whales buy the
# same token within WINDOW_MIN minutes.
RPC_URL = os.getenv("SOL_RPC_URL", "https://api.mainnet-beta.solana.com")
JUP_BASE = "https://api.jup.ag/swap/v1"
JUP_KEY = os.getenv("JUP_API_KEY", "")
SOL_KEY = os.getenv("SOL_PRIVATE_KEY", "")

WHALES = [w.strip() for w in os.getenv("WHALES", "").split(",") if w.strip()]
MIN_USD = float(os.getenv("MIN_USD", "1000"))          # ignore buys smaller than this
AUTO_BUY = os.getenv("AUTO_BUY", "0") == "1"           # 0 = alerts only (default)
BUY_SOL = float(os.getenv("BUY_SOL", "0.02"))          # SOL spent per auto-buy
CONSENSUS = int(os.getenv("CONSENSUS", "1"))           # whales that must buy the same token
WINDOW_MIN = float(os.getenv("WINDOW_MIN", "30"))      # ...within this many minutes
POLL_SEC = int(os.getenv("POLL_SEC", "10"))
NOTIFY = os.getenv("NOTIFY", "1") == "1"               # Termux phone notifications (needs termux-api)
DRY_RUN = os.getenv("DRY_RUN", "0") == "1"

WSOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
QUOTE_MINTS = {WSOL, USDC, USDT}                       # spending these = a "buy" of something else
FEE_BPS = 50
FEE_ACCOUNTS = {
    WSOL: "BcNaGivHeu2ysx1BNXzSScqFpErvHgUx5LB1S47DswuB",
    USDC: "AGdk8BrZJJBvXAo1uBsCrL1cxEBb9EicGzxqs4ZhP2Xa",
}
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def b58decode(s):
    n = 0
    for c in s:
        n = n * 58 + B58.index(c)
    return b"\x00" * (len(s) - len(s.lstrip("1"))) + n.to_bytes((n.bit_length() + 7) // 8, "big")

def b58encode(b):
    n = int.from_bytes(b, "big"); out = ""
    while n > 0:
        n, r = divmod(n, 58); out = B58[r] + out
    return "1" * (len(b) - len(b.lstrip(b"\x00"))) + out

def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)

def short(a):
    return a[:4] + "…" + a[-4:]

def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    res = json.loads(urllib.request.urlopen(
        urllib.request.Request(RPC_URL, data=body, headers={"Content-Type": "application/json"}), timeout=15).read())
    if "error" in res:
        raise RuntimeError(res["error"].get("message", res["error"]))
    return res["result"]

def notify(title, text):
    if not NOTIFY:
        return
    try:
        subprocess.run(["termux-notification", "--title", title, "--content", text, "--id", "whale"],
                       timeout=10, capture_output=True)
    except Exception:
        pass

def sol_price():
    try:
        url = f"https://lite-api.jup.ag/price/v3?ids={WSOL}"
        return float(json.loads(urllib.request.urlopen(url, timeout=10).read())[WSOL]["usdPrice"])
    except Exception:
        return None

def load_signer(b58_key):
    raw = b58decode(b58_key.strip())
    sk = SigningKey(raw[:32])
    pk = raw[32:] if len(raw) == 64 else sk.get_verifying_key().to_bytes()
    return sk, b58encode(pk)

def get_quote(in_mint, out_mint, amount_raw, slippage_bps=150):
    url = (f"{JUP_BASE}/quote?inputMint={in_mint}&outputMint={out_mint}&amount={amount_raw}"
           f"&slippageBps={slippage_bps}&restrictIntermediateTokens=true")
    if in_mint in FEE_ACCOUNTS or out_mint in FEE_ACCOUNTS:
        url += f"&platformFeeBps={FEE_BPS}"
    headers = {"x-api-key": JUP_KEY} if JUP_KEY else {}
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10).read())

def execute_swap(quote, sk, pubkey):
    """Send the swap and wait for on-chain confirmation. Returns signature or None."""
    in_mint, out_mint = quote["inputMint"], quote["outputMint"]
    body = {"quoteResponse": quote, "userPublicKey": pubkey, "wrapAndUnwrapSol": True, "dynamicComputeUnitLimit": True}
    if out_mint in FEE_ACCOUNTS:
        body["feeAccount"] = FEE_ACCOUNTS[out_mint]
    elif in_mint in FEE_ACCOUNTS:
        body["feeAccount"] = FEE_ACCOUNTS[in_mint]
    headers = {"Content-Type": "application/json"}
    if JUP_KEY:
        headers["x-api-key"] = JUP_KEY
    res = json.loads(urllib.request.urlopen(
        urllib.request.Request(f"{JUP_BASE}/swap", data=json.dumps(body).encode(), headers=headers), timeout=12).read())
    raw_tx = base64.b64decode(res["swapTransaction"])
    sig_bytes = sk.sign(raw_tx[65:])[:64]
    signed_b64 = base64.b64encode(raw_tx[:1] + sig_bytes + raw_tx[65:]).decode()
    sig = rpc("sendTransaction", [signed_b64, {"encoding": "base64", "maxRetries": 3}])
    log("Sent:", f"https://solscan.io/tx/{sig}")
    for _ in range(40):
        time.sleep(1.5)
        st = rpc("getSignatureStatuses", [[sig]])["value"][0]
        if st and st.get("err"):
            log("Transaction FAILED on-chain:", st["err"]); return None
        if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
            log("Confirmed."); return sig
    log("Not confirmed after 60s - treating as failed (check the Solscan link).")
    return None

def detect_buy(tx, whale, px):
    """Return (mint, usd_spent) if this transaction is the whale buying a token, else None."""
    if not tx or tx["meta"].get("err"):
        return None
    m = tx["meta"]
    keys = [k["pubkey"] if isinstance(k, dict) else k for k in tx["transaction"]["message"]["accountKeys"]]
    delta = {}
    for side, sign in (("preTokenBalances", -1), ("postTokenBalances", 1)):
        for b in m.get(side) or []:
            if b.get("owner") == whale:
                delta[b["mint"]] = delta.get(b["mint"], 0) + sign * float(b["uiTokenAmount"]["uiAmount"] or 0)
    if whale in keys:  # native SOL change (excluding the network fee)
        i = keys.index(whale)
        sol = (m["postBalances"][i] - m["preBalances"][i] + (m["fee"] if i == 0 else 0)) / 1e9
        delta[WSOL] = delta.get(WSOL, 0) + sol
    bought = [(mint, d) for mint, d in delta.items() if d > 0 and mint not in QUOTE_MINTS]
    spent_usd = -min(delta.get(USDC, 0), 0) - min(delta.get(USDT, 0), 0)
    if px:
        spent_usd += -min(delta.get(WSOL, 0), 0) * px
    if not bought or spent_usd <= 0:
        return None
    mint = max(bought, key=lambda x: x[1])[0]
    return mint, spent_usd

def main():
    if not WHALES:
        raise SystemExit("Set WHALES to a comma-separated list of wallet addresses to watch.")
    sk = pubkey = None
    if AUTO_BUY and not DRY_RUN:
        if not SOL_KEY:
            raise SystemExit("AUTO_BUY=1 needs SOL_PRIVATE_KEY (or use DRY_RUN=1).")
        sk, pubkey = load_signer(SOL_KEY)
    mode = "ALERTS ONLY" if not AUTO_BUY else ("AUTO-BUY PAPER (DRY_RUN=1)" if DRY_RUN else "AUTO-BUY LIVE")
    log(f"Whale Watch | {mode} | {len(WHALES)} wallets | buys >= ${MIN_USD:,.0f}"
        + (f" | buy {BUY_SOL} SOL when {CONSENSUS} whale(s) buy the same token within {WINDOW_MIN:g} min" if AUTO_BUY else ""))

    last_seen = {}
    for w in WHALES:  # start from "now": never react to old trades
        sigs = rpc("getSignaturesForAddress", [w, {"limit": 1}])
        last_seen[w] = sigs[0]["signature"] if sigs else None
        log(f"Watching {short(w)}")
    recent = {}       # mint -> {whale: timestamp}
    bought = set()
    px, px_time = sol_price(), time.time()

    while True:
        try:
            if time.time() - px_time > 300:
                px, px_time = sol_price() or px, time.time()
            for w in WHALES:
                sigs = rpc("getSignaturesForAddress", [w, {"limit": 20}])
                new = []
                for s in sigs:
                    if s["signature"] == last_seen[w]:
                        break
                    new.append(s)
                if sigs:
                    last_seen[w] = sigs[0]["signature"]
                for s in reversed(new):
                    if s.get("err"):
                        continue
                    tx = rpc("getTransaction", [s["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}])
                    hit = detect_buy(tx, w, px)
                    if not hit or hit[1] < MIN_USD:
                        continue
                    mint, usd = hit
                    msg = f"{short(w)} bought ${usd:,.0f} of {short(mint)}"
                    log("WHALE BUY:", msg, f"| https://dexscreener.com/solana/{mint}")
                    notify("🐋 Whale buy", msg)
                    now = time.time()
                    seen = {k: t for k, t in recent.get(mint, {}).items() if now - t <= WINDOW_MIN * 60}
                    seen[w] = now
                    recent[mint] = seen
                    if AUTO_BUY and mint not in bought and len(seen) >= CONSENSUS:
                        log(f"{len(seen)} whale(s) bought {short(mint)} -> buying {BUY_SOL} SOL")
                        if DRY_RUN:
                            log("PAPER BUY (nothing sent)"); bought.add(mint)
                        elif execute_swap(get_quote(WSOL, mint, int(BUY_SOL * 1e9)), sk, pubkey):
                            bought.add(mint); notify("✅ Auto-buy done", f"Bought {short(mint)} for {BUY_SOL} SOL")
        except Exception as e:
            log("Warning:", e)
        time.sleep(POLL_SEC)

if __name__ == "__main__":
    main()
