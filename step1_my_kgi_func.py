import os
import pandas as pd
import numpy as np
import getpass
from datetime import datetime
import kgisuperpy as kgi


class mykgi:
    def __init__(self):
        self.api = None

    def login(self) -> bool:
        # 優先用環境變數，方便排程自動化；找不到才互動輸入
        person_id = os.environ.get("KGI_ID") or input("請輸入 person_id: ")
        person_pwd = os.environ.get("KGI_PWD") or getpass.getpass("請輸入 person_pwd: ")
        simulation = False
        try:
            self.api = kgi.login(person_id, person_pwd, simulation)
            account_list = self.api.show_account()
            self.api.set_Account(account_list[0]['account'])
            print(self.api.login_info())
            return True
        except Exception as e:
            print(f"登入失敗: {e}")
            self.api = None
            return False

    def logout(self) -> None:
        if self.api is not None:
            try:
                self.api.logout()
            finally:
                self.api = None

    def get_stock_summary(self, FType: str = 'B') -> pd.DataFrame:
        if self.api is None:
            raise ValueError("API not initialized. Please login first.")
        return self.api.Account.InventorySum(FType)

    def get_exec_report(self) -> pd.DataFrame:
        if self.api is None:
            raise ValueError("API not initialized. Please login first.")
        return self.api.Account.ExecReport()

    def export_and_logout(self, my_dump: pd.DataFrame, out_dirname: str, out_filename: str) -> dict:
        os.makedirs(out_dirname, exist_ok=True)
        errors = []
        try:
            for ext, func in [
                ("html", lambda: my_dump.to_html(f"{out_dirname}/{out_filename}.html", index=False)),
                ("csv", lambda: my_dump.to_csv(f"{out_dirname}/{out_filename}.csv", index=False)),
            ]:
                try:
                    func()
                except Exception as e:
                    errors.append((ext, str(e)))
            try:
                with pd.ExcelWriter(f"{out_dirname}/{out_filename}.xlsx") as writer:
                    my_dump.to_excel(writer, index=False)
            except Exception as e:
                errors.append(("excel", str(e)))
            return {"success": len(errors) == 0, "errors": errors}
        finally:
            try:
                self.logout()
            except Exception:
                pass

    @staticmethod
    def _clean_numeric(series: pd.Series) -> pd.Series:
        return pd.to_numeric(
            series.astype(str).str.replace(",", "").str.strip(),
            errors="coerce"
        )

    def extract_inv_summy(self) -> pd.DataFrame:
        my_summary = self.get_stock_summary()
        my_dump = my_summary[
            ["Symbol", "SymbolName", "NETQTY0", "AVG_PRICE0", "ASSET", "NETPL_TWD", "NETPL", "O_RQTY0"]
        ].copy()

        my_dump['Symbol'] = my_dump['Symbol'].astype(str)
        my_dump['SymbolName'] = my_dump['SymbolName'].astype(str)
        for col in ["NETQTY0", "AVG_PRICE0", "ASSET", "NETPL_TWD", "O_RQTY0"]:
            my_dump[col] = self._clean_numeric(my_dump[col])

        date_str = datetime.now().strftime("%Y%m%d")
        out_filename = f"{date_str}_my_summary"

        result = self.export_and_logout(my_dump, "./output_dir", out_filename)
        if not result["success"]:
            print("Export errors:", result["errors"])

        return my_dump

    def to_holdings_list(self, my_dump: pd.DataFrame) -> list[dict]:
        """轉成給 AI 決策流程用的格式"""
        holdings = []
        # 只計算實際持有（NETQTY0 > 0）的股票總市值作為分母
        total_asset = my_dump.loc[my_dump["NETQTY0"] > 0, "ASSET"].sum()

        for _, row in my_dump.iterrows():
            if row["NETQTY0"] > 0:
                weight_pct = (
                    round(row["ASSET"] / total_asset * 100, 2)
                    if total_asset > 0 else 0.0
                )
                holdings.append({
                    "stock_no": row["Symbol"],
                    "shares": row["NETQTY0"],
                    "avg_cost": row["AVG_PRICE0"],
                    "weight_pct": weight_pct,
                })
        return holdings
   
    def get_kgi_summary(self) -> pd.DataFrame:
        if not self.login():
            raise RuntimeError("登入失敗，無法取得持股資料")
        return self.extract_inv_summy()
       
    def get_kgi_holdings(self) -> list[dict]:
        """給前一版 run_daily_check() 直接使用的入口"""
        my_dump = self.get_kgi_summary()
        return self.to_holdings_list(my_dump)

    def get_kgi_holdings_custom(self) -> list[dict]:
        my_dump = self.get_kgi_summary_custom()
        return self.to_holdings_list(my_dump)

    def get_kgi_summary_custom(self) -> pd.DataFrame:
        column = ["Symbol", "SymbolName", "NETQTY0", "AVG_PRICE0", "ASSET", "NETPL_TWD", "NETPL", "O_RQTY"  ]
        data = [ 
                 ["0050", "元大台灣50", 5000, 100, 0, 0, 0, 0],
                 ["0056", "元大高股息", 12000, 50, 0, 0, 0, 0],
                 ["009814", "富邦SP500",  10000, 50, 0, 0, 0, 0]
         ]       
        df = pd.DataFrame(data, columns=column)
        return df

    def get_kgi_holdings_custom(self) -> list[dict]:
        """給自定義持股資料使用的入口"""
        my_dump = self.get_kgi_summary_custom()
        return self.to_holdings_list(my_dump)

def get_kgi_holdings(holding_custom_sel:int = 0) -> list[dict]:
    client = mykgi()
    if holding_custom_sel == 0:        
        return client.get_kgi_holdings()  # 已包含 login -> 取得庫存 -> 轉格式 -> logout
    else:                
        return client.get_kgi_holdings_custom()  # 已包含 login -> 取得庫存 -> 轉格式 -> logout