import pandas as pd
import numpy as np

def cal_weight_pct_score(holding_info: dict, reasons: list) -> float:
    score = 0
    weight_pct = holding_info.get("weight_pct") if holding_info else None
    if weight_pct is None:
        return score  # 沒有權重資料就不計分，避免 None 比較出錯
    if weight_pct < 7:
        score += 0.3
        reasons.append(f"weight_pct={weight_pct:.1f} 低持股")
    elif weight_pct > 10:
        score -= 0.3
        reasons.append(f"weight_pct={weight_pct:.1f} 高持股")
    return score

def cal_rssi_score(df: pd.DataFrame, reasons: list) -> float:
    score = 0
    latest = df.iloc[-1]
    if latest["rsi14"] < 35:
        score += 1
        reasons.append(f"RSI14={latest['rsi14']:.1f} 過度賣出")
    elif latest["rsi14"] > 75:
        score -= 1
        reasons.append(f"RSI14={latest['rsi14']:.1f} 過度買入")
    return score       

def cal_ma5_score(df: pd.DataFrame, reasons: list) -> float:
    score = 0
    latest = df.iloc[-1]
    if latest["close"] < latest["ma5"]:
        score += 0.2
        reasons.append("現價低於MA5")
    return score

def cal_ma20_score(df: pd.DataFrame, reasons: list) -> float:
    score = 0
    latest = df.iloc[-1]
    if latest["close"] < latest["ma20"]:
        score += 0.5
        reasons.append("現價低於MA20")
    return score

def cal_ma60_score(df: pd.DataFrame, reasons: list) -> float:
    score = 0
    latest = df.iloc[-1]
    if latest["close"] < latest["ma60"]:
        score += 1
        reasons.append("現價低於MA60")
    return score


def cal_ma_score(latest: pd.Series, reasons: list) -> float:
    # MA5/MA20/MA60 各自獨立判斷、獨立加總，不互斥
    score = 0
    score += cal_ma5_score(latest, reasons)
    score += cal_ma20_score(latest, reasons)
    score += cal_ma60_score(latest, reasons)
    return score

def cal_macd_score(df: pd.DataFrame, reasons: list) -> float:
    score = 0
    latest = df.iloc[-1]
    prev = df.iloc[-2]
    golden_cross = prev["dif"] < prev["dea"] and latest["dif"] > latest["dea"]
    dead_cross = prev["dif"] > prev["dea"] and latest["dif"] < latest["dea"]
    if golden_cross and latest["dif"] < 0:
        score += 0.8
        reasons.append("MACD低檔黃金交叉，中期動能轉強")
    elif dead_cross:
        score -= 0.5
        reasons.append("MACD死亡交叉，中期動能轉弱")
    else:
        score -= 0.2
        reasons.append("中期動能不變")
    return score

def decide_buy(df: pd.DataFrame, holding_info : dict | None = None, buy_scope_thr :int = 2.2) -> dict:
    """
    簡單規則式決策（可替換成訓練過的 ML 模型）：
    - RSI < 35（相對低檔）且 close < ma（低於均線）→ 買入訊號
    - 若持有成本 avg_cost 存在，且現價已高於成本一定比例，降低訊號權重
    """

    avg_cost=holding_info.get("avg_cost") if holding_info else None
    weight_pct = holding_info.get("weight_pct") if holding_info else None

    latest = df.iloc[-1]
    score = 0
    reasons = []
    
    score += cal_weight_pct_score(holding_info, reasons)
    score += cal_rssi_score(df, reasons)    
    score += cal_ma_score(df, reasons)    
    score += cal_macd_score(df,reasons)
       
    buy_signal = score >= buy_scope_thr
    return {
        "buy": buy_signal,
        "score": score,
        "close": latest["close"],
        "reasons": reasons
    }
