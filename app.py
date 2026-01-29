from flask import Flask, request, jsonify
import yfinance as yf
import pandas as pd
from datetime import datetime

app = Flask(__name__)

# --- 核心分析邏輯 ---
class WheelStrategyAnalyzer:
    def __init__(self, ticker_symbol):
        self.ticker_symbol = ticker_symbol.upper()
        self.ticker = yf.Ticker(self.ticker_symbol)
        
    def run_analysis(self):
        try:
            # 獲取數據
            self.history = self.ticker.history(period="2y")
            self.info = self.ticker.info
            
            if self.history.empty:
                return {"error": "找不到數據 (Ticker Invalid)"}
                
            current_price = self.history['Close'].iloc[-1]
            market_cap = self.info.get('marketCap', 0)
            eps = self.info.get('trailingEps', None)
            fcf = self.info.get('freeCashflow', None)
            inst_ownership = self.info.get('heldPercentInstitutions', 0)
            sector = self.info.get('sector', 'Unknown')
            industry = self.info.get('industry', 'Unknown')
            
            # 計算 MA200
            ma200 = self.history['Close'].rolling(window=200).mean().iloc[-1]
            price_vs_ma200_pct = ((current_price - ma200) / ma200) * 100
            
            # 獲取財報日
            try:
                calendar = self.ticker.calendar
                if isinstance(calendar, dict) and 'Earnings Date' in calendar:
                    earnings_date = calendar['Earnings Date'][0]
                else:
                    earnings_date = "Check Manually"
            except:
                earnings_date = "Check Manually"

        except Exception as e:
            return {"error": str(e)}

        result = {
            "symbol": self.ticker_symbol,
            "current_price": current_price,
            "market_cap": market_cap,
            "profitability": {"eps": eps, "fcf": fcf},
            "institutional": inst_ownership,
            "trend": {"ma200": ma200, "diff_pct": price_vs_ma200_pct},
            "sector_info": {"sector": sector, "industry": industry},
            "earnings_date": str(earnings_date)
        }
        return result

    def get_formatted_report(self, data):
        """生成符合 Dify Prompt 格式的文字報告"""
        if "error" in data:
            return f"❌ 錯誤: {data['error']}"
            
        res = data
        pass_cap = res['market_cap'] > 10_000_000_000
        has_profit = (res['profitability']['eps'] is not None and res['profitability']['eps'] > 0)
        pass_inst = res['institutional'] is not None and res['institutional'] > 0.40
        is_safe_trend = res['trend']['diff_pct'] > -20
        risky_sectors = ['Healthcare', 'Biotechnology', 'Pharmaceuticals']
        is_risky = any(r in res['sector_info']['sector'] for r in risky_sectors)

        summary = f"""
【{res['symbol']} 輪動策略數據檢測報告】
-----------------------------------------
1. 市值檢測: {'✅ 通過' if pass_cap else '❌ 失敗'} (${res['market_cap']/1_000_000_000:.2f} B)
2. 獲利能力: {'✅ 通過' if has_profit else '❌ 失敗'} (EPS: {res['profitability']['eps']})
3. 機構籌碼: {'✅ 通過' if pass_inst else '⚠️ 偏低'} ({res['institutional']*100:.2f}% if res['institutional'] else 'N/A')
4. 趨勢(MA200): {'✅ 安全' if is_safe_trend else '❌ 危險'} (距年線 {res['trend']['diff_pct']:.2f}%)
5. 產業檢查: {'✅ 穩定' if not is_risky else '⚠️ 需複查'} ({res['sector_info']['sector']})

補充數據:
- 預計財報日: {res['earnings_date']}
- 當前股價: ${res['current_price']:.2f}
-----------------------------------------
"""
        return summary

# --- API 路由 ---
@app.route('/', methods=['GET'])
def home():
    return "Stock Analyzer API is Running!"

@app.route('/analyze', methods=['GET'])
def analyze_stock():
    # 獲取 URL 參數
    ticker = request.args.get('ticker', default='SPY', type=str)
    
    analyzer = WheelStrategyAnalyzer(ticker)
    raw_data = analyzer.run_analysis()
    formatted_text = analyzer.get_formatted_report(raw_data)
    
    return jsonify({
        "ticker": ticker,
        "report": formatted_text,
        "raw_data": raw_data
    })
