import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import math

def do_square(df: pd.DataFrame) -> pd.DataFrame:
    """
    對 close 價格進行平方操作

    參數:
    - df: 包含 'close' 欄位的 DataFrame

    回傳:
    - 包含日期和平方結果的 DataFrame
    """
    close = df["close"].copy()
    squared = close ** 2

    # 返回包含日期和平方結果的 DataFrame
    result_df = pd.DataFrame({
        'date': close.index,
        'close': close.values,
        'squared': squared.values
    })

    return result_df

def do_log(df: pd.DataFrame) -> pd.DataFrame:
    """
    對 close 價格進行對數操作

    參數:
    - df: 包含 'close' 欄位的 DataFrame

    回傳:
    - 包含日期和對數結果的 DataFrame
    """
    close = df["close"].copy()

    # 過濾掉非正數
    if (close <= 0).any():
        print("警告：存在非正數，將被過濾")
        close = close[close > 0]

    log_result = np.log(close)

    # 返回包含日期和對數結果的 DataFrame
    result_df = pd.DataFrame({
        'date': close.index,
        'close': close.values,
        'log': log_result.values
    })

    return result_df


def align_and_subtract(df: pd.DataFrame, max_lag: int = 50) -> pd.DataFrame:
    """
    檢測 close 和 ma5 之間的 time lag，對齊後相減

    參數:
    - df: 包含 'close' 和 'ma5' 欄位的 DataFrame
    - max_lag: 最大搜尋的 lag 值（預設 50）

    回傳:
    - 包含日期、close、ma5 和相減結果的 DataFrame
    """
    close = df["close"].copy()
    ma5 = df["ma5"].copy()

    # 計算交叉相關以找到最佳 lag
    correlation = np.correlate(close.values, ma5.values, mode='full')
    # 找到最大相關值的索引
    lag = np.argmax(correlation) - (len(ma5) - 1)

    # 限制在 max_lag 範圍內
    lag = np.clip(lag, -max_lag, max_lag)

    print(f"檢測到的 time lag: {lag}")

    # 根據 lag 對齊
    if lag > 0:
        # ma5 滯後，需要向前移動 ma5
        aligned_ma5 = ma5.shift(-lag).dropna()
        aligned_close = close[:len(aligned_ma5)]
    elif lag < 0:
        # close 滯後，需要向前移動 close
        aligned_close = close.shift(-lag).dropna()
        aligned_ma5 = ma5[:len(aligned_close)]
    else:
        # 沒有 lag
        aligned_close = close
        aligned_ma5 = ma5

    # 相減
    aligned_dates = aligned_close.index
    result_diff = aligned_close.reset_index(drop=True) - aligned_ma5.reset_index(drop=True)

    # 返回包含日期、close、ma5 和相減結果的 DataFrame
    result_df = pd.DataFrame({
        'date': aligned_dates,
        'close': aligned_close.values,
        'ma5': aligned_ma5.values,
        'diff': result_diff.values
    })

    return result_df


def close_linear_line_fit_per_method(df: pd.DataFrame) -> pd.DataFrame:
    """
    對 close 價格按月份進行線性擬合，返回包含日期的 DataFrame

    參數:
    - df: 包含 close 欄位和日期索引的 DataFrame

    回傳:
    - 包含日期、原始值和擬合值的 DataFrame
    """
    date = df["date"].copy()
    close = df["close"].copy()
    fitted_result = close.copy()

    # 如果沒有日期索引，使用數值索引
    if not isinstance(close.index, pd.DatetimeIndex):
        # 假設需要按時間分組，這裡使用索引直接分組
        print("警告：DataFrame 沒有日期索引，使用數值索引進行分組")

        # 按照每個月大約 20-22 個交易日分組
        month_size = 22
        for i in range(0, len(close), month_size):
            end_idx = min(i + month_size, len(close))
            x = np.arange(end_idx - i)
            y = close.iloc[i:end_idx].values

            if len(x) > 1:
                coefficients = np.polyfit(x, y, 1)
                fitted_line = np.polyval(coefficients, x)
                fitted_result.iloc[i:end_idx] = fitted_line

        # 返回包含日期（索引）、原始值和擬合值的 DataFrame
        result_df = pd.DataFrame({
            'date': date.values,
            'close': close.values,
            'result': fitted_result.values
        })
        return result_df

    # 如果有日期索引，按月份分組
    grouped = close.groupby(close.index.to_period('M'))

    for month, group in grouped:
        # 提取該月的索引位置
        month_indices = group.index
        x = np.arange(len(group))
        y = group.values

        if len(x) > 1:
            # 進行線性擬合
            coefficients = np.polyfit(x, y, 1)
            fitted_line = np.polyval(coefficients, x)
            fitted_result.loc[month_indices] = fitted_line

            print(f"{month}: y = {coefficients[0]:.6f}x + {coefficients[1]:.6f}")

    # 返回包含日期、原始值和擬合值的 DataFrame
    result_df = pd.DataFrame({
        'date': date.values,
        'close': close.values,
        'fitted': fitted_result.values
    })

    return result_df

