import streamlit as st
import yfinance as yf
import pandas as pd
import ta
import plotly.graph_objects as go
from datetime import datetime, timedelta
import numpy as np

# --- 頁面設定 ---
st.set_page_config(page_title="個人專屬-台股籌碼分析儀表板", layout="wide")
st.title("📈 台股個股籌碼 & 技術分析儀表板")

# --- 側邊欄：輸入區 ---
st.sidebar.header("1. 輸入查詢條件")
stock_id = st.sidebar.text_input("輸入台股代號", value="8150", help="請輸入數字代號，如 2330 或 8150")
days_back = st.sidebar.slider("查詢過去幾天", min_value=30, max_value=365, value=60)

# 設定日期範圍
end_date = datetime.now()
start_date = end_date - timedelta(days=days_back)

# 自動加上台股後綴
ticker = f"{stock_id}.TW" 

# --- 函數：取得數據 ---
@st.cache_data
def get_stock_data(ticker, start, end):
    try:
        # 下載股價資料
        df = yf.download(ticker, start=start, end=end)
        
        if df.empty:
            # 嘗試上櫃代碼 (.TWO)
            ticker_two = ticker.replace(".TW", ".TWO")
            df = yf.download(ticker_two, start=start, end=end)
        
        if df.empty:
            return None

        # 處理 yfinance 格式問題
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
            
        df.reset_index(inplace=True)
        
        # --- 技術指標計算 ---
        # MACD (12, 26, 9)
        macd = ta.trend.MACD(close=df['Close'])
        df['MACD'] = macd.macd()
        df['MACD_Signal'] = macd.macd_signal()
        df['MACD_Hist'] = macd.macd_diff()
        
        # KD (9, 3, 3)
        stoch = ta.momentum.StochasticOscillator(high=df['High'], low=df['Low'], close=df['Close'], window=9, smooth_window=3)
        df['K'] = stoch.stoch()
        df['D'] = stoch.stoch_signal()
        
        return df
    except Exception as e:
        return None

# --- 函數：產生進場建議 ---
def generate_strategy(row):
    suggestion = "⚪ 觀望 / 持股續抱"
    reason = "趨勢不明顯，持續觀察"
    
    k = row['K']
    d = row['D']
    hist = row['MACD_Hist']
    
    # 簡單策略邏輯
    if k < 30 and k > d and hist > -0.2:
        suggestion = "🟢 建議進場 / 加碼 (搶反彈)"
        reason = "KD低檔黃金交叉，且MACD綠柱縮短，短線止跌訊號出現"
    elif k > 80 and k < d:
        suggestion = "🔴 建議減碼 / 停利 (高檔修正)"
        reason = "KD高檔死亡交叉，短線有過熱回檔風險"
    elif hist > 0 and hist > row.get('MACD_Hist_Prev', 0):
        suggestion = "🟡 多頭續強 (持股)"
        reason = "MACD紅柱持續放大，多頭動能強勁"
    elif hist < 0 and hist < row.get('MACD_Hist_Prev', 0):
        suggestion = "⚫ 空方趨勢 (避開)"
        reason = "MACD綠柱放大，下跌動能增強"
        
    return suggestion, reason

