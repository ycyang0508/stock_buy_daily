
from turtle import st
import pandas as pd
import numpy as np
import getpass
import requests
from datetime import datetime, date, timedelta


def _build_filename(holding_custom_sel: int, output_dir: str) -> str:
    today_str = date.today().strftime("%Y%m%d")
    today_str = datetime.now().strftime("%Y%m%d")
    filename = f"{today_str}_daily_check_sel{holding_custom_sel}.xlsx"
    return f"{output_dir.rstrip('/')}/{filename}"


def _force_text_column(worksheet, df: pd.DataFrame, col_name: str):
    if col_name not in df.columns:
        return
    col_idx = df.columns.get_loc(col_name) + 1
    for row_idx in range(2, len(df) + 2):
        cell = worksheet.cell(row=row_idx, column=col_idx)
        if cell.value is not None:
            cell.value = str(cell.value)
        cell.data_type = "s"
        cell.number_format = "@"

def _autofit_columns(worksheet, df: pd.DataFrame, min_width: int = 6, max_width: int = 40):
    """
    依欄位內容自動調整寬度，中文字元視為佔2個字元寬(考慮stock_name等中文欄位)。
    """
    def _display_len(value) -> int:
        if value is None:
            return 0
        text = str(value)
        length = 0
        for ch in text:
            length += 3 if ord(ch) > 127 else 1
        return length

    for col_idx, col_name in enumerate(df.columns, start=1):
        header_len = _display_len(col_name)
        max_content_len = df[col_name].map(_display_len).max() if len(df) else 0
        width = max(header_len, max_content_len, min_width) + 2
        width = min(width, max_width)
        col_letter = worksheet.cell(row=1, column=col_idx).column_letter
        worksheet.column_dimensions[col_letter].width = width

def _export_to_excel(all_results: list, indicator_records: list, holding_custom_sel: int, output_dir: str):
    filepath = _build_filename(holding_custom_sel, output_dir)

    summary_cols = ["stock_no", "stock_name", "close", "ma5", "ma20", "ma60", "rsi14", "weight_pct", "reasons","scope","buy"]
    results_df = pd.DataFrame(all_results) if all_results else pd.DataFrame(columns=summary_cols)
    if not results_df.empty:
        results_df = results_df[summary_cols].sort_values(
            by=["buy", "scope"], ascending=[False, False]
        ).reset_index(drop=True)
        results_df["stock_no"] = "_" + results_df["stock_no"].astype(str)

    with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
        results_df.to_excel(writer, sheet_name="all_results", index=False)
        _force_text_column(writer.sheets["all_results"], results_df, "stock_no")
        _autofit_columns(writer.sheets["all_results"], results_df)

    print(f"已輸出結果至 {filepath}")