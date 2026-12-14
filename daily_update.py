import json
import os
import time
from datetime import datetime, timedelta, timezone
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

KST = timezone(timedelta(hours=9))
DATA_FILE = os.environ.get("PORTFOLIO_DATA_PATH", "portfolio_data.json")


def now_kst() -> datetime:
    return datetime.now(KST)


def parse_month_key(m_str: str):
    s = str(m_str or "").strip()
    if "/" in s:
        parts = s.split("/")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            y = int(parts[0])
            y = 2000 + y if y < 100 else y
            m = int(parts[1])
            if 1 <= m <= 12:
                return y, m
    elif "-" in s:
        parts = s.split("-")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            y = int(parts[0])
            y = 2000 + y if y < 100 else y
            m = int(parts[1])
            if 1 <= m <= 12:
                return y, m
    return None


def compact_monthly_history(history_list: list) -> list:
    if not history_list:
        return []

    parsed_map = {}
    for h in history_list:
        ym_tuple = parse_month_key(h.get("month", ""))
        if ym_tuple:
            parsed_map[ym_tuple] = {
                "month": f"{ym_tuple[0] % 100:02d}/{ym_tuple[1]:02d}",
                "total_krw": h.get("total_krw"),
                "dividend_krw": h.get("dividend_krw"),
            }

    if not parsed_map:
        return history_list

    sorted_keys = sorted(parsed_map.keys())
    cur = now_kst()
    latest_y, latest_m = max(sorted_keys[-1], (cur.year, cur.month))
    cutoff_abs_month = (latest_y * 12 + latest_m) - 11

    recent_items = []
    older_by_year = {}

    for ym in sorted_keys:
        abs_m = ym[0] * 12 + ym[1]
        rec = parsed_map[ym]
        if abs_m >= cutoff_abs_month:
            recent_items.append(rec)
        else:
            older_by_year[ym[0]] = rec

    compacted = [older_by_year[yr] for yr in sorted(older_by_year.keys())]
    compacted.extend(recent_items)
    return compacted


def fetch_latest_fx_usd_krw(fallback_fx: float) -> tuple:
    urls = [
        "https://query1.finance.yahoo.com/v8/finance/chart/KRW=X?range=1d&interval=1m",
        "https://open.er-api.com/v6/latest/USD",
    ]
    headers = {"User-Agent": "Mozilla/5.0 AssetTrackerBot/1.0"}
    for url in urls:
        try:
            req = Request(url, headers=headers)
            with urlopen(req, timeout=8) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                if "chart" in payload:
                    price = payload["chart"]["result"][0]["meta"].get("regularMarketPrice")
                    if price:
                        return float(price), "Yahoo Finance"
                if "rates" in payload and "KRW" in payload["rates"]:
                    return float(payload["rates"]["KRW"]), "ExchangeRate-API"
        except (URLError, TimeoutError, ValueError, KeyError, Exception):
            continue
    return float(fallback_fx), "Fallback"


def fetch_stock_price(ticker: str, fallback_price: float) -> tuple:
    headers = {"User-Agent": "Mozilla/5.0 AssetTrackerBot/1.0"}
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?range=1d&interval=1m"
        req = Request(url, headers=headers)
        with urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            price = payload["chart"]["result"][0]["meta"].get("regularMarketPrice")
            if price:
                return float(price), True
    except Exception:
        pass
    return float(fallback_price), False


def estimate_payment_date_from_ex(ex_date_str: str, is_kr: bool) -> str:
    try:
        dt = datetime.strptime(ex_date_str[:10], "%Y-%m-%d")
        offset_days = 30 if is_kr else 10
        pay_dt = dt + timedelta(days=offset_days)
        if pay_dt.weekday() == 5:
            pay_dt += timedelta(days=2)
        elif pay_dt.weekday() == 6:
            pay_dt += timedelta(days=1)
        return pay_dt.strftime("%Y-%m-%d")
    except Exception:
        return "-"


