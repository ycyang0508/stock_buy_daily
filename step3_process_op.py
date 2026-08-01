import logging
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import math
from typing import List, Tuple, Optional

# 基本 logging 設定
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def _ensure_columns(df: pd.DataFrame, required: List[str]) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"缺少必要欄位: {missing}")


def do_square(df: pd.DataFrame) -> pd.DataFrame:
    """
    對 close 價格進行平方操作

    參數:
    - df: 包含 'close' 欄位的 DataFrame

    回傳:
    - 包含日期和平方結果的 DataFrame
    """
    _ensure_columns(df, ['close'])

    close = df['close'].copy()
    squared = close ** 2

    result_df = pd.DataFrame({
        'date': close.index if not isinstance(close.index, pd.RangeIndex) else pd.to_datetime(close.index),
        'close': close.values,
        'squared': squared.values
    })

    return result_df


def do_log(df: pd.DataFrame) -> pd.DataFrame:
    """
    對 close 價格進行對數操作，會過濾掉非正數
    """
    _ensure_columns(df, ['close'])

    close = df['close'].copy()

    if (close <= 0).any():
        logger.warning('存在非正數，將被過濾')
        close = close[close > 0]

    log_result = np.log(close)

    result_df = pd.DataFrame({
        'date': close.index,
        'close': close.values,
        'log': log_result.values
    })

    return result_df


def align_and_subtract(df: pd.DataFrame, max_lag: int = 50) -> pd.DataFrame:
    """
    檢測 close 和 ma5 之間的 time lag，對齊後相減
    回傳包含日期索引的 DataFrame，欄位為 close, ma5, diff
    """
    _ensure_columns(df, ['close', 'ma5'])

    close = df['close'].astype(float).copy()
    ma5 = df['ma5'].astype(float).copy()

    # 使用數值計算互相關找到最佳 lag
    correlation = np.correlate(close.values - close.values.mean(), ma5.values - ma5.values.mean(), mode='full')
    lag = np.argmax(correlation) - (len(ma5) - 1)
    lag = int(np.clip(lag, -max_lag, max_lag))

    logger.info(f'檢測到的 time lag: {lag}')

    # 用 shift 保留原始索引，然後取交集
    shifted_ma5 = ma5.shift(-lag)
    aligned = pd.DataFrame({'close': close, 'ma5': shifted_ma5}).dropna()
    aligned['diff'] = aligned['close'] - aligned['ma5']

    result_df = aligned.reset_index().rename(columns={'index': 'date'})
    # 保留 date 欄位並把索引設回來
    return result_df


def close_linear_line_fit_per_method(df: pd.DataFrame) -> pd.DataFrame:
    """
    對 close 價格按月份進行線性擬合，回傳 DataFrame 包含 date, close, fitted
    支援傳入有 'date' 欄位或以 DatetimeIndex 的 DataFrame
    """
    # 確認欄位
    if 'close' not in df.columns and 'close' not in df:
        raise ValueError("缺少 'close' 欄位")

    # 若有 date 欄位，嘗試轉為 DatetimeIndex
    working = df.copy()
    if 'date' in working.columns:
        working['date'] = pd.to_datetime(working['date'])
        working = working.set_index('date')
    elif not isinstance(working.index, pd.DatetimeIndex):
        logger.warning('DataFrame 沒有日期索引，將使用數值索引分群')
        working.index = pd.to_datetime(working.index)

    close = working['close'].astype(float)
    fitted = close.copy()

    grouped = close.groupby(close.index.to_period('M'))

    for month, group in grouped:
        idx = group.index
        x = np.arange(len(group))
        y = group.values
        if len(x) > 1:
            coef = np.polyfit(x, y, 1)
            fitted_vals = np.polyval(coef, x)
            fitted.loc[idx] = fitted_vals
            logger.info(f"{month}: y = {coef[0]:.6f}x + {coef[1]:.6f}")

    result_df = pd.DataFrame({
        'date': fitted.index,
        'close': close.values,
        'fitted': fitted.values
    })
    result_df = result_df.reset_index(drop=True)
    return result_df


