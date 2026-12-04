import json
import time
from datetime import datetime, timezone, timedelta
import requests

KST = timezone(timedelta(hours=9))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Referer": "https://m.stock.naver.com/"
}

def get_candidate_codes(market, page_size=70):
    url = f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page=1&pageSize={page_size}"
    res = requests.get(url, headers=HEADERS, timeout=15)
    res.raise_for_status()
    stocks = []
    for item in res.json().get("stocks", []):
        code = item.get("itemCode", "")
        name = item.get("stockName", "")
        close_str = str(item.get("closePrice", "0")).replace(",", "")
        ratio_str = str(item.get("fluctuationsRatio", "0")).replace(",", "")
        val_str = str(item.get("accumulatedTradingValue", "0")).replace(",", "")

        close_p = int(float(close_str)) if close_str else 0
        ratio = float(ratio_str) if ratio_str else 0.0
        amount_eok = round(float(val_str) / 100.0, 1) if val_str else 0.0

        # 동전주 제외(3,000원 이상), 최소 거래대금 50억 이상
        if code and close_p >= 3000 and amount_eok >= 50.0:
            stocks.append({
                "code": code,
                "name": name,
                "market": market,
                "close": close_p,
                "change": round(ratio, 2),
                "amount_eok": amount_eok
            })
    return stocks

def analyze_swing_signal(stock):
    url = f"https://api.stock.naver.com/chart/domestic/item/{stock['code']}/day?startDateTime=202610010000&endDateTime=202612312359"
    res = requests.get(url, headers=HEADERS, timeout=10)
    if res.status_code != 200:
        return None
    candles = res.json()
    if not isinstance(candles, list) or len(candles) < 21:
        return None

    recent = candles[-21:]
    closes = [float(c.get("closePrice", 0)) for c in recent]
    vols = [float(c.get("accumulatedTradingVolume", 0)) for c in recent]
    if 0 in closes[-6:] or 0 in vols[-6:]:
        return None

    # 오늘 제외 직전 20일 기준 ma20, 직전 5일 기준 ma5
    ma5_prev = sum(closes[-6:-1]) / 5.0
    ma20_prev = sum(closes[-21:-1]) / 20.0
    ma5_now = sum(closes[-5:]) / 5.0
    ma20_now = sum(closes[-20:]) / 20.0

    today_close = closes[-1]
    prev_close = closes[-2]
    today_vol = vols[-1]
    prev_vol = vols[-2]
    avg_vol5 = sum(vols[-6:-1]) / 5.0
    vol_ratio = round((today_vol / avg_vol5) * 100, 1) if avg_vol5 > 0 else 0.0
    change = stock["change"]

    # 1. [매집초입]: +1% ~ +4% 소폭 상승 + 거래량 평소(5일 평균)의 200% 이상 폭증
    if 1.0 <= change <= 4.0 and vol_ratio >= 200.0:
        return {
            **stock,
            "name": f"[매집초입] {stock['name']}",
            "vol_ratio": vol_ratio
        }

    # 2. [눌림목]: 5일선 > 20일선 정배열 + 최근 5일 내 5% 이상 상승 후 오늘 -3% ~ +1% 숨 고르기 & 거래량 감소
    had_surge = any(
        ((closes[i] - closes[i - 1]) / closes[i - 1]) * 100 >= 5.0
        for i in range(-5, -1)
    )
    if (ma5_now > ma20_now) and had_surge and (-3.0 <= change <= 1.0) and (today_vol < prev_vol):
        return {
            **stock,
            "name": f"[눌림목] {stock['name']}",
            "vol_ratio": vol_ratio
        }

    # 3. [20일선돌파]: 어제는 20일선 아래/근처였다가 오늘 20일선 위로 돌파·안착 + 거래량 증가
    near_or_below_yesterday = prev_close <= ma20_prev * 1.01
    above_today = today_close > ma20_now
    if near_or_below_yesterday and above_today and (today_vol > prev_vol) and (change > 0):
        return {
            **stock,
            "name": f"[20일선돌파] {stock['name']}",
            "vol_ratio": vol_ratio
        }

    return None

def main():
    candidates = []
    for market in ["KOSPI", "KOSDAQ"]:
        try:
            candidates.extend(get_candidate_codes(market, page_size=70))
        except Exception as e:
            print(f"[{market}] 후보 목록 오류: {e}")

    picked = []
    for st in candidates:
        try:
            res = analyze_swing_signal(st)
            if res:
                picked.append(res)
            time.sleep(0.05)
        except Exception:
            continue

    picked.sort(key=lambda x: x["amount_eok"], reverse=True)
    top_stocks = picked[:20]

    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    output = {
        "updated_at": now_kst,
        "count": len(top_stocks),
        "stocks": top_stocks
    }

    with open("stocks.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"[{now_kst}] 스윙 후보 {len(top_stocks)}개 저장 완료")

if __name__ == "__main__":
    main()

            res = analyze_swing_signal(st)
            if res:
                picked.append(res)
            time.sleep(0.05)
        except Exception:
            continue

    picked.sort(key=lambda x: x["amount_eok"], reverse=True)
    top_stocks = picked[:20]

    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    output = {
        "updated_at": now_kst,
        "count": len(top_stocks),
        "stocks": top_stocks
    }

    with open("stocks.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"[{now_kst}] 스윙 후보 {len(top_stocks)}개 저장 완료")

if __name__ == "__main__":
    main()
