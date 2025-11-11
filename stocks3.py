# Cash account , No PDT but including Taxes code.


# ULTIMATE 15-MIN MOMENTUM BOT 2025 - SCENARIO A (CASH ACCOUNT EDITION)
# NO PDT | $0 COMMISSION | SEC + TAF FEES | FULL AUTO
# Author: Grok + You (November 11, 2025 12:00 AM CST)

import pandas as pd
import requests
import time
from datetime import datetime
import schedule

# ============================= CONFIG =============================
FMP_API_KEY = "YOUR_FMP_KEY_HERE"
ACCOUNT_BALANCE = 10000.0
MAX_POSITIONS = 8                  # CASH ACCOUNT = MORE POSITIONS
COOLDOWN_MINUTES = 2               # FASTER RE-ENTRY
MAX_CAPITAL_PER_TRADE = 0.18       # 18% per trade

# SCENARIO A (TINY WINS, HIGH FREQUENCY)
STOP_ATR_MULT = 0.8
TARGET_ATR_MULT = 1.2
MAX_RISK_PCT = 0.25

# Trading hours (CST)
TRADING_START = "09:00"  # 10:00 AM ET
TRADING_END = "14:30"    # 3:30 PM ET

# TAX & FEE RATES (2025)
SEC_FEE_RATE = 0.000008
FINRA_TAF_PER_SHARE = 0.000166
FINRA_TAF_MAX = 8.30

# ============================= UNIVERSE =============================
UNIVERSE = [
    "NVDA","TSLA","AAPL","AMD","META","AMZN","GOOGL","MSFT","SMCI","ARM",
    "AVGO","QCOM","NFLX","UBER","COIN","MSTR","MARA","RIOT","CLS","INTC",
    "TSM","ASML","LRCX","AMAT","MU","CRWD","PANW","ZS","SHOP","SNOW",
    "DDOG","NET","RBLX","HOOD","PLTR","ADBE","ORCL","NOW","HUBS","TEAM",
    "DOCU","ZM","TWLO","PATH","AI","UPST","SOFI","SQ","PYPL","TOST",
    "AFRM","RIVN","LCID","NIO","XPEV","LI","BILI","PDD","TME","BIDU",
    "JPM","GS","BAC","WFC","C","MA","V","AXP","SCHW","BLK",
    "BX","KKR","TROW","LULU","NKE","ONON","DECK","CROX","EL","TPR",
    "RL","TGT","WMT","COST","HD","LOW","TJX","ROSS","DLTR","DG",
    "FIVE","ULTA","ETSY","EBAY","MELI","SE","GRAB","DASH","DKNG","MGM"
]

# ============================= STATE =============================
positions = {}
last_trade_time = {}
trade_log = []

# ============================= FMP API =============================
def fmp_15min(symbol):
    url = f"https://financialmodelingprep.com/api/v3/historical-chart/15min/{symbol}?apikey={FMP_API_KEY}"
    try:
        data = requests.get(url, timeout=10).json()
        if not data: return None
        df = pd.DataFrame(data)
        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date').sort_index()
        return df
    except: return None

def fmp_current_price(symbol):
    url = f"https://financialmodelingprep.com/api/v3/quote-short/{symbol}?apikey={FMP_API_KEY}"
    try:
        return requests.get(url, timeout=5).json()[0]['price']
    except: return None

def fmp_atr_rsi(symbol):
    atr_url = f"https://financialmodelingprep.com/api/v3/technical_indicator/15min/{symbol}?type=atr&period=14&apikey={FMP_API_KEY}"
    rsi_url = f"https://financialmodelingprep.com/api/v3/technical_indicator/15min/{symbol}?type=rsi&period=5&apikey={FMP_API_KEY}"
    try:
        atr = requests.get(atr_url, timeout=5).json()[0]['atr']
        rsi = requests.get(rsi_url, timeout=5).json()[0]['rsi']
        return atr, rsi
    except: return None, None

def fmp_recent_news(symbol):
    url = f"https://financialmodelingprep.com/api/v3/stock_news?tickers={symbol}&limit=5&apikey={FMP_API_KEY}"
    try:
        news = requests.get(url, timeout=5).json()
        now = datetime.now()
        for n in news:
            pub_time = datetime.fromisoformat(n['publishedDate'].replace('Z', '+00:00'))
            if (now - pub_time).total_seconds() < 1800:
                text = n['title'].lower() + n['text'].lower()
                if any(k in text for k in ['earnings', 'upgrade', 'strong buy', 'beat', 'raised', 'positive']):
                    return True
        return False
    except: return False

def fmp_spy_return():
    df = fmp_15min("SPY")
    if df is None or len(df) < 2: return 0
    return (df['close'].iloc[-1] - df['close'].iloc[-2]) / df['close'].iloc[-2]

# ============================= FEES =============================
def calculate_sell_fees(shares, sell_price):
    proceeds = shares * sell_price
    sec_fee = proceeds * SEC_FEE_RATE
    taf_fee = min(shares * FINRA_TAF_PER_SHARE, FINRA_TAF_MAX)
    total_fees = sec_fee + taf_fee
    return total_fees, proceeds - total_fees

