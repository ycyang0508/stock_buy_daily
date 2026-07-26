import pandas as pd
import numpy as np
import requests
from datetime import date, timedelta

FINMIND_URL = "https://api.finmindtrade.com/api/v4/data"
FINMIND_TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJ1c2VyX2lkIjoieWN5YW5nIiwiZW1haWwiOiJ5Yy5hODg1MDYwN0BnbWFpbC5jb20iLCJ0b2tlbl92ZXJzaW9uIjoxfQ.hhlN_29hlvgohDy2C7_Mpdc0gXO2a8dzj_2Mg8sOCyM"  # 選填：到 https://finmindtrade.com/ 註冊取得 token，可提高 rate limit

def fetch_finmind_stock(stock_no: str, start_date: str, end_date: str = None, token: str = FINMIND_TOKEN) -> pd.DataFrame:
    """
    透過 FinMind TaiwanStockPrice dataset 抓取上市或上櫃股票的日線資料。
    stock_no: 股票代碼，例如 "2330"（上市）或 "6488"（上櫃），FinMind 會自動判斷市場別
    start_date, end_date: "YYYY-MM-DD" 格式；end_date 不填則抓到最新一個交易日
    """
    params = {
        "dataset": "TaiwanStockPrice",
        "data_id": stock_no,
        "start_date": start_date,
    }
    if end_date:
        params["end_date"] = end_date
    if token:
        params["token"] = token

    resp = requests.get(FINMIND_URL, params=params, timeout=10)
    payload = resp.json()

    if payload.get("status") != 200 or not payload.get("data"):
        return pd.DataFrame()

    df = pd.DataFrame(payload["data"])
    df = df.rename(columns={
        "Trading_Volume": "volume",
        "Trading_money": "amount",
        "max": "high",
        "min": "low",
        "spread": "change",
        "Trading_turnover": "trades",
    })
    cols = ["date", "volume", "amount", "open", "high", "low", "close", "change", "trades"]
    df = df[cols]

    for col in ["open", "high", "low", "close", "change"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def fetch_finmind_history(stock_no: str, months_back: int = 6, token: str = FINMIND_TOKEN) -> pd.DataFrame:
    """
    對應原本的 fetch_twse_history，抓過去 months_back 個月資料，
    FinMind 不需逐月呼叫，一次指定起訖日期即可。
    """
    end = date.today()
    start = (end.replace(day=1) - pd.DateOffset(months=months_back - 1)).date()

    df = fetch_finmind_stock(
        stock_no,
        start_date=start.strftime("%Y-%m-%d"),
        end_date=end.strftime("%Y-%m-%d"),
        token=token,
    )
    if df.empty:
        return df

    return df.sort_values("date").reset_index(drop=True)

def to_weekly(daily_df: pd.DataFrame, price_col="close") -> pd.DataFrame:
    """
    把每日股價resample成週資料，取每週最後一個交易日的收盤價作為代表
    'W-FRI' 代表每週以週五為結尾切分（可依市場調整成 'W-SUN' 等）
    """
    weekly = daily_df[price_col].resample("W-FRI").last().to_frame()
    weekly.columns = [price_col]
    return weekly