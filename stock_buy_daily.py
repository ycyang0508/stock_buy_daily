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


def create_app():
    
    global latest_results, latest_update_time_str
    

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
        days=1,   # 每 1 天更新一次
        id="stock_refresh_job",
        replace_existing=True
    )
    scheduler.start()
    return scheduler

def detect_trend_state(row):
    close = row["close"]
    ma20 = row["ma20"]
    ma60 = row["ma60"]
    ma240 = row["ma240"]

    if close > ma20 > ma60 > ma240:
        return "強勢多頭"
    elif close > ma20 and close > ma60:
        return "多頭"
    elif close < ma20 < ma60 < ma240:
        return "強勢空頭"
    elif close < ma20 and close < ma60:
        return "空頭"
    else:
        return "盤整"


def detect_momentum_state(row):
    rsi = row["rsi14"]

    if rsi >= 70:
        return "強勢延伸"
    elif rsi >= 60:
        return "動能偏強"
    elif rsi <= 30:
        return "超賣"
    elif rsi <= 40:
        return "動能偏弱"
    else:
        return "動能中性"


def detect_volume_state(row):
    vol_ratio = row["vol_ratio_m20"]

    if vol_ratio >= 2.0:
        return "爆量"
    elif vol_ratio >= 1.5:
        return "量能放大"
    elif vol_ratio <= 0.8:
        return "量縮"
    else:
        return "量能正常"


def detect_ma_structure(row):
    close = row["close"]
    ma20 = row["ma20"]
    ma60 = row["ma60"]
    ma240 = row["ma240"]

    if close > ma20 and close > ma60 and close > ma240:
        return "站上主要均線"
    elif close < ma20 and close < ma60 and close < ma240:
        return "跌破主要均線"
    else:
        return "均線位置分歧"


def build_warning_flags(row):
    flags = []

    close = row["close"]
    ma20 = row["ma20"]
    ma60 = row["ma60"]
    rsi = row["rsi14"]
    vol_ratio = row["vol_ratio_m20"]

    trend_state = detect_trend_state(row)

    if trend_state in ["強勢多頭", "多頭"]:
        if close < ma20:
            flags.append("失守短期支撐")
        if rsi < 50:
            flags.append("動能轉弱")
    elif trend_state in ["強勢空頭", "空頭"]:
        if vol_ratio >= 2.0 and rsi < 30:
            flags.append("恐慌性賣壓")
    else:
        if close < ma20 and close < ma60:
            flags.append("區間下緣轉弱")
        if close > ma20 and vol_ratio >= 1.5:
            flags.append("區間上緣突破嘗試")

    if close < ma60:
        flags.append("跌破中期均線")

    return flags if flags else ["無明顯警示"]


def summarize_indicators(row):
    return {
        "trend": detect_trend_state(row),
        "momentum": detect_momentum_state(row),
        "volume": detect_volume_state(row),
        "ma_structure": detect_ma_structure(row),
        "range_state": "突破區間高點" if row["breakout_20d"] else "仍在區間內",
        "warning_flags": build_warning_flags(row)
    }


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
        hist = step2_my_finmind_func.fetch_finmind_history(stock_no, months_back=24)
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
            "close": last_row["close"],
            "ma5": last_row.get("ma5"),
            "ma20": last_row.get("ma20"),
            "ma60": last_row.get("ma60"),
            "rsi14": last_row.get("rsi14"),
            "vol_ratio_m5": last_row.get("vol_ratio_m5"),
            "vol_ratio_m20": last_row.get("vol_ratio_m20"),
            "reasons": reasons_str,
            "buy": decision["buy"]
        }
                
        result_row.update(summarize_indicators(last_row))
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
    #all_results.sort(key=lambda x: x["scope"], reverse=True)
    #orders.sort(key=lambda x: x["scope"], reverse=True)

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
    
     