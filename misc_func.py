import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei']
plt.rcParams['axes.unicode_minus'] = False

def plot_multi_columns_mpl(df, x_col, y_cols, title=None, use_secondary_y=False):
    plot_df = df[[x_col] + y_cols].dropna().copy()
    if not pd.api.types.is_datetime64_any_dtype(plot_df[x_col]):
        plot_df[x_col] = pd.to_datetime(plot_df[x_col])

    if title is None:
        title = " vs ".join(y_cols)

    fig, ax1 = plt.subplots(figsize=(10, 5))

    if use_secondary_y and len(y_cols) == 2:
        ax2 = ax1.twinx()
        l1, = ax1.plot(plot_df[x_col], plot_df[y_cols[0]], color='tab:blue', label=y_cols[0])
        l2, = ax2.plot(plot_df[x_col], plot_df[y_cols[1]], color='tab:orange', label=y_cols[1])
        ax1.set_ylabel(y_cols[0], color='tab:blue')
        ax2.set_ylabel(y_cols[1], color='tab:orange')
        ax1.legend(handles=[l1, l2], loc='upper left', framealpha=0.9)
    else:
        for i, col in enumerate(y_cols):
            ax1.plot(plot_df[x_col], plot_df[col], linewidth=1.5, label=col)
        ax1.set_ylabel(" / ".join(y_cols))
        ax1.legend(loc='upper left', framealpha=0.9)

    ax1.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=6, maxticks=10))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
    ax1.set_xlabel(x_col)
    ax1.set_title(title)
    ax1.grid(True, alpha=0.3)
    fig.autofmt_xdate(rotation=45)
    plt.tight_layout()
    plt.show()
    return fig

def do_process_op(df: pd.DataFrame) -> None:

    stock_no = df["stock_no"].iloc[-1]
    stock_name = df["stock_name"].iloc[-1]

    fig = plot_multi_columns_mpl(df, "date", ["macd", "macd_ta"], 
                              title=f"{stock_no} {stock_name}", use_secondary_y=True)