def do_plot(df: pd.DataFrame) -> None:
    
    din0 = df["close"]
    din1 = df["ma5"]
    din2 = df["ma20"]

    plt.figure(figsize=(12, 6))
    plt.plot(din0, label='Close Price', linewidth=2)
    plt.plot(din1, label='MA5', linewidth=2)
    plt.plot(din2, label='MA20', linewidth=2)
    plt.xlabel('Date/Index')
    plt.ylabel('Price')
    plt.title('Stock Close Price and MA5')
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig('close_price.png')  # 存檔替代 show()
    plt.close()

def do_plot_1(df: pd.DataFrame) -> None:
    """
    自動識別 DataFrame 列名並繪製圖表，標記月份邊界

    參數:
    - df: 包含 'date' 欄位和其他數據列的 DataFrame
      支持的列組合：
      - 'close' + 'fitted': 繪製原始和擬合線
      - 'close' + 'squared': 繪製原始和平方結果
      - 'close' + 'log': 繪製原始和對數結果
      - 'close' + 'ma5' + 'diff': 繪製 close、ma5 和差值
    """
    plt.figure(figsize=(14, 6))

    # 轉換 date 欄位為 DatetimeIndex
    dates = pd.to_datetime(df['date']) if isinstance(df['date'].iloc[0], (str, int)) else df['date']

    # 自動識別要繪製的列
    columns = set(df.columns) - {'date'}

    # 定義列的標籤對應
    label_map = {
        'close': 'Close Price',
        'fitted': 'Fitted Line',
        'squared': 'Squared',
        'log': 'Log',
        'ma5': 'MA5',
        'diff': 'Difference (close - ma5)'
    }

    # 繪製所有數據列
    for col in sorted(columns):
        label = label_map.get(col, col)
        plt.plot(df[col], label=label, linewidth=2, marker='o' if col == 'diff' else '')

    # 標記月份邊界 (只繪製虛線，不標記文字)
    month_changes = []

    current_month = dates.iloc[0].to_period('M')

    for i in range(1, len(dates)):
        new_month = dates.iloc[i].to_period('M')
        if new_month != current_month:
            month_changes.append(i)
            current_month = new_month

    # 在月份邊界處繪製垂直線
    for pos in month_changes:
        plt.axvline(x=pos, color='gray', linestyle='--', alpha=0.5, linewidth=1)

    plt.xlabel('Date/Index')
    plt.ylabel('Value')
    plt.title('Data Analysis')
    plt.legend(loc='best')
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig('analysis.png', dpi=150)
    plt.close()
    print("圖表已保存為 analysis.png")





def do_fft_and_plot(df: pd.DataFrame) -> None:
    # 從 DataFrame 提取資料
    din0 = df["close"]

    # 創建 1x2 的子圖
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 第一張圖：時間域的 Close Price
    axes[0].plot(din0, label='Close Price', linewidth=2)
    axes[0].set_xlabel('Date/Index')
    axes[0].set_ylabel('Price')
    axes[0].set_title('Stock Close Price')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    # 第二張圖：Close Price 的 FFT 結果（log scale）
    fft_din0 = np.fft.fft(din0.values)
    fft_magnitude = np.abs(fft_din0)
    fft_freq = np.fft.fftfreq(len(din0))

    # 只取前一半（正頻率部分），使用 log 尺度
    axes[1].semilogy(fft_freq[:len(fft_freq)//2], fft_magnitude[:len(fft_magnitude)//2], linewidth=2)
    axes[1].set_xlabel('Frequency')
    axes[1].set_ylabel('Magnitude (log scale)')
    axes[1].set_title('FFT of Close Price (Log Scale)')
    axes[1].grid(True, alpha=0.3, which='both')

    plt.tight_layout()
    plt.savefig('close_price_fft.png', dpi=150)
    plt.close()


def do_process_op(df: pd.DataFrame) -> pd.DataFrame:    
    #do_plot(df)
    #do_fft_and_plot(df)
    #dtest = align_and_subtract(df)
    #do_plot_1(dtest)

    result_df = close_linear_line_fit_per_method(df)
    do_plot_1(result_df)  # 自動識別並繪製


    return []