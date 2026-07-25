import pandas as pd
import numpy as np
import getpass
import requests
from datetime import date, timedelta

TWSE_URL = "https://www.twse.com.tw/exchangeReport/STOCK_DAY"
def fetch_twse_month(stock_no: str, yyyymm: str) -> pd.DataFrame:
    resp = requests.get(TWSE_URL, params={
        "response": "json",
        "date": f"{yyyymm}01",
        "stockNo": stock_no
    }, timeout=10)
    data = resp.json()
    if data.get("stat") != "OK" or not data.get("data"):
        return pd.DataFrame()
    df = pd.DataFrame(data["data"], columns=data["fields"])
    df.columns = ["date", "volume", "amount", "open", "high", "low", "close", "change", "trades", "comment"]
    for col in ["open", "high", "low", "close"]:
        df[col] = pd.to_numeric(df[col].str.replace(",", ""), errors="coerce")
    return df

def fetch_twse_history(stock_no: str, months_back: int = 6) -> pd.DataFrame:
    today = date.today()
    frames = []
    for i in range(months_back):
        m = today.replace(day=1) - pd.DateOffset(months=i)
        yyyymm = m.strftime("%Y%m")
        df = fetch_twse_month(stock_no, yyyymm)
        if not df.empty:
            frames.append(df)
    if not frames:
        return pd.DataFrame()
    full = pd.concat(frames).sort_values("date").reset_index(drop=True)
    return full