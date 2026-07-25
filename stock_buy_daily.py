from traceback import StackSummary
from turtle import st
import kgisuperpy as kgi
import pandas as pd
import numpy as np
import getpass
import requests
from datetime import date, timedelta

import step1_my_kgi_func
import step2_my_twse_func
import step2_my_finmind_func
import step3_indicators
import step4_buy_decide
import step5_out_to_excel


FINMIND_URL = "https://api.finmindtrade.com/api/v4/data"

def _get_stock_name_map(token: str = "") -> dict:
    """
    透過 FinMind TaiwanStockInfo dataset 取得「股票代號→中文名稱」對照表。
    這個 dataset 一次回傳全市場(上市+上櫃)代號與名稱，適合快取起來重複使用。
    """
    params = {"dataset": "TaiwanStockInfo"}
    if token:
        params["token"] = token
    try:
        resp = requests.get(FINMIND_URL, params=params, timeout=10)
        payload = resp.json()
        if payload.get("status") != 200 or not payload.get("data"):
            return {}
        info_df = pd.DataFrame(payload["data"])
        info_df["stock_id"] = info_df["stock_id"].astype(str)
        return dict(zip(info_df["stock_id"], info_df["stock_name"]))
    except Exception:
        return {}


# ---------- 主流程 ----------
def run_daily_check(holding_custom_sel: int = 0,buy_scope_thr :int = 2.2, output_dir: str = "./output_dir/", write_excel: bool = True):
    holdings = step1_my_kgi_func.get_kgi_holdings(holding_custom_sel)
    orders = []
    all_results = []
    indicator_records = []

    stock_name_map = _get_stock_name_map()

    for h in holdings:
        stock_no = str(h["stock_no"]).strip()  # 強制轉字串，避免 0050 這類代號被當數字處理掉開頭的0
        stock_name = stock_name_map.get(stock_no, "")

        # hist = step2_my_twse_func.fetch_twse_history(stock_no, months_back=6)
        hist = step2_my_finmind_func.fetch_finmind_history(stock_no, months_back=6)
        if hist.empty:
            all_results.append({
                "scope": 0,
                "stock_no": stock_no,
                "stock_name": stock_name,
                "buy": False,
                "close": None,
                "ma5": None,
                "ma20": None,
                "ma60": None,
                "rsi14": None,                
                "weight_pct": h.get("weight_pct"),
                "reasons": "無歷史資料"
            })
            continue

        hist = step3_indicators.compute_indicators(hist)
        hist["scope"] = 0
        hist["stock_no"] = stock_no
        hist["stock_name"] = stock_name
        indicator_records.append(hist)

        # decision = step4_buy_decide.ma20_decide_buy(hist, holding_info=h)
        decision = step4_buy_decide.decide_buy(hist, holding_info=h,buy_scope_thr=buy_scope_thr)

        reasons_str = ", ".join(decision["reasons"]) if decision.get("reasons") else ""

        last_row = hist.iloc[-1]

        all_results.append({
            "scope": decision["score"],
            "stock_no": stock_no,
            "stock_name": stock_name,            
            "close": decision["close"],
            "ma5": last_row.get("ma5"),
            "ma20": last_row.get("ma20"),
            "ma60": last_row.get("ma60"),
            "rsi14": last_row.get("rsi14"),
            "weight_pct": h.get("weight_pct"),
            "reasons": reasons_str,
            "buy": decision["buy"]
        })

        if decision["buy"]:
            orders.append({
                "scope":  decision["score"],
                "stock_no": stock_no,
                "stock_name": stock_name,
                "price": decision["close"],
                "reasons": reasons_str
            })

    if write_excel:
        step5_out_to_excel._export_to_excel(all_results, indicator_records, holding_custom_sel, output_dir)

    return orders




if __name__ == "__main__":
    today_orders = run_daily_check(0,2.0)
    for o in today_orders:
        print(f"[scope={o['scope']}] {o['stock_no']} {o['stock_name']}: 建議買進 @ {o['price']}｜原因：{o['reasons']}")

    today_orders = run_daily_check(1,2.5)
    for o in today_orders:
        print(f"[scope={o['scope']}] {o['stock_no']} {o['stock_name']}: 建議買進 @ {o['price']}｜原因：{o['reasons']}")

    # 測試用
    # holdings = get_kgi_holdings()
    # print(holdings)