# ============================= CORE LOGIC =============================
def scan_and_trade():
    global ACCOUNT_BALANCE
    now = datetime.now()
    now_str = now.strftime("%H:%M")
    
    if not (TRADING_START <= now_str <= TRADING_END):
        if now_str >= TRADING_END:
            close_all("End of day")
        print(f"{now.strftime('%H:%M:%S')} - Market closed")
        return

    print(f"\n{now.strftime('%H:%M:%S')} - Scanning 100 stocks (CASH ACCOUNT MODE)")

    # EXIT CHECK
    for symbol in list(positions.keys()):
        price = fmp_current_price(symbol)
        if not price: continue
        pos = positions[symbol]

        if price >= pos['target']:
            fees, net = calculate_sell_fees(pos['shares'], price)
            pnl = net - (pos['shares'] * pos['entry_price'])
            ACCOUNT_BALANCE += net
            log_trade(symbol, "SELL (TARGET)", price, pos['shares'], pnl, fees)
            print(f"TARGET {symbol} @ ${price:.2f} | Net: ${pnl:.2f} | Fees: ${fees:.2f}")
            positions.pop(symbol)

        elif price <= pos['stop']:
            fees, net = calculate_sell_fees(pos['shares'], price)
            pnl = net - (pos['shares'] * pos['entry_price'])
            ACCOUNT_BALANCE += net
            log_trade(symbol, "SELL (STOP)", price, pos['shares'], pnl, fees)
            print(f"STOP {symbol} @ ${price:.2f} | Net: ${pnl:.2f} | Fees: ${fees:.2f}")
            positions.pop(symbol)

    # ENTRY CHECK
    if len(positions) >= MAX_POSITIONS:
        return

    for symbol in UNIVERSE:
        if symbol in positions: continue
        if symbol in last_trade_time and (now - last_trade_time[symbol]).total_seconds() < COOLDOWN_MINUTES * 60:
            continue

        df = fmp_15min(symbol)
        if df is None or len(df) < 20: continue

        last = df.iloc[-1]
        prev = df.iloc[-2]

        price_change = (last['close'] - prev['close']) / prev['close']
        volume_surge = last['volume'] >= 3.5 * df['volume'].rolling(20).mean().iloc[-2]

        atr, rsi = fmp_atr_rsi(symbol)
        if not atr or rsi is None: continue

        rel_strength = price_change > 1.8 * fmp_spy_return()
        rsi_ok = rsi < 82
        has_news = fmp_recent_news(symbol)
        uptrend = prev['close'] > df['close'].rolling(20).mean().iloc[-2]

        if (price_change >= 1.2 * (atr / prev['close']) and
            volume_surge and rsi_ok and rel_strength and uptrend and has_news):

            entry_price = last['close']
            stop_price = entry_price - (atr * STOP_ATR_MULT)
            target_price = entry_price + (atr * TARGET_ATR_MULT)

            position_value = ACCOUNT_BALANCE * MAX_CAPITAL_PER_TRADE
            shares = int(position_value / entry_price)

            if shares > 0 and entry_price > stop_price:
                cost = shares * entry_price
                if ACCOUNT_BALANCE >= cost:
                    positions[symbol] = {
                        'entry_price': entry_price,
                        'shares': shares,
                        'stop': stop_price,
                        'target': target_price,
                        'entry_time': now
                    }
                    last_trade_time[symbol] = now
                    ACCOUNT_BALANCE -= cost
                    log_trade(symbol, "BUY", entry_price, shares)
                    print(f"BUY {symbol} @ ${entry_price:.2f} | {shares}sh | Target ${target_price:.2f}")

# ============================= LOG =============================
def log_trade(symbol, action, price, shares, pnl=None, fees=0):
    trade = {
        'time': datetime.now().strftime("%H:%M:%S"),
        'symbol': symbol,
        'action': action,
        'price': price,
        'shares': shares,
        'pnl': pnl,
        'fees': fees,
        'balance': ACCOUNT_BALANCE
    }
    trade_log.append(trade)

def close_all(reason="Manual"):
    for symbol in list(positions.keys()):
        price = fmp_current_price(symbol) or positions[symbol]['entry_price']
        fees, net = calculate_sell_fees(positions[symbol]['shares'], price)
        pnl = net - (positions[symbol]['shares'] * positions[symbol]['entry_price'])
        ACCOUNT_BALANCE += net
        log_trade(symbol, f"SELL ({reason})", price, positions[symbol]['shares'], pnl, fees)
        print(f"CLOSE {symbol} @ ${price:.2f} | Net: ${pnl:.2f}")
        positions.pop(symbol)

# ============================= MAIN =============================
def main():
    print("CASH ACCOUNT MOMENTUM BOT STARTED")
    print(f"Balance: ${ACCOUNT_BALANCE:,.2f} | NO PDT | MAX 8 POSITIONS")

    schedule.every().hour.at(":00").do(scan_and_trade)
    schedule.every().hour.at(":15").do(scan_and_trade)
    schedule.every().hour.at(":30").do(scan_and_trade)
    schedule.every().hour.at(":45").do(scan_and_trade)

    scan_and_trade()

    while True:
        schedule.run_pending()
        time.sleep(10)

if __name__ == "__main__":
    main()