import os
import pandas as pd
import numpy as np
import getpass
from datetime import datetime



def get_stock_summary() -> pd.DataFrame:
    column = ["Symbol", "SymbolName", "NETQTY0", "AVG_PRICE0", "ASSET", "NETPL_TWD", "NETPL", "O_RQTY"  ]
    data = [ 
            ["0050", "元大台灣50", 5000, 100, 0, 0, 0, 0],
            ["0056", "元大高股息", 5000, 100, 0, 0, 0, 0],
            ["00713"   ,"元大台灣高息低波", 5000, 100, 0, 0, 0, 0],
            ["00922"   ,"國泰台灣領袖50", 5000, 100, 0, 0, 0, 0],
            ["00933B"  ,"國泰10Y+金融債", 5000, 100, 0, 0, 0, 0],
            ["00725B"  ,"國泰投資級公司債", 5000, 100, 0, 0, 0, 0],
            ["5515"	    ,"建國", 5000, 100, 0, 0, 0, 0],
            ["009814"	,"富邦標普500", 5000, 100, 0, 0, 0, 0],
            ["2801"	    ,"彰銀", 5000, 100, 0, 0, 0, 0],
            ["2851"     ,"中再保", 5000, 100, 0, 0, 0, 0],
            ["00878"    ,"國泰永續高股息", 5000, 100, 0, 0, 0, 0],
            ["009820"   ,"元大納斯達克精選", 5000, 100, 0, 0, 0, 0],
            ["00911"    ,"兆豐洲際半導體", 5000, 100, 0, 0, 0, 0],
    ]       

    data_small = [ 
            ["0050", "元大台灣50", 5000, 100, 0, 0, 0, 0]         
    ]       
    df = pd.DataFrame(data, columns=column)
    return df

def to_holdings_list(my_dump: pd.DataFrame) -> list[dict]:
    """轉成給 AI 決策流程用的格式"""
    holdings = []
    # 只計算實際持有（NETQTY0 > 0）的股票總市值作為分母
    total_asset = my_dump.loc[my_dump["NETQTY0"] > 0, "ASSET"].sum()

    for _, row in my_dump.iterrows():
        if row["NETQTY0"] > 0:
            weight_pct = ( round(row["ASSET"] / total_asset * 100, 2) if total_asset > 0 else 0.0 )
            holdings.append(
                {
                    "stock_no": row["Symbol"],
                    "stock_name": row["SymbolName"],
                    "shares": row["NETQTY0"],
                    "avg_cost": row["AVG_PRICE0"],
                    "weight_pct": weight_pct,
                }
            )        
    return holdings

def get_stock_list() -> list[dict]:
    """給自定義持股資料使用的入口"""
    my_dump = get_stock_summary()
    return to_holdings_list(my_dump)