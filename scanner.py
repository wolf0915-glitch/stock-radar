import json
import time
from datetime import datetime, timezone, timedelta
import requests

KST = timezone(timedelta(hours=9))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Referer": "https://m.stock.naver.com/"
}

EXCLUDE_KEYWORDS = (
    "KODEX", "TIGER", "KBSTAR", "ACE", "RISE", "SOL", "HANARO",
    "KOSEF", "ARIRANG", "TIMEFOLIO", "WOORI", "ETF", "ETN", "스팩", "리츠"
)


def is_excluded_name(name):
    upper = name.upper()
    return any(kw.upper() in upper for kw in EXCLUDE_KEYWORDS)


def get_candidate_codes(market, start_rank=1, end_rank=120):
    # 시가총액 순위 페이지를 순회하며 원하는 순위 구간만 수집
    page_size = 50
    start_page = (start_rank - 1) // page_size + 1
    end_page = (end_rank - 1) // page_size + 1

    stocks = []
    rank_counter = 0

    for page in range(start_page, end_page + 1):
        url = f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page={page}&pageSize={page_size}"
        res = requests.get(url, headers=HEADERS, timeout=15)
        res.raise_for_status()
        items = res.json().get("stocks", [])
        if not items:
            break

        for idx, item in enumerate(items):
            current_rank = (page - 1) * page_size + idx + 1
            if current_rank < start_rank or current_rank > end_rank:
                continue

            code = item.get("itemCode", "")
            name = item.get("stockName", "")
            if not code or not name or is_excluded_name(name):
                continue

            close_str = str(item.get("closePrice", "0")).replace(",", "")
            ratio_str = str(item.get("fluctuationsRatio", "0")).replace(",", "")
            val_str = str(item.get("accumulatedTradingValue", "0")).replace(",", "")

            close_p = int(float(close_str)) if close_str else 0
            ratio = float(ratio_str) if ratio_str else 0.0
            amount_eok = round(float(val_str) / 100.0, 1) if val_str else 0.0

            # 동전주 제외(3,000원 이상), 거래대금 50억 이상
            if close_p >= 3000 and amount_eok >= 50.0:
                rank_counter += 1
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

    # 1. [매집초입]: +1% ~ +4.5% 상승 + 거래량 5일 평균 대비 200% 이상
    if 1.0 <= change <= 4.5 and vol_ratio >= 200.0:
        return {
            **stock,
            "tag": "매집초입",
            "name": f"[매집초입] {stock['name']}",
            "vol_ratio": vol_ratio
        }

    # 2. [눌림목]: 5일선 > 20일선 정배열 + 최근 5일 내 5% 이상 상승 후 오늘 -3% ~ +1.5% & 거래량 감소
    had_surge = any(
        ((closes[i] - closes[i - 1]) / closes[i - 1]) * 100 >= 5.0
        for i in range(-5, -1)
    )
    if (ma5_now > ma20_now) and had_surge and (-3.0 <= change <= 1.5) and (today_vol < prev_vol):
        return {
            **stock,
            "tag": "눌림목",
            "name": f"[눌림목] {stock['name']}",
            "vol_ratio": vol_ratio
        }

    # 3. [20일선돌파]: 어제 20일선 이하/근처 -> 오늘 20일선 위 안착 + 거래량 5일 평균 대비 150% 이상
    near_or_below_yesterday = prev_close <= ma20_prev * 1.01
    above_today = today_close > ma20_now
    if near_or_below_yesterday and above_today and (vol_ratio >= 150.0) and (change >= 1.0):
        return {
            **stock,
            "tag": "20일선돌파",
            "name": f"[20일선돌파] {stock['name']}",
            "vol_ratio": vol_ratio
        }

    return None


def main():
    candidates = []
    # 코스피: 초대형주(1~25위) 제외하고 중·소형 위주(26~120위)
    # 코스닥: 탄력주 위주(1~150위)
    scan_plan = [
        ("KOSPI", 26, 120),
        ("KOSDAQ", 1, 150),
    ]
    for market, start_r, end_r in scan_plan:
        try:
            candidates.extend(get_candidate_codes(market, start_r, end_r))
        except Exception as e:
            print(f"[{market}] 후보 목록 오류: {e}")

    picked = []
    for st in candidates:
        try:
            found = analyze_swing_signal(st)
            if found:
                picked.append(found)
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
