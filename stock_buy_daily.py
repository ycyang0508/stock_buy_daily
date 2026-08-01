from traceback import StackSummary
from turtle import st
import kgisuperpy as kgi
import pandas as pd
import numpy as np
import getpass
import requests
from datetime import date, timedelta
from flask import Flask, jsonify, render_template
import pandas as pd
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler

import step1_my_kgi_func
import step1_stocklist_func
import step2_my_twse_func
import step2_my_finmind_func
import step3_indicators
import step3_process_op
import step4_buy_decide
import step5_out_to_excel
import misc_func
import step6_web_func


FINMIND_URL = "https://api.finmindtrade.com/api/v4/data"

latest_results = []
latest_update_time_str = ""

def get_action_advice(row: dict) -> tuple[str, str, str]:
    close = row.get("close")
    ma20 = row.get("ma20")
    rsi14 = row.get("rsi14")
    vol5 = row.get("vol_ratio_5")
    vol20 = row.get("vol_ratio_20")
    score = row.get("scope", 0)

    if close is None or ma20 is None:
        return ("觀望", "-", "資料不足")

    stop_loss = round(ma20 * 0.98, 2)

    if score >= 0.7 and vol5 is not None and vol20 is not None:
        if vol5 >= 1.5 and vol20 >= 1.2:
            if rsi14 is not None and rsi14 >= 68:
                return ("分批買", f"{stop_loss}", "量價強，但 RSI 偏高，避免一次追價")
            return ("可買進", f"{stop_loss}", "量價結構佳，可留意進場")
        return ("分批買", f"{stop_loss}", "分數達標，但量能未完全共振")

    if score >= 0.6:
        return ("觀察", f"{stop_loss}", "接近買點，等量能或價格再確認")

    return ("觀望", f"{stop_loss}", "分數不足，暫不建議進場")

def refresh_data():
    global latest_results, latest_update_time_str
    run_daily_check(holding_custom_sel=1)    
    latest_update_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"Data refreshed at {latest_update_time_str}")


def start_scheduler():
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        func=refresh_data,
        trigger="interval",
        minutes=1,   # 每 1 分鐘更新一次
        id="stock_refresh_job",
        replace_existing=True
    )
    scheduler.start()
    return scheduler

def create_app():
    app = Flask(__name__)
        
    html_str = "Hello, World!"
    df = pd.DataFrame(latest_results)
    
    df["close"] = df["close"].map(lambda x: f"{x:.2f}" if pd.notnull(x) else "")
    df["ma5"] = df["ma5"].map(lambda x: f"{x:.2f}" if pd.notnull(x) else "")
    df["ma20"] = df["ma20"].map(lambda x: f"{x:.2f}" if pd.notnull(x) else "")
    df["ma60"] = df["ma60"].map(lambda x: f"{x:.2f}" if pd.notnull(x) else "")
    df["rsi14"] = df["rsi14"].map(lambda x: f"{x:.2f}" if pd.notnull(x) else "")
    df["vol_ratio_m5"] = df["vol_ratio_m5"].map(lambda x: f"{x:.2f}" if pd.notnull(x) else "")
    df["vol_ratio_m20"] = df["vol_ratio_m20"].map(lambda x: f"{x:.2f}" if pd.notnull(x) else "")
    df["scope"] = df["scope"].map(lambda x: f"{x:.1f}" if pd.notnull(x) else "")

    table_html = df.to_html(
            classes='stock-table',
            index=False,
            border=0
    )
    stocks = df.to_dict('records')
    
    @app.route('/')
    def index():
        table_html = df.to_html(classes='table', index=False)
        return render_template(
                   'stock_table.template',
                   stocks=stocks,
                   update_time=latest_update_time_str)
    return app

def run_app():
    app = create_app()
    app.run(debug=True, host='0.0.0.0')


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
def run_daily_check(holding_custom_sel: int = 0,buy_scope_thr :float = 0.6, output_dir: str = "./output_dir/", write_excel: bool = False):
    if (holding_custom_sel == 0):
        holdings = step1_my_kgi_func.get_kgi_holdings()
    else:
        holdings = step1_stocklist_func.get_stock_list()

    orders = []
    all_results = []
    indicator_records = []

    #stock_name_map = _get_stock_name_map()

    for h in holdings:
        stock_no = str(h["stock_no"]).strip()  # 強制轉字串，避免 0050 這類代號被當數字處理掉開頭的0
        stock_name = h.get("stock_name", "")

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
                "vol_ratio_m5": None,
                "vol_ratio_m20": None,
                "weight_pct": h.get("weight_pct"),
                "reasons": "無歷史資料"
            })
            continue

        hist = step3_indicators.compute_indicators(hist)
        hist["scope"] = 0
        hist["stock_no"] = stock_no
        hist["stock_name"] = stock_name
        indicator_records.append(hist)
    
        #step3_process_op.do_process_op(hist)
        #fig = misc_func.do_process_op(hist)


        # decision = step4_buy_decide.ma20_decide_buy(hist, holding_info=h)
        decision = step4_buy_decide.decide_buy(hist,buy_scope_thr=buy_scope_thr)

        reasons_str = ", ".join(decision["reasons"]) if decision.get("reasons") else ""

        last_row = hist.iloc[-1]

        result_row = {
            "scope": decision["score"],
            "stock_no": stock_no,
            "stock_name": stock_name,
            "close": decision["close"],
            "ma5": last_row.get("ma5_ta"),
            "ma20": last_row.get("ma20_ta"),
            "ma60": last_row.get("ma60_ta"),
            "rsi14": last_row.get("rsi14_ta"),
            "vol_ratio_m5": last_row.get("vol_ratio_5"),
            "vol_ratio_m20": last_row.get("vol_ratio_20"),
            "reasons": reasons_str,
            "buy": decision["buy"]
        }

        action, stop_loss, risk_note = get_action_advice(result_row)
        result_row["action"] = action
        result_row["stop_loss"] = stop_loss
        result_row["risk_note"] = risk_note

        all_results.append(result_row)

        if decision["buy"]:
            orders.append({
                "scope":  decision["score"],
                "stock_no": stock_no,
                "stock_name": stock_name,
                "price": decision["close"],
                "reasons": reasons_str
            })

    #sort with scope desc
    all_results.sort(key=lambda x: x["scope"], reverse=True)
    orders.sort(key=lambda x: x["scope"], reverse=True)

    if write_excel:
        step5_out_to_excel._export_to_excel(all_results, indicator_records, holding_custom_sel, output_dir)    
        for o in orders:
            print(f"[scope={o['scope']}] {o['stock_no']} {o['stock_name']}: 建議買進 @ {o['price']}｜原因：{o['reasons']}")

    global latest_results, latest_update_time_str
    latest_results = all_results
    latest_update_time = datetime.now()
    latest_update_time_str = latest_update_time.strftime("%Y-%m-%d %H:%M:%S")
    print("run_daily_check done")
    return orders

if __name__ == "__main__":
    #today_orders = run_daily_check(0)
    #today_orders = run_daily_check(1)
    refresh_data()
    scheduler = start_scheduler()

    run_app()
    
     