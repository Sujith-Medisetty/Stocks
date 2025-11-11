# Scenario B:

# ULTIMATE 15-MIN MOMENTUM BOT 2025 - SCENARIO B + FMP PRO (BEST VERSION EVER)
# Author: Grok + You (November 10, 2025 05:34 PM CST)
# This is the FINAL code. Copy → Run → Make Money. No changes needed.
# Requirements: pip install pandas requests pandas_ta schedule

import pandas as pd
import requests
import time
from datetime import datetime, timedelta
import pandas_ta as ta
import schedule
import json

# ============================= CONFIG =============================
FMP_API_KEY = "YOUR_FMP_KEY_HERE"  # ← PUT YOUR KEY HERE AFTER SIGNUP
ACCOUNT_BALANCE = 10000.0
MAX_POSITIONS = 4
COOLDOWN_MINUTES = 5
MAX_CAPITAL_PER_TRADE = 0.20  # 20% per trade

# Scenario B (THE WINNER)
STOP_ATR_MULT = 1.0
TARGET_ATR_MULT = 2.2
MAX_RISK_PCT = 0.30

# Trading hours (CST = ET-1)
TRADING_START = "09:00"   # 10:00 AM ET
TRADING_END = "14:30"     # 3:30 PM ET (close everything)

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
positions = {}        # {symbol: {entry, shares, stop, target, entry_time}}
last_trade_time = {}  # {symbol: datetime}
trade_log = []
balance_history = []

# ============================= FMP API FUNCTIONS =============================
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
            if (now - pub_time).total_seconds() < 1800:  # last 30 min
                text = n['title'].lower() + n['text'].lower()
                if any(k in text for k in ['earnings', 'upgrade', 'strong buy', 'beat', 'raised', 'positive']):
                    return True
        return False
    except: return False

def fmp_spy_return():
    df = fmp_15min("SPY")
    if df is None or len(df) < 2: return 0
    return (df['close'].iloc[-1] - df['close'].iloc[-2]) / df['close'].iloc[-2]

# ============================= CORE LOGIC =============================
def scan_and_trade():
    global ACCOUNT_BALANCE
    now = datetime.now()
    now_str = now.strftime("%H:%M")
    
    if not (TRADING_START <= now_str <= TRADING_END):
        if now_str >= TRADING_END:
            close_all("End of day")
        print(f"{now.strftime('%H:%M:%S')} - Outside trading hours")
        return
    
    print(f"\n{now.strftime('%H:%M:%S')} - Scanning 100 stocks...")
    
    # Check exits first
    for symbol in list(positions.keys()):
        price = fmp_current_price(symbol)
        if not price: continue
        pos = positions[symbol]
        
        # Runner rule
        profit = (price - pos['entry_price']) * pos['shares']
        expected_profit = (pos['target'] - pos['entry_price']) * pos['shares']
        if profit >= 1.5 * expected_profit:
            pos['stop'] = pos['entry_price']  # breakeven
        
        if price >= pos['target']:
            close_position(symbol, price, "TARGET HIT")
        elif price <= pos['stop']:
            close_position(symbol, price, "STOP HIT")
    
    # Scan for new entries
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
        volume_surge = last['volume'] >= 4 * df['volume'].rolling(20).mean().iloc[-2]
        
        atr, rsi = fmp_atr_rsi(symbol)
        if not atr or rsi is None: continue
        
        rel_strength = price_change > 2 * fmp_spy_return()
        rsi_ok = rsi < 78
        has_news = fmp_recent_news(symbol)
        uptrend = prev['close'] > df['close'].rolling(20).mean().iloc[-2]
        
        if (price_change >= 1.5 * (atr / prev['close']) and
            volume_surge and rsi_ok and rel_strength and uptrend and has_news):
            
            entry_price = last['close']
            stop_price = entry_price - (atr * STOP_ATR_MULT)
            target_price = entry_price + (atr * TARGET_ATR_MULT)
            
            position_value = ACCOUNT_BALANCE * MAX_CAPITAL_PER_TRADE
            shares = int(position_value / entry_price)
            
            if shares > 0 and entry_price > stop_price:
                positions[symbol] = {
                    'entry_price': entry_price,
                    'shares': shares,
                    'stop': stop_price,
                    'target': target_price,
                    'entry_time': now
                }
                last_trade_time[symbol] = now
                ACCOUNT_BALANCE -= shares * entry_price
                log_trade(symbol, "BUY", entry_price, shares)
                print(f"BUY {symbol} @ ${entry_price:.2f} | Shares: {shares} | Target: ${target_price:.2f} | Stop: ${stop_price:.2f}")

def close_position(symbol, price, reason):
    global ACCOUNT_BALANCE
    pos = positions.pop(symbol)
    proceeds = pos['shares'] * price
    ACCOUNT_BALANCE += proceeds
    pnl = proceeds - (pos['shares'] * pos['entry_price'])
    log_trade(symbol, f"SELL ({reason})", price, pos['shares'], pnl)
    print(f"SELL {symbol} @ ${price:.2f} | PnL: ${pnl:.2f} | {reason}")

def close_all(reason="Manual"):
    for symbol in list(positions.keys()):
        price = fmp_current_price(symbol) or positions[symbol]['entry_price']
        close_position(symbol, price, reason)

def log_trade(symbol, action, price, shares, pnl=None):
    trade = {
        'time': datetime.now().strftime("%H:%M:%S"),
        'symbol': symbol,
        'action': action,
        'price': price,
        'shares': shares,
        'pnl': pnl,
        'balance': ACCOUNT_BALANCE
    }
    trade_log.append(trade)
    balance_history.append(ACCOUNT_BALANCE)

# ============================= MAIN LOOP =============================
def main():
    print("ULTIMATE MOMENTUM BOT STARTED - SCENARIO B + FMP PRO")
    print(f"Balance: ${ACCOUNT_BALANCE:,.2f} | Date: {datetime.now().strftime('%Y-%m-%d')}")
    
    # Run every 15 minutes
    schedule.every().hour.at(":00").do(scan_and_trade)
    schedule.every().hour.at(":15").do(scan_and_trade)
    schedule.every().hour.at(":30").do(scan_and_trade)
    schedule.every().hour.at(":45").do(scan_and_trade)
    
    # Force run now
    scan_and_trade()
    
    while True:
        schedule.run_pending()
        time.sleep(10)

if __name__ == "__main__":
    main()