def fetch_official_dividend_history(ticker: str) -> dict:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }
    is_kr = ticker.upper().endswith(".KS") or ticker.upper().endswith(".KQ")
    events_list = []
    upcoming_ex_date = ""
    official_pay_date = ""

    try:
        chart_url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?range=6y&interval=1mo&events=div"
        req = Request(chart_url, headers=headers)
        with urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            res0 = payload.get("chart", {}).get("result", [{}])[0]
            div_dict = res0.get("events", {}).get("dividends", {})
            for ts_str, info in div_dict.items():
                ts = int(info.get("date", ts_str))
                amt = float(info.get("amount", 0))
                if amt <= 0:
                    continue
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)
                ex_str = dt.strftime("%Y-%m-%d")
                q_num = (dt.month - 1) // 3 + 1
                events_list.append({
                    "ts": ts,
                    "year": dt.year,
                    "month": dt.month,
                    "quarter": f"{dt.year}-Q{q_num}",
                    "ex_div_date": ex_str,
                    "pay_date": estimate_payment_date_from_ex(ex_str, is_kr),
                    "dps": round(amt, 6),
                })
    except Exception:
        pass

    try:
        summary_url = f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{quote(ticker)}?modules=calendarEvents,summaryDetail"
        req2 = Request(summary_url, headers=headers)
        with urlopen(req2, timeout=8) as resp2:
            s_payload = json.loads(resp2.read().decode("utf-8"))
            s_res = s_payload.get("quoteSummary", {}).get("result", [{}])[0]
            cal = s_res.get("calendarEvents", {})
            ex_raw = cal.get("exDividendDate", {}).get("fmt")
            pay_raw = cal.get("dividendDate", {}).get("fmt")
            if ex_raw:
                upcoming_ex_date = str(ex_raw)[:10]
            if pay_raw:
                official_pay_date = str(pay_raw)[:10]
    except Exception:
        pass

    events_list.sort(key=lambda x: x["ts"])

    if events_list and official_pay_date:
        matched = False
        for ev in events_list:
            if upcoming_ex_date and ev["ex_div_date"] == upcoming_ex_date:
                ev["pay_date"] = official_pay_date
                matched = True
        if not matched:
            events_list[-1]["pay_date"] = official_pay_date

    today_str = now_kst().strftime("%Y-%m-%d")
    last_received_pay_date = "-"
    last_received_ex_date = "-"
    last_received_dps = None

    if official_pay_date and official_pay_date <= today_str:
        last_received_pay_date = official_pay_date
    for ev in reversed(events_list):
        p_dt = ev.get("pay_date", "-")
        if p_dt != "-" and p_dt <= today_str:
            if last_received_pay_date == "-" or p_dt >= last_received_pay_date:
                last_received_pay_date = p_dt
            last_received_ex_date = ev["ex_div_date"]
            last_received_dps = ev["dps"]
            break

    if last_received_pay_date == "-" and events_list:
        past_evs = [e for e in events_list if e["ex_div_date"] <= today_str]
        target_ev = past_evs[-1] if past_evs else events_list[-1]
        last_received_ex_date = target_ev["ex_div_date"]
        last_received_pay_date = target_ev["pay_date"]
        last_received_dps = target_ev["dps"]

    return {
        "ticker": ticker,
        "updated_at": now_kst().strftime("%Y-%m-%d %H:%M"),
        "upcoming_ex_date": upcoming_ex_date,
        "upcoming_pay_date": official_pay_date,
        "last_received_ex_date": last_received_ex_date,
        "last_received_pay_date": last_received_pay_date,
        "last_received_dps": last_received_dps,
        "history": events_list,
    }


