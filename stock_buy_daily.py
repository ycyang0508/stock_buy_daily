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
import step3_indicators
import step4_buy_decide

def get_kgi_holdings() -> list[dict]:
    client = step1_my_kgi_func.mykgi()
    return client.get_kgi_holdings()  # 已包含 login -> 取得庫存 -> 轉格式 -> logout

# ---------- 主流程 ----------
def run_daily_check(budget_per_stock: float = 2000.0):
    holdings = get_kgi_holdings()
    orders = []

    for h in holdings:
        stock_no = h["stock_no"]
        hist = step2_my_twse_func.fetch_twse_history(stock_no, months_back=6)
        if hist.empty:
            continue
        hist = step3_indicators.compute_indicators(hist)
        decision = step4_buy_decide.decide_buy(hist, holding_info=h)

        if decision["buy"]:
            price = decision["close"]
            shares = int(budget_per_stock // price)  # 零股張數，price*shares <= 2000
            if shares > 0:
                orders.append({
                    "stock_no": stock_no,
                    "price": price,
                    "shares": shares,
                    "cost": round(price * shares, 2),
                    "reasons": decision["reasons"]
                })

    return orders

if __name__ == '__main__':
     
    today_orders = run_daily_check()
    for o in today_orders:
        print(f"{o['stock_no']}: 買 {o['shares']} 股 @ {o['price']}"
              f"（共 NT${o['cost']}）｜原因：{', '.join(o['reasons'])}")


    # 測試用
    #holdings = get_kgi_holdings()
    #print(holdings)
    
