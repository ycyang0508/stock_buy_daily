import pandas as pd
import numpy as np

def weighted_group_score(items: list[tuple[float, float]]) -> float:
    valid = [(s, w) for s, w in items if s is not None and w > 0]
    if not valid:
        return 0.5
    total_w = sum(w for _, w in valid)
    return sum(s * w for s, w in valid) / total_w


def detect_trend_regime(df: pd.DataFrame) -> str:
    latest = df.iloc[-1]
    if latest["ma5_ta"] > latest["ma20_ta"] > latest["ma60_ta"]:
        return "bullish"
    elif latest["ma5_ta"] < latest["ma20_ta"] < latest["ma60_ta"]:
        return "bearish"
    else:
        return "sideways"


def score_trend_regime(df: pd.DataFrame, reasons: list) -> float:
    regime = detect_trend_regime(df)
    if regime == "bullish":
        reasons.append("趨勢格局：牛市")
        return 0.8
    elif regime == "bearish":
        reasons.append("趨勢格局：熊市")
        return 0.2
    else:
        reasons.append("趨勢格局：盤整")
        return 0.5


def score_ma_bias(df: pd.DataFrame, reasons: list, lookback: int = 20) -> float:
    if len(df) < lookback:
        return 0.5

    regime = detect_trend_regime(df)
    bias20 = df["close"] / df["ma20_ta"] - 1
    latest_bias = bias20.iloc[-1]
    recent_bias = bias20.tail(lookback)
    pct_rank = (recent_bias < latest_bias).sum() / len(recent_bias)

    if regime == "bullish":
        if pct_rank <= 0.2:
            reasons.append(f"多頭中乖離率{latest_bias:.1%}位於近{lookback}期相對低點")
            return 0.9
        elif pct_rank <= 0.5:
            return 0.7
        else:
            return 0.4

    elif regime == "bearish":
        if pct_rank <= 0.2:
            reasons.append(f"空頭中乖離率{latest_bias:.1%}相對更負，風險較高")
            return 0.2
        elif pct_rank <= 0.5:
            return 0.4
        else:
            return 0.5

    else:
        return 0.5


def score_rsi(df: pd.DataFrame, reasons: list, lookback: int = 20) -> float:
    if len(df) < lookback:
        return 0.5

    latest = df.iloc[-1]
    regime = detect_trend_regime(df)
    recent_rsi = df["rsi14_ta"].tail(lookback)
    pct_rank = (recent_rsi < latest["rsi14_ta"]).sum() / len(recent_rsi)
    rsi_val = latest["rsi14_ta"]

    if regime == "bullish":
        if pct_rank <= 0.2:
            reasons.append(f"多頭中 RSI14={rsi_val:.1f} 為相對低點")
            return 0.9
        elif pct_rank <= 0.5:
            return 0.7
        else:
            return 0.4

    elif regime == "bearish":
        if pct_rank >= 0.8:
            reasons.append(f"空頭中 RSI14={rsi_val:.1f} 為相對高點")
            return 0.2
        elif pct_rank <= 0.2:
            reasons.append(f"空頭中 RSI14={rsi_val:.1f} 為相對低點")
            return 0.55
        else:
            return 0.35

    else:
        if latest["close"] > latest["ma60_ta"]:
            if rsi_val < 35:
                reasons.append(f"盤整偏多，RSI14={rsi_val:.1f}，偏低可布局")
                return 0.8
            elif rsi_val > 75:
                reasons.append(f"盤整偏多，RSI14={rsi_val:.1f}，短線過熱")
                return 0.2
            else:
                return 0.5
        else:
            if rsi_val < 35:
                return 0.6
            elif rsi_val > 75:
                return 0.3
            else:
                return 0.45


def score_macd(df: pd.DataFrame, reasons: list) -> float:
    if len(df) < 2:
        return 0.5

    latest = df.iloc[-1]
    prev = df.iloc[-2]
    golden_cross = prev["dif"] < prev["dea"] and latest["dif"] > latest["dea"]
    dead_cross = prev["dif"] > prev["dea"] and latest["dif"] < latest["dea"]

    if golden_cross and latest["dif"] < 0:
        reasons.append("MACD低檔黃金交叉")
        return 0.9
    elif golden_cross:
        return 0.7
    elif dead_cross:
        reasons.append("MACD死亡交叉")
        return 0.2
    else:
        return 0.5