def do_plot(df: pd.DataFrame, filename: str = 'close_price.png') -> str:
    """繪製 close, ma5, ma20 並存檔，回傳檔案路徑"""
    _ensure_columns(df, ['close'])

    plt.figure(figsize=(12, 6))

    # x 軸使用 date 欄或索引
    if 'date' in df.columns:
        x = pd.to_datetime(df['date'])
    else:
        x = df.index

    plt.plot(x, df['close'], label='Close Price', linewidth=2)
    if 'ma5' in df.columns:
        plt.plot(x, df['ma5'], label='MA5', linewidth=2)
    if 'ma20' in df.columns:
        plt.plot(x, df['ma20'], label='MA20', linewidth=2)

    plt.xlabel('Date')
    plt.ylabel('Price')
    plt.title('Stock Close Price and MAs')
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(filename)
    plt.close()
    logger.info(f'圖表已保存為 {filename}')
    return filename


def do_plot_1(df: pd.DataFrame, filename: str = 'analysis.png') -> str:
    """
    自動識別 DataFrame 列名並繪製圖表，使用日期座標並標記月份邊界
    """
    if 'date' not in df.columns:
        raise ValueError("do_plot_1 需要 'date' 欄位")

    dates = pd.to_datetime(df['date'])
    plt.figure(figsize=(14, 6))

    columns = [c for c in df.columns if c != 'date']
    label_map = {
        'close': 'Close Price',
        'fitted': 'Fitted Line',
        'squared': 'Squared',
        'log': 'Log',
        'ma5': 'MA5',
        'diff': 'Difference (close - ma5)'
    }

    for col in columns:
        label = label_map.get(col, col)
        plt.plot(dates, df[col].values, label=label, linewidth=2, marker='o' if col == 'diff' else '')

    # 標記月份邊界（使用日期座標）
    month_changes = []
    if len(dates) > 0:
        current_month = dates.iloc[0].to_period('M')
        for i in range(1, len(dates)):
            new_month = dates.iloc[i].to_period('M')
            if new_month != current_month:
                month_changes.append(dates.iloc[i])
                current_month = new_month

    for d in month_changes:
        plt.axvline(x=d, color='gray', linestyle='--', alpha=0.5, linewidth=1)

    plt.xlabel('Date')
    plt.ylabel('Value')
    plt.title('Data Analysis')
    plt.legend(loc='best')
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(filename, dpi=150)
    plt.close()
    logger.info(f'圖表已保存為 {filename}')
    return filename


def do_fft_and_plot(df: pd.DataFrame, filename: str = 'close_price_fft.png') -> str:
    _ensure_columns(df, ['close'])
    din0 = df['close']

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    # 時間域
    if 'date' in df.columns:
        x = pd.to_datetime(df['date'])
    else:
        x = df.index
    axes[0].plot(x, din0.values, label='Close Price', linewidth=2)
    axes[0].set_xlabel('Date/Index')
    axes[0].set_ylabel('Price')
    axes[0].set_title('Stock Close Price')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    # 頻域
    fft_din0 = np.fft.fft(din0.values)
    fft_magnitude = np.abs(fft_din0)
    fft_freq = np.fft.fftfreq(len(din0))
    half = len(fft_freq) // 2
    axes[1].semilogy(fft_freq[:half], fft_magnitude[:half], linewidth=2)
    axes[1].set_xlabel('Frequency')
    axes[1].set_ylabel('Magnitude (log scale)')
    axes[1].set_title('FFT of Close Price (Log Scale)')
    axes[1].grid(True, alpha=0.3, which='both')

    plt.tight_layout()
    plt.savefig(filename, dpi=150)
    plt.close()
    logger.info(f'FFT 圖表已保存為 {filename}')
    return filename


def do_process_op(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """主流程：執行擬合、繪圖並回傳處理後 DataFrame 與產生的檔案清單"""
    _ensure_columns(df, ['close'])

    files: List[str] = []

    # 線性擬合
    result_df = close_linear_line_fit_per_method(df)

    # 繪製並取得檔名
    try:
        analysis_file = do_plot_1(result_df, filename='analysis.png')
        files.append(analysis_file)
    except Exception as e:
        logger.exception(f'do_plot_1 失敗: {e}')

    # 另外產生一張 close 圖
    try:
        close_file = do_plot(result_df, filename='close_price.png')
        files.append(close_file)
    except Exception as e:
        logger.exception(f'do_plot 失敗: {e}')

    # 回傳 result_df（DataFrame）與檔案路徑
    return result_df, files