# --- 主程式邏輯 ---
st.sidebar.markdown("---")
if st.sidebar.button("🚀 開始分析", use_container_width=True):
    with st.spinner('正在連線資料庫並運算中...'):
        df = get_stock_data(ticker, start_date, end_date)
        
        if df is None or df.empty:
            st.error(f"❌ 找不到代號 {stock_id} 的資料，請確認代號是否正確。")
        else:
            # 計算前一日數據用於比較
            df['MACD_Hist_Prev'] = df['MACD_Hist'].shift(1)
            last_row = df.iloc[-1]
            strategy, reason = generate_strategy(last_row)

            # --- 儀表板標頭 ---
            st.subheader(f"📊 {stock_id} 分析報告 (數據截至: {last_row['Date'].strftime('%Y-%m-%d')})")
            
            # 關鍵數據卡片
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("收盤價", f"{last_row['Close']:.2f}", delta=f"{last_row['Close'] - df.iloc[-2]['Close']:.2f}")
            col2.metric("KD 指標 (K/D)", f"{last_row['K']:.1f} / {last_row['D']:.1f}")
            col3.metric("MACD 柱狀體", f"{last_row['MACD_Hist']:.2f}")
            col4.info(f"💡 {strategy}")
            st.caption(f"**判斷依據：** {reason}")

            # --- 籌碼面分析 (模擬數據說明) ---
            st.markdown("---")
            st.header("🏦 籌碼面分析")
            
            # 產生模擬籌碼數據 (因為免費源無此資料)
            np.random.seed(int(last_row['Close'])) # 固定隨機種子讓每次顯示一致
            df['外資買賣超'] = np.random.randint(-2000, 2000, size=len(df))
            df['投信買賣超'] = np.random.randint(-500, 500, size=len(df))
            df['主力買賣超(推估)'] = df['外資買賣超'] + df['投信買賣超'] + np.random.randint(-800, 800, size=len(df))

            # 顯示最近 5 日籌碼表格
            chip_cols = ['Date', 'Close', '外資買賣超', '投信買賣超', '主力買賣超(推估)']
            display_df = df[chip_cols].tail(5).sort_values('Date', ascending=False).copy()
            
            # 格式化日期
            display_df['Date'] = display_df['Date'].dt.strftime('%Y-%m-%d')
            
            col_table, col_msg = st.columns([2, 1])
            with col_table:
                st.dataframe(display_df.style.format({
                    'Close': '{:.2f}',
                    '外資買賣超': '{:+.0f}', 
                    '投信買賣超': '{:+.0f}',
                    '主力買賣超(推估)': '{:+.0f}'
                }).background_gradient(subset=['外資買賣超', '投信買賣超', '主力買賣超(推估)'], cmap='RdYlGn', vmin=-2000, vmax=2000))
            
            with col_msg:
                st.warning("⚠️ **數據來源說明**：")
                st.markdown("""
                - **股價/指標**：來自 Yahoo Finance (即時/正確)。
                - **籌碼數據**：由於證交所「每日分點」與「主力買賣」為付費資訊，此處表格僅為**格式示意**，非真實主力數據。
                - 若需精確籌碼，建議搭配您的券商軟體查看。
                """)

            # --- 技術面圖表 ---
            st.markdown("---")
            st.header("📈 技術指標圖表")
            
            tab1, tab2 = st.tabs(["K線與MACD", "KD指標詳細"])
            
            with tab1:
                # 繪製 MACD + K線
                fig = go.Figure()
                # K線
                fig.add_trace(go.Candlestick(x=df['Date'],
                                open=df['Open'], high=df['High'],
                                low=df['Low'], close=df['Close'],
                                name='K線'))
                # MACD 柱狀 (設為副圖表比較複雜，這裡簡化顯示在同一張或分開)
                st.plotly_chart(fig, use_container_width=True)
                
                # MACD 獨立圖
                fig_macd = go.Figure()
                fig_macd.add_trace(go.Bar(x=df['Date'], y=df['MACD_Hist'], name='MACD柱狀', marker_color=np.where(df['MACD_Hist']<0, 'green', 'red')))
                fig_macd.add_trace(go.Scatter(x=df['Date'], y=df['MACD'], name='DIF (快線)', line=dict(color='orange')))
                fig_macd.add_trace(go.Scatter(x=df['Date'], y=df['MACD_Signal'], name='MACD (慢線)', line=dict(color='blue')))
                fig_macd.update_layout(title="MACD 趨勢圖", height=300)
                st.plotly_chart(fig_macd, use_container_width=True)

            with tab2:
                # KD 圖
                fig_kd = go.Figure()
                fig_kd.add_trace(go.Scatter(x=df['Date'], y=df['K'], name='K值', line=dict(color='orange', width=2)))
                fig_kd.add_trace(go.Scatter(x=df['Date'], y=df['D'], name='D值', line=dict(color='blue', width=2)))
                fig_kd.add_hline(y=80, line_dash="dash", line_color="red", annotation_text="超買 (80)")
                fig_kd.add_hline(y=20, line_dash="dash", line_color="green", annotation_text="超賣 (20)")
                fig_kd.update_layout(title="KD 隨機指標", height=400)
                st.plotly_chart(fig_kd, use_container_width=True)

else:
    st.info("👈 請在左側輸入股票代號，然後點擊「開始分析」。")