import json
import re
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup

KST = timezone(timedelta(hours=9))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Referer": "https://finance.naver.com/"
}

def parse_number(text):
    cleaned = re.sub(r"[^0-9.-]", "", text)
    return float(cleaned) if cleaned else 0.0

def fetch_naver_rise(sosok, market_name):
    url = f"https://finance.naver.com/sise/sise_rise.naver?sosok={sosok}"
    res = requests.get(url, headers=HEADERS, timeout=15)
    res.encoding = "euc-kr"
    soup = BeautifulSoup(res.text, "html.parser")

    filtered = []
    fallback = []

    rows = soup.select("table.type_2 tr")
    for row in rows:
        cols = row.select("td")
        if len(cols) < 7:
            continue

        link = cols[1].select_one("a")
        if not link:
            continue

        name = link.get_text(strip=True)
        href = link.get("href", "")
        code_match = re.search(r"code=(\d{6})", href)
        code = code_match.group(1) if code_match else ""

        close_price = int(parse_number(cols[2].get_text(strip=True)))

        # 등락률(%)과 거래량 찾기 (보통 cols[4]가 등락률, cols[5]가 거래량)
        change_rate = parse_number(cols[4].get_text(strip=True))
        volume = parse_number(cols[5].get_text(strip=True))

        # 거래대금(억) 추정
        amount_eok = round((close_price * volume) / 100_000_000, 1)

        item = {
            "code": code,
            "name": name,
            "market": market_name,
            "close": close_price,
            "change": round(change_rate, 2),
            "vol_ratio": int(volume),
            "amount_eok": amount_eok
        }
        fallback.append(item)

        if change_rate >= 1.0 and amount_eok >= 10.0:
            filtered.append(item)

    return filtered if filtered else fallback[:10]

def main():
    all_stocks = []
    for sosok, market in [(0, "KOSPI"), (1, "KOSDAQ")]:
        try:
            all_stocks.extend(fetch_naver_rise(sosok, market))
        except Exception as e:
            print(f"{market} 조회 오류: {e}")

    all_stocks.sort(key=lambda x: x["amount_eok"], reverse=True)
    top_stocks = all_stocks[:20]

    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    output = {
        "updated_at": now_kst,
        "count": len(top_stocks),
        "stocks": top_stocks
    }

    with open("stocks.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"[{now_kst}] 저장 완료: {len(top_stocks)}개 종목")

if __name__ == "__main__":
    main()
