import os
import pandas as pd
import numpy as np
import getpass
from datetime import datetime



def get_stock_summary() -> pd.DataFrame:
    column = ["Symbol", "SymbolName", "NETQTY0", "AVG_PRICE0", "ASSET", "NETPL_TWD", "NETPL", "O_RQTY"  ]
    data = [ 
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
                    "shares": row["NETQTY0"],
                    "avg_cost": row["AVG_PRICE0"],
                    "weight_pct": weight_pct,
                }
            )
        return holdings     
    return holdings

def get_stock_list() -> list[dict]:
    """給自定義持股資料使用的入口"""
    my_dump = get_stock_summary()
    return to_holdings_list(my_dump)