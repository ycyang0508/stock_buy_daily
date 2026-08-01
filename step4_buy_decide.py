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

def cal_ma_score_adaptive(df: pd.DataFrame, reasons: list, lookback: int = 20) -> float:
    """
    改用乖離率(close/ma20-1)的相對百分位判斷，取代絕對的 close<ma:
    - 多頭排列: 找乖離率相對低點(股價相對均線的健康回檔) -> 加分
    - 空頭排列: 乖離率長期為負是常態，只在乖離率"相對更負"(加速趕底)時才示警扣分
    - 盤整格局: 維持中性，不加不扣分
    """
    score = 0
    if len(df) < lookback:
        return score

    latest = df.iloc[-1]
    regime = detect_trend_regime(df)

    bias20 = df["close"] / df["ma20_ta"] - 1
    latest_bias = bias20.iloc[-1]
    recent_bias = bias20.tail(lookback)
    pct_rank = (recent_bias < latest_bias).sum() / len(recent_bias)

    if regime == "bullish":
        if pct_rank <= 0.2:
            score += 1
            reasons.append(f"多頭排列中乖離率{latest_bias:.1%}為近{lookback}期相對低點，健康回檔布局點")
    elif regime == "bearish":
        if pct_rank <= 0.2:
            score -= 0.5
            reasons.append(f"空頭排列中乖離率{latest_bias:.1%}為近{lookback}期相對更負(加速趕底)，風險加大")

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
    
    return score



def detect_trend_regime(df: pd.DataFrame) -> str:
    """依均線排列判斷目前所處的趨勢格局"""
    latest = df.iloc[-1]
    if latest["ma5_ta"] > latest["ma20_ta"] > latest["ma60_ta"]:
        return "bullish"
    elif latest["ma5_ta"] < latest["ma20_ta"] < latest["ma60_ta"]:
        return "bearish"
    else:
        return "sideways"


def cal_rsi_score_adaptive(df: pd.DataFrame, reasons: list, lookback: int = 20) -> float:
    score = 0
    if len(df) < lookback:
        return score

    latest = df.iloc[-1]
    regime = detect_trend_regime(df)
    recent_rsi = df["rsi14_ta"].tail(lookback)
    pct_rank = (recent_rsi < latest["rsi14_ta"]).sum() / len(recent_rsi)
    rsi_val = latest["rsi14_ta"]          # 就是最新一筆的RSI14數值

    if regime == "bullish":
        reasons.append(f"趨勢: 牛市")
    elif regime == "bearish":
        reasons.append(f"趨勢: 熊市")
    else:
        reasons.append(f"趨勢: 盤整")

    if regime == "bullish":
        if pct_rank <= 0.2:
            score += 1
            reasons.append(f"多頭，RSI14={rsi_val:.1f}，位於近{lookback}期相對低點(百分位{pct_rank:.0%})，回檔布局點")
    elif regime == "bearish":
        if pct_rank >= 0.8:
            score -= 0.8
            reasons.append(f"空頭，RSI14={rsi_val:.1f}，位於近{lookback}期相對高點(百分位{pct_rank:.0%})，反彈動能近盡，加碼應更謹慎")
        elif pct_rank <= 0.2:
            score += 0.3
            reasons.append(f"空頭，但RSI14={rsi_val:.1f}仍為相對低點，小額謹慎加碼")
    else:
        long_term_bullish = latest["close"] > latest["ma60_ta"]
        if long_term_bullish:
            if rsi_val < 35:
                score += 1
                reasons.append(f"盤整，但中長期偏多(close>MA60)，RSI14={rsi_val:.1f}，逢低布局")
            elif rsi_val > 75:
                score -= 1
                reasons.append(f"盤整，但中長期偏多(close>MA60)，RSI14={rsi_val:.1f}，過熱應減碼")
        else:
            if rsi_val > 75:
                score -= 0.5
                reasons.append(f"盤整，但中長期偏空(close<MA60)，RSI14={rsi_val:.1f}，反彈過熱，提高警覺")
            elif rsi_val < 35:
                score += 0.3
                reasons.append(f"盤整，但中長期偏空(close<MA60)，RSI14={rsi_val:.1f}，小額謹慎布局")
    
    return score