def calculate_monthly_after_tax_dividend_krw(data: dict, fx_rate: float, target_ym_prefix: str, today_str: str) -> int:
    """
    해당 연월(YYYY-MM)에 실제 배당지급일(pay_date)이 도래한 보유 종목의 세후 배당금(KRW) 자동 합산
    - 일반 계좌: 배당소득세 15.4% 차감 (0.846 적용)
    - ISA / 연금저축 / IRP 계좌: 과세이연·비과세 계좌로 세전 100% 반영
    """
    tracking = data.get("dividend_tracking", {})
    total_div_krw = 0.0

    for stock in data.get("stocks", []):
        ticker = (stock.get("ticker") or "").strip()
        shares = float(stock.get("shares", 0))
        if not ticker or shares <= 0 or ticker not in tracking:
            continue

        currency = (stock.get("currency") or "USD").upper()
        account = str(stock.get("account") or "")
        is_tax_free_acc = any(k in account.upper() for k in ["ISA", "연금", "IRP", "퇴직"])
        tax_multiplier = 1.0 if is_tax_free_acc else 0.846

        for ev in tracking[ticker].get("history", []):
            pay_date = str(ev.get("pay_date") or "")
            if pay_date.startswith(target_ym_prefix) and pay_date <= today_str:
                dps = float(ev.get("dps", 0))
                gross = shares * dps * (fx_rate if currency == "USD" else 1.0)
                total_div_krw += gross * tax_multiplier

    return int(round(total_div_krw))


def calculate_total_asset_krw(data: dict, fx_rate: float) -> int:
    stock_total = 0
    for item in data.get("stocks", []):
        shares = float(item.get("shares", 0))
        price = float(item.get("price", 0))
        if item.get("currency", "USD").upper() == "USD":
            stock_total += round(shares * price * fx_rate)
        else:
            stock_total += round(shares * price)

    re_total = sum(int(x.get("value_krw", 0)) for x in data.get("real_estate", []))
    cash_total = sum(int(x.get("value_krw", 0)) for x in data.get("cash", []))
    return re_total + stock_total + cash_total


def main():
    if not os.path.exists(DATA_FILE):
        raise FileNotFoundError(f"데이터 파일을 찾을 수 없습니다: {DATA_FILE}")

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    meta = data.setdefault("meta", {})
    old_fx = float(meta.get("fx_usd_krw", 1325.955))
    new_fx, fx_src = fetch_latest_fx_usd_krw(old_fx)
    meta["fx_usd_krw"] = new_fx

    updated_stocks = 0
    for s in data.get("stocks", []):
        ticker = (s.get("ticker") or "").strip()
        if ticker:
            p, ok = fetch_stock_price(ticker, float(s.get("price", 0)))
            if ok:
                s["price"] = p
                updated_stocks += 1
            time.sleep(0.2)

    tracking = data.setdefault("dividend_tracking", {})
    updated_divs = 0
    for s in data.get("stocks", []):
        ticker = (s.get("ticker") or "").strip()
        if not ticker:
            continue
        res = fetch_official_dividend_history(ticker)
        if res.get("history") or res.get("upcoming_ex_date"):
            res["name"] = s.get("name", ticker)
            res["currency"] = s.get("currency", "USD")
            tracking[ticker] = res
            updated_divs += 1
        time.sleep(0.2)

    kst_now = now_kst()
    today_str = kst_now.strftime("%Y-%m-%d")
    cur_ym = f"{kst_now.year % 100:02d}/{kst_now.month:02d}"
    target_ym_prefix = kst_now.strftime("%Y-%m")

    meta["baseline_date"] = today_str
    meta["baseline_month"] = cur_ym
    meta["auto_updated_at"] = kst_now.strftime("%Y-%m-%d %H:%M:%S KST")

    total_krw = calculate_total_asset_krw(data, new_fx)
    auto_div_krw = calculate_monthly_after_tax_dividend_krw(data, new_fx, target_ym_prefix, today_str)

    history = data.setdefault("monthly_history", [])
    for h in history:
        if h.get("month") == cur_ym:
            h["total_krw"] = int(total_krw)
            if auto_div_krw > 0 or h.get("dividend_krw") is None:
                h["dividend_krw"] = auto_div_krw
            break
    else:
        history.append({
            "month": cur_ym,
            "total_krw": int(total_krw),
            "dividend_krw": auto_div_krw,
        })

    data["monthly_history"] = compact_monthly_history(history)

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(
        f"[{meta['auto_updated_at']}] 완료 | 환율: {new_fx:,.2f} ({fx_src}) | "
        f"시세갱신: {updated_stocks}종목 | 배당공시: {updated_divs}종목 | "
        f"{cur_ym} 전체자산: {total_krw:,}원 | 당월 세후배당: {auto_div_krw:,}원"
    )


if __name__ == "__main__":
    main()
