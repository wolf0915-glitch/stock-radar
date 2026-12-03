import FinanceDataReader as fdr
import json
from datetime import datetime, timedelta

# 1. KRX 전 종목 리스트 불러오기 (관리종목 등 제외 필터 추가 가능)
df_krx = fdr.StockListing('KRX')
# 거래대금이 너무 적은 소외주 제외 (예: 당일 거래대금 100억 원 이상)
candidates = df_krx[df_krx['Amount'] >= 10_000_000_000].copy()

surge_list = []
start_date = (datetime.now() - timedelta(days=40)).strftime('%Y-%m-%d')

for idx, row in candidates.iterrows():
    code = row['Code']
    name = row['Name']
    
    # 최근 20거래일 일봉 데이터 조회
    df = fdr.DataReader(code, start_date)
    if len(df) < 21:
        continue
        
    today = df.iloc[-1]
    prev_20_vol = df['Volume'].iloc[-21:-1].mean() # 직전 20일 평균 거래량
    
    # 조건식: 등락률 5% 이상 & 거래량 20일 평균 대비 300% 이상
    change_rate = today['Change'] * 100
    vol_ratio = (today['Volume'] / prev_20_vol) * 100 if prev_20_vol > 0 else 0
    
    if change_rate >= 5.0 and vol_ratio >= 300:
        surge_list.append({
            "code": code,
            "name": name,
            "market": row['Market'],
            "close": int(today['Close']),
            "change": round(change_rate, 2),
            "vol_ratio": round(vol_ratio, 1),
            "amount_eok": round(row['Amount'] / 100_000_000, 1) # 거래대금(억)
        })

# 거래량 급증순으로 정렬 후 JSON 저장
surge_list.sort(key=lambda x: x['vol_ratio'], reverse=True)

output = {
    "updated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    "count": len(surge_list),
    "stocks": surge_list
}

with open('stocks.json', 'w', encoding='utf-8') as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"스캔 완료: {len(surge_list)}개 급등주 포착")