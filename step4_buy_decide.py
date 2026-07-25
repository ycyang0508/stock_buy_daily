import pandas as pd
import numpy as np


def decide_buy(df: pd.DataFrame, holding_info : dict | None = None) -> dict:
    """
    簡單規則式決策（可替換成訓練過的 ML 模型）：
    - RSI < 35（相對低檔）且 close < ma20（低於月均線）→ 買入訊號
    - 若持有成本 avg_cost 存在，且現價已高於成本一定比例，降低訊號權重
    """

    avg_cost=holding_info.get("avg_cost") if holding_info else None
    weight_pct = holding_info.get("weight_pct") if holding_info else None

    latest = df.iloc[-1]
    score = 0
    reasons = []

    if (weight_pct < 8):
        score += 1
        reasons.append(f"weight_pct={weight_pct:.1f} 低持股")

    if latest["rsi14"] < 35:
        score += 1
        reasons.append(f"RSI14={latest['rsi14']:.1f} 偏低檔")
    if latest["close"] < latest["ma20"]:
        score += 1
        reasons.append("現價低於MA20")
    if latest["ma5"] > df["ma5"].iloc[-2]:
        score += 0.5
        reasons.append("MA5轉為上揚")

    if avg_cost and latest["close"] > avg_cost * 1.1:
        score -= 1
        reasons.append("現價已高於持有成本10%以上，降低加碼意願")

    buy_signal = score >= 1.5
    return {
        "buy": buy_signal,
        "score": score,
        "close": latest["close"],
        "reasons": reasons
    }