import pandas as pd

def cal_volume_score(df: pd.DataFrame, reasons: list) -> float:
    score = 0

    if len(df) < 20:
        return score

    need_cols = ["close", "vol_ratio_5", "vol_ratio_20"]
    for c in need_cols:
        if c not in df.columns:
            return score

    latest = df.iloc[-1]
    prev = df.iloc[-2]

    if pd.isna(latest["vol_ratio_5"]) or pd.isna(latest["vol_ratio_20"]):
        return score

    price_up = latest["close"] > prev["close"]
    price_down = latest["close"] < prev["close"]

    # 價漲量增：短中期都放量，最強
    if price_up and latest["vol_ratio_5"] >= 1.5 and latest["vol_ratio_20"] >= 1.2:
        score += 0.8
        reasons.append("價漲且短中期量能同步放大，上漲有資金支持")

    # 價漲量增：只有短期明顯放量
    elif price_up and latest["vol_ratio_5"] >= 1.3:
        score += 0.5
        reasons.append("價漲量增，短線動能轉強")

    # 價漲量縮
    elif price_up and latest["vol_ratio_5"] < 0.8:
        score -= 0.3
        reasons.append("價漲量縮，追價意願不足")

    # 價跌量增：短中期都放量，偏空
    elif price_down and latest["vol_ratio_5"] >= 1.5 and latest["vol_ratio_20"] >= 1.2:
        score -= 0.8
        reasons.append("價跌且短中期量能同步放大，賣壓偏重")

    # 價跌量增：短期放量
    elif price_down and latest["vol_ratio_5"] >= 1.3:
        score -= 0.5
        reasons.append("價跌量增，短線賣壓升高")

    # 價跌量縮
    elif price_down and latest["vol_ratio_5"] < 0.8:
        score += 0.2
        reasons.append("價跌量縮，賣壓暫時不重")

    return score

def cal_volume_breakout_score(df: pd.DataFrame, reasons: list) -> float:
    score = 0

    if len(df) < 20:
        return score

    need_cols = ["close", "vol_ratio_5", "vol_ratio_20"]
    for c in need_cols:
        if c not in df.columns:
            return score

    latest = df.iloc[-1]
    prev_high_20 = df["close"].iloc[-20:-1].max()

    if pd.isna(latest["vol_ratio_5"]) or pd.isna(latest["vol_ratio_20"]):
        return score

    if latest["close"] > prev_high_20 and latest["vol_ratio_5"] >= 1.5 and latest["vol_ratio_20"] >= 1.2:
        score += 0.8
        reasons.append("爆量突破近20日高點，量價結構轉強")

    return score

def decide_buy(df: pd.DataFrame, holding_info: dict | None = None, buy_scope_thr:float=0) -> dict:
    """
    buy_scope_thr
    1.0–1.3	約1-2個較強訊號(如RSI相對低點+小額weight_pct加分)	訊號寬鬆，適合想要更多候選標的、自己再篩選一次
    1.5–1.8	需要2個中強訊號同時出現(如RSI回檔+MACD黃金交叉)	中等嚴格，兼顧訊號數量與品質，較適合大多數情境
    2.0–2.3	需要3個訊號同時成立	較嚴格，排除掉只有單一訊號的雜訊，聚焦真正共振的機會
    ≥2.5	幾乎要4個訊號全部到齊	非常嚴格，觸發次數會很少，適合資金有限、只想抓最強共振訊號
    """
    latest = df.iloc[-1]
    score = 0
    reasons = []
    #score += cal_weight_pct_score(holding_info, reasons)
    score += cal_rsi_score_adaptive(df, reasons)
    score += cal_ma_score_adaptive(df, reasons)   # 這裡從 cal_ma_score 改成新版
    score += cal_macd_score(df, reasons)    
    score += cal_volume_score(df, reasons)
    #score += cal_volume_breakout_score(df, reasons)
    buy_signal = score >= buy_scope_thr
    return {"buy": buy_signal, "score": round(score, 2), "close": latest["close"], "reasons": reasons}