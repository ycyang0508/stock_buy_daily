import pandas as pd
import numpy as np
import pandas_ta as ta


# ---------- Step 3: 技術指標 + AI/規則決策 ----------
def compute_short_index(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["ma5"] = df["close"].rolling(5).mean()
    df["ma20"] = df["close"].rolling(20).mean()
    df["ma60"] = df["close"].rolling(60).mean()
    delta = df["close"].diff()
    #rsi14 = 100 - (100 / (1 + (delta.clip(lower=0).rolling(14).mean() / -delta.clip(upper=0).rolling(14).mean())))
    period = 14
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    rs = avg_gain / avg_loss
    df['rsi14'] = 100 - (100 / (1 + rs))
        
    return df

def compute_index_ta(df: pd.DataFrame) -> pd.DataFrame:

 
    df["ma5"] = df.ta.sma(length=5)
    df["ma20"] = df.ta.sma(length=20)
    df["ma60"] = df.ta.sma(length=60)
    
    if len(df) >= 120: df["ma120"] = df.ta.sma(length=120)
    else: df["ma120"] = float("nan")

    if len(df) >= 240: df["ma240"] = df.ta.sma(length=240)
    else: df["ma240"] = float("nan")

    df["rsi14"] = df.ta.rsi(length=14)
    #df["macd_ta"] = df.ta.macd(fast=12, slow=26, signal=9)["MACD_12_26_9"]
    macd_result = df.ta.macd(fast=12, slow=26, signal=9)
    macd_result.columns = ["dif", "macd_hist", "dea"]
    df = pd.concat([df, macd_result], axis=1)

    df["prev_20d_high"] = df["high"].rolling(20).max().shift(1)

    volume_col = None
    for c in ["volume", "trade_volume", "Trading_Volume"]:
        if c in df.columns:
            volume_col = c
            break

    if volume_col is not None:
        df["vol_ma5"] = df[volume_col].rolling(5).mean()
        df["vol_ma20"] = df[volume_col].rolling(20).mean()
        df["vol_ratio_m5"] = df[volume_col] / df["vol_ma5"]
        df["vol_ratio_m20"] = df[volume_col] / df["vol_ma20"]
        df["breakout_20d"] = (  (df["close"] > df["prev_20d_high"]) & (df["vol_ratio_m20"] >= 1.5)
    )


    return df


def calculate_macd(df, fast=12, slow=26, signal=9):
    df["ema_fast"] = df["close"].ewm(span=fast, adjust=False).mean()
    df["ema_slow"] = df["close"].ewm(span=slow, adjust=False).mean()
    df["dif"] = df["ema_fast"] - df["ema_slow"]
    df["dea"] = df["dif"].ewm(span=signal, adjust=False).mean()
    df["macd"] = df["dif"] - df["dea"]
    return df

def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    #dfOut_s = compute_short_index(df)
    #dfOut = calculate_macd(dfOut_s)   
    dfOut = compute_index_ta(df=df)
    
    return dfOut