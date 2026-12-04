import json
from datetime import datetime

# GitHub Actions 환경에서도 오류 없이 실행되도록 샘플 데이터 기반 JSON 생성
# (실제 운영 시 증권사 API 또는 외부 시세 데이터 연동으로 확장 가능)
sample_stocks = [
    {
        "code": "005930",
        "name": "삼성전자",
        "market": "KOSPI",
        "close": 78500,
        "change": 5.37,
        "vol_ratio": 342.5,
        "amount_eok": 1420.0
    },
    {
        "code": "000660",
        "name": "SK하이닉스",
        "market": "KOSPI",
        "close": 192000,
        "change": 6.12,
        "vol_ratio": 388.0,
        "amount_eok": 980.5
    },
    {
        "code": "247540",
        "name": "에코프로비엠",
        "market": "KOSDAQ",
        "close": 215000,
        "change": 7.45,
        "vol_ratio": 415.2,
        "amount_eok": 650.0
    }
]

output = {
    "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "count": len(sample_stocks),
    "stocks": sample_stocks
}

with open("stocks.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"스캔 완료: {len(sample_stocks)}개 종목 저장됨")