def score_volume(df: pd.DataFrame, reasons: list) -> float:
    if len(df) < 20:
        return 0.5

    need_cols = ["close", "vol_ratio_5", "vol_ratio_20"]
    for c in need_cols:
        if c not in df.columns:
            return 0.5

    latest = df.iloc[-1]
    close_5 = df["close"].tail(5)

    if pd.isna(latest["vol_ratio_5"]) or pd.isna(latest["vol_ratio_20"]):
        return 0.5

    price_up = close_5.iloc[-1] > close_5.iloc[0] and close_5.iloc[-1] > close_5.iloc[-2]
    price_down = close_5.iloc[-1] < close_5.iloc[0] and close_5.iloc[-1] < close_5.iloc[-2]

    if price_up and latest["vol_ratio_5"] >= 1.5 and latest["vol_ratio_20"] >= 1.2:
        reasons.append("近5日走升且短中期量能同步放大")
        return 0.9
    elif price_up and latest["vol_ratio_5"] >= 1.3:
        reasons.append("近5日走升且量增")
        return 0.75
    elif price_up and latest["vol_ratio_5"] < 0.8:
        reasons.append("近5日走升但量縮")
        return 0.35

    elif price_down and latest["vol_ratio_5"] >= 1.5 and latest["vol_ratio_20"] >= 1.2:
        reasons.append("近5日走弱且短中期量能同步放大")
        return 0.1
    elif price_down and latest["vol_ratio_5"] >= 1.3:
        reasons.append("近5日走弱且量增")
        return 0.2
    elif price_down and latest["vol_ratio_5"] < 0.8:
        reasons.append("近5日走弱但量縮")
        return 0.6

    return 0.5

def score_volume_breakout(df: pd.DataFrame, reasons: list) -> float:
    if len(df) < 20:
        return 0.5

    need_cols = ["close", "vol_ratio_5", "vol_ratio_20"]
    for c in need_cols:
        if c not in df.columns:
            return 0.5

    latest = df.iloc[-1]
    close_5 = df["close"].tail(5)

    if pd.isna(latest["vol_ratio_5"]) or pd.isna(latest["vol_ratio_20"]):
        return 0.5

    ret_5 = close_5.iloc[-1] / close_5.iloc[0] - 1
    price_up = ret_5 > 0.02
    price_down = ret_5 < -0.02

    prev_high_20 = df["close"].iloc[-20:-1].max()
    prev_low_20 = df["close"].iloc[-20:-1].min()

    if price_up and latest["close"] > prev_high_20 and latest["vol_ratio_5"] >= 1.5 and latest["vol_ratio_20"] >= 1.2:
        reasons.append("近5日走升且爆量突破近20日高點")
        return 1.0

    if price_down and latest["close"] < prev_low_20 and latest["vol_ratio_5"] >= 1.5 and latest["vol_ratio_20"] >= 1.2:
        reasons.append("近5日走弱且爆量跌破近20日低點")
        return 0.0

    if price_up and latest["vol_ratio_5"] >= 1.5:
        reasons.append("近5日走升且放量")
        return 0.8

    if price_down and latest["vol_ratio_5"] >= 1.5:
        reasons.append("近5日走弱且放量")
        return 0.2

    return 0.5


def decide_buy(df: pd.DataFrame, buy_scope_thr: float = 0.6) -> dict:
    latest = df.iloc[-1]
    reasons = []

    trend_score = weighted_group_score([
        (score_trend_regime(df, reasons), 0.4),
        (score_ma_bias(df, reasons), 0.6),
    ])

    momentum_score = weighted_group_score([
        (score_rsi(df, reasons), 0.6),
        (score_macd(df, reasons), 0.4),
    ])

    volume_score = weighted_group_score([
        (score_volume(df, reasons), 0.7),
        (score_volume_breakout(df, reasons), 0.3),
    ])

    group_scores = {
        "trend": round(trend_score, 3),
        "momentum": round(momentum_score, 3),
        "volume": round(volume_score, 3),
    }

    total_score = sum(group_scores.values()) / len(group_scores)
    buy_signal = total_score >= buy_scope_thr

    return {
        "buy": buy_signal,
        "score": round(total_score, 3),
        "group_scores": group_scores,
        "close": latest["close"],
        "reasons": reasons
    }