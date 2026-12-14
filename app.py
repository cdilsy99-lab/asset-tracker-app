import base64
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="실시간 자산 관리 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

LOCAL_TARGET_DIR = r"C:\자산관리"
LOCAL_DATA_FILE = os.path.join(LOCAL_TARGET_DIR, "portfolio_data.json") if os.name == "nt" else "portfolio_data.json"

DEFAULT_PORTFOLIO = {
    "meta": {
        "baseline_date": "2026-12-11",
        "baseline_month": "26/12",
        "fx_usd_krw": 1325.955,
        "notes": "위례 롯데캐슬 6403동 12층 추정 시세 17.20억 원, CMA-RP 32,528,956원, GLDM 120주 반영",
    },
    "real_estate": [
        {
            "name": "위례 롯데캐슬 6403동 12층",
            "value_krw": 1720000000,
            "note": "추정 시세",
            "naver_complex_no": "107549",
            "area_m2": 84,
        }
    ],
    "cash": [
        {
            "name": "CMA-RP 계좌",
            "value_krw": 32528956,
            "note": "현금성 유동성 자산",
        }
    ],
    "stocks": [
        {"ticker": "SCHD", "name": "SCHD", "market": "US", "shares": 8900, "price": 34.35, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "DGRO", "name": "DGRO", "market": "US", "shares": 1329, "price": 78.12, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "VOO", "name": "VOO", "market": "US", "shares": 110, "price": 646.73, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "IVV", "name": "IVV", "market": "US", "shares": 38, "price": 706.65, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "VIG", "name": "VIG", "market": "US", "shares": 40, "price": 238.74, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "O", "name": "리얼티인컴 (O)", "market": "US", "shares": 179, "price": 58.6, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "ABBV", "name": "애브비 (ABBV)", "market": "US", "shares": 47, "price": 293.04, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "XOM", "name": "엑슨모빌 (XOM)", "market": "US", "shares": 57, "price": 161.01, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "PG", "name": "P&G (PG)", "market": "US", "shares": 8, "price": 173.73, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "GLDM", "name": "GLDM", "market": "US", "shares": 120, "price": 73.01, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 2883, "price": 78885, "avg_price": 0.0, "currency": "KRW", "account": "유안타증권 (일반/ISA/RIA) + 하나증권"},
        {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 235, "price": 1165000, "avg_price": 0.0, "currency": "KRW", "account": "하나증권 + 한투 + 우리사주"},
        {"ticker": "082740.KS", "name": "한화엔진", "market": "KR", "shares": 1, "price": 26750, "avg_price": 0.0, "currency": "KRW", "account": "하나증권 (일반)"},
        {"ticker": "003470.KS", "name": "유안타증권", "market": "KR", "shares": 2, "price": 4095, "avg_price": 0.0, "currency": "KRW", "account": "하나증권 (일반)"},
    ],
    "monthly_history": [
        {"month": "26/12", "total_krw": 2997187501, "dividend_krw": None}
    ],
    "dividend_tracking": {},
}

KR_STOCK_PRESETS = {
    "KODEX 200": {"ticker": "069500.KS", "name": "KODEX 200"},
    "069500": {"ticker": "069500.KS", "name": "KODEX 200"},
    "SK하이닉스": {"ticker": "000660.KS", "name": "SK하이닉스"},
    "SK하이닉스우": {"ticker": "000665.KS", "name": "SK하이닉스우"},
    "000660": {"ticker": "000660.KS", "name": "SK하이닉스"},
    "삼성전자": {"ticker": "005930.KS", "name": "삼성전자"},
    "005930": {"ticker": "005930.KS", "name": "삼성전자"},
    "삼성전자우": {"ticker": "005935.KS", "name": "삼성전자우"},
    "005935": {"ticker": "005935.KS", "name": "삼성전자우"},
    "한화엔진": {"ticker": "082740.KS", "name": "한화엔진"},
    "082740": {"ticker": "082740.KS", "name": "한화엔진"},
    "유안타증권": {"ticker": "003470.KS", "name": "유안타증권"},
    "003470": {"ticker": "003470.KS", "name": "유안타증권"},
    "TIGER 미국S&P500": {"ticker": "360750.KS", "name": "TIGER 미국S&P500"},
    "360750": {"ticker": "360750.KS", "name": "TIGER 미국S&P500"},
    "TIGER 미국배당다우존스": {"ticker": "458730.KS", "name": "TIGER 미국배당다우존스"},
    "458730": {"ticker": "458730.KS", "name": "TIGER 미국배당다우존스"},
    "ACE KRX금현물": {"ticker": "411060.KS", "name": "ACE KRX금현물"},
    "411060": {"ticker": "411060.KS", "name": "ACE KRX금현물"},
}

BASE_ACCOUNT_CHOICES = [
    "유안타증권 (일반)",
    "유안타증권 (ISA)",
    "유안타증권 (RIA)",
    "유안타증권 (일반/ISA/RIA) + 하나증권",
    "하나증권 (일반)",
    "하나증권 + 한투 + 우리사주",
    "한국투자증권",
    "우리사주조합",
]

BASE_CASH_ACCOUNT_CHOICES = [
    "CMA-RP 계좌",
    "종합매매 예수금",
]

REAL_ESTATE_PRESETS = {
    "위례 롯데캐슬 6403동 12층": {
        "search_keyword": "위례롯데캐슬",
        "naver_complex_no": "107549",
        "area_m2": 84,
    }
}

NOTE_CHOICES = [
    "추정 시세",
    "현금성 유동성 자산",
    "매도 대금 반영",
    "추가 입금",
    "배당금 입금",
    "실거래가/호가 조회 반영",
]


def parse_krw_amount(raw_text: str, small_num_is_eok: bool = False) -> int:
    s = str(raw_text or "").strip().replace(",", "").replace(" ", "")
    if not s:
        raise ValueError("금액이 입력되지 않았습니다.")
    if "억" in s or "만" in s:
        total = 0.0
        m_eok = re.search(r"([0-9]+(?:\.[0-9]+)?)억", s)
        if m_eok:
            total += float(m_eok.group(1)) * 100_000_000
        m_man = re.search(r"([0-9]+(?:\.[0-9]+)?)만", s)
        if m_man:
            total += float(m_man.group(1)) * 10_000
        if total > 0:
            return round(total)
    s_num = re.sub(r"원$", "", s)
    val = float(s_num)
    if small_num_is_eok and 0 < val < 1000:
        return round(val * 100_000_000)
    return round(val)


def format_eok_krw(val_krw: int) -> str:
    val = int(val_krw)
    if val >= 100_000_000:
        return f"{val:,}원 (약 {val / 1e8:.2f}억 원)"
    return f"{val:,}원"


def is_valid_account_name(name: str) -> bool:
    clean = (name or "").strip()
    return bool(clean) and not clean.isdigit()


def sanitize_portfolio_accounts(data: dict) -> dict:
    for s in data.get("stocks", []):
        acc = (s.get("account") or "").strip()
        if acc.isdigit():
            s["account"] = "미지정 계좌"
        if "avg_price" not in s or s["avg_price"] is None:
            s["avg_price"] = 0.0
    customs = data.get("custom_accounts", [])
    data["custom_accounts"] = [c.strip() for c in customs if is_valid_account_name(c)]
    if "dividend_tracking" not in data or not isinstance(data["dividend_tracking"], dict):
        data["dividend_tracking"] = {}
    return data


def get_tracked_accounts(data: dict) -> list:
    ordered = []
    for s in data.get("stocks", []):
        acc = (s.get("account") or "").strip()
        if is_valid_account_name(acc) and acc != "미지정 계좌" and acc not in ordered:
            ordered.append(acc)
    for acc in data.get("custom_accounts", []):
        acc_clean = (acc or "").strip()
        if is_valid_account_name(acc_clean) and acc_clean not in ordered:
            ordered.append(acc_clean)
    for acc in BASE_ACCOUNT_CHOICES:
        if acc not in ordered:
            ordered.append(acc)
    return ordered


def register_custom_account(data: dict, account_name: str) -> bool:
    acc = (account_name or "").strip()
    if not is_valid_account_name(acc):
        return False
    customs = data.setdefault("custom_accounts", [])
    if acc not in customs and acc not in BASE_ACCOUNT_CHOICES:
        customs.append(acc)
    return True


def resolve_kr_ticker(user_input: str, default_suffix: str = "KS") -> tuple:
    raw = user_input.strip()
    if not raw:
        return "", ""
    upper = raw.upper()
    if upper in KR_STOCK_PRESETS:
        preset = KR_STOCK_PRESETS[upper]
        return preset["ticker"], preset["name"]
    for key, preset in KR_STOCK_PRESETS.items():
        if key.upper() == upper:
            return preset["ticker"], preset["name"]
    if upper.endswith(".KS") or upper.endswith(".KQ"):
        return upper, raw
    if raw.isdigit() and len(raw) == 6:
        suffix = "KQ" if default_suffix == "KQ" else "KS"
        return f"{raw}.{suffix}", raw
    return upper, raw


# --- 전체 자산 월별 Trend 누적 & 1년 초과 연도 압축 로직 ---
def parse_month_key(m_str: str) -> tuple:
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
                "_ym": ym_tuple,
            }

    if not parsed_map:
        return history_list

    sorted_keys = sorted(parsed_map.keys())
    now = datetime.now()
    latest_y, latest_m = max(sorted_keys[-1], (now.year, now.month))
    latest_abs_month = latest_y * 12 + latest_m
    cutoff_abs_month = latest_abs_month - 11

    recent_items = []
    older_by_year = {}

    for ym in sorted_keys:
        abs_m = ym[0] * 12 + ym[1]
        rec = parsed_map[ym]
        if abs_m >= cutoff_abs_month:
            recent_items.append(rec)
        else:
            older_by_year[ym[0]] = rec

    compacted = []
    for yr in sorted(older_by_year.keys()):
        r = older_by_year[yr]
        compacted.append({
            "month": r["month"],
            "total_krw": r["total_krw"],
            "dividend_krw": r["dividend_krw"],
        })
    for r in recent_items:
        compacted.append({
            "month": r["month"],
            "total_krw": r["total_krw"],
            "dividend_krw": r["dividend_krw"],
        })
    return compacted


def build_asset_trend_series(history_list: list) -> tuple:
    compacted = compact_monthly_history(history_list)
    if not compacted:
        return [], [], []

    parsed_items = []
    for h in compacted:
        ym = parse_month_key(h.get("month", ""))
        if ym and h.get("total_krw") is not None:
            parsed_items.append((ym, float(h["total_krw"]) / 1e8, h["month"]))

    if not parsed_items:
        return [], [], []

    now = datetime.now()
    latest_y, latest_m = max(parsed_items[-1][0], (now.year, now.month))
    cutoff_abs_month = (latest_y * 12 + latest_m) - 11

    x_labels, y_vals, text_vals = [], [], []
    for (yr, mo), val_eok, orig_m in parsed_items:
        abs_m = yr * 12 + mo
        if abs_m < cutoff_abs_month:
            label = f"{yr}년"
        else:
            label = f"{yr % 100:02d}/{mo:02d}"
        x_labels.append(label)
        y_vals.append(val_eok)
        text_vals.append(f"{val_eok:.2f}억")

    return x_labels, y_vals, text_vals


# --- GitHub Private Repo 실시간 양방향 동기화 모듈 (HTTP 409 Conflict 자동 복구 내장) ---
def get_github_config() -> dict:
    try:
        if "github" in st.secrets:
            cfg = st.secrets["github"]
            if cfg.get("token") and cfg.get("repo"):
                return {
                    "token": cfg["token"],
                    "repo": cfg["repo"],
                    "path": cfg.get("path", "portfolio_data.json"),
                    "branch": cfg.get("branch", "main"),
                }
    except Exception:
        pass
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPO", "").strip()
    if token and repo:
        return {
            "token": token,
            "repo": repo,
            "path": os.environ.get("GITHUB_PATH", "portfolio_data.json"),
            "branch": os.environ.get("GITHUB_BRANCH", "main"),
        }
    return {}


def github_get_latest_sha(cfg: dict) -> str:
    ts_nonce = int(time.time() * 1000)
    api_url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}?ref={cfg['branch']}&_t={ts_nonce}"
    req = Request(
        api_url,
        headers={
            "Authorization": f"Bearer {cfg['token']}",
            "Accept": "application/vnd.github+json",
            "Cache-Control": "no-cache",
            "User-Agent": "AssetTrackerApp",
        },
    )
    try:
        with urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            return payload.get("sha", "")
    except HTTPError as e:
        if e.code == 404:
            return ""
        raise
    except Exception:
        return ""


def github_load_data(cfg: dict) -> tuple:
    ts_nonce = int(time.time() * 1000)
    api_url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}?ref={cfg['branch']}&_t={ts_nonce}"
    req = Request(
        api_url,
        headers={
            "Authorization": f"Bearer {cfg['token']}",
            "Accept": "application/vnd.github+json",
            "Cache-Control": "no-cache",
            "User-Agent": "AssetTrackerApp",
        },
    )
    try:
        with urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            content_b64 = payload.get("content", "")
            sha = payload.get("sha", "")
            decoded = base64.b64decode(content_b64).decode("utf-8")
            data = sanitize_portfolio_accounts(json.loads(decoded))
            return data, sha, "GitHub 클라우드 동기화 완료"
    except Exception as e:
        return None, "", f"GitHub 불러오기 실패 ({e})"


def github_save_data(cfg: dict, data: dict, sha: str = "", max_retries: int = 3) -> tuple:
    api_url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}"
    sanitize_portfolio_accounts(data)
    if "monthly_history" in data:
        data["monthly_history"] = compact_monthly_history(data["monthly_history"])
    raw_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    encoded_content = base64.b64encode(raw_bytes).decode("ascii")

    latest_sha = github_get_latest_sha(cfg) or sha

    last_err = ""
    for attempt in range(max_retries):
        if attempt > 0:
            time.sleep(0.4 * attempt)
            latest_sha = github_get_latest_sha(cfg)

        body = {
            "message": f"Update portfolio ({datetime.now().strftime('%Y-%m-%d %H:%M')})",
            "content": encoded_content,
            "branch": cfg["branch"],
        }
        if latest_sha:
            body["sha"] = latest_sha

        req = Request(
            api_url,
            data=json.dumps(body).encode("utf-8"),
            method="PUT",
            headers={
                "Authorization": f"Bearer {cfg['token']}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "AssetTrackerApp",
            },
        )
        try:
            with urlopen(req, timeout=8) as resp:
                res_payload = json.loads(resp.read().decode("utf-8"))
                new_sha = res_payload.get("content", {}).get("sha", latest_sha)
                return True, new_sha, "PC·모바일 클라우드 저장 완료"
        except HTTPError as e:
            last_err = f"HTTP Error {e.code}: {e.reason}"
            if e.code in (409, 422):
                continue
            return False, latest_sha, f"GitHub 저장 오류: {last_err}"
        except Exception as e:
            last_err = str(e)
            return False, latest_sha, f"GitHub 저장 오류: {last_err}"

    return False, latest_sha, f"GitHub 저장 오류 (재시도 초과): {last_err}"


def load_portfolio_state() -> None:
    if "portfolio_data" in st.session_state:
        return

    gh_cfg = get_github_config()
    if gh_cfg:
        data, sha, msg = github_load_data(gh_cfg)
        if data is not None:
            st.session_state["portfolio_data"] = data
            st.session_state["github_sha"] = sha
            st.session_state["sync_status"] = msg
            try:
                if os.path.isdir(LOCAL_TARGET_DIR):
                    with open(LOCAL_DATA_FILE, "w", encoding="utf-8") as f:
                        json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
            return

    if os.path.exists(LOCAL_DATA_FILE):
        with open(LOCAL_DATA_FILE, "r", encoding="utf-8") as f:
            data = sanitize_portfolio_accounts(json.load(f))
        st.session_state["portfolio_data"] = data
        st.session_state["github_sha"] = ""
        st.session_state["sync_status"] = f"로컬 파일 로드 ({LOCAL_DATA_FILE})"
        return

    st.session_state["portfolio_data"] = json.loads(json.dumps(DEFAULT_PORTFOLIO))
    st.session_state["github_sha"] = ""
    st.session_state["sync_status"] = "기본 포트폴리오 로드됨 (클라우드/로컬 저장 준비)"


def persist_portfolio_state(data: dict) -> str:
    sanitize_portfolio_accounts(data)
    if "monthly_history" in data:
        data["monthly_history"] = compact_monthly_history(data["monthly_history"])
    st.session_state["portfolio_data"] = data
    msgs = []

    try:
        parent_dir = os.path.dirname(LOCAL_DATA_FILE)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(LOCAL_DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        msgs.append("로컬 JSON 저장됨")
    except Exception:
        pass

    gh_cfg = get_github_config()
    if gh_cfg:
        sha = st.session_state.get("github_sha", "")
        ok, new_sha, gh_msg = github_save_data(gh_cfg, data, sha)
        if ok:
            st.session_state["github_sha"] = new_sha
        msgs.append(gh_msg)

    status = " | ".join(msgs) if msgs else "세션 반영 완료"
    st.session_state["sync_status"] = status
    return status


# --- 실시간 환율 / 주식 / 기간 수익률 벤치마크 / 배당 공식 기록 자동 Tracking / 부동산 시세 조회 ---
def fetch_latest_fx_usd_krw(fallback_fx: float) -> tuple:
    urls = [
        "https://query1.finance.yahoo.com/v8/finance/chart/KRW=X?range=1d&interval=1m",
        "https://open.er-api.com/v6/latest/USD",
    ]
    for url in urls:
        try:
            with urlopen(url, timeout=4) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                if "chart" in payload:
                    price = payload["chart"]["result"][0]["meta"].get("regularMarketPrice")
                    if price:
                        return float(price), "Yahoo Finance 실시간"
                if "rates" in payload and "KRW" in payload["rates"]:
                    return float(payload["rates"]["KRW"]), "ExchangeRate-API 실시간"
        except (URLError, TimeoutError, ValueError, KeyError, Exception):
            continue
    return float(fallback_fx), "저장된 기준 환율"


def fetch_stock_price(ticker: str, fallback_price: float) -> tuple:
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?range=1d&interval=1m"
        with urlopen(url, timeout=4) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            price = payload["chart"]["result"][0]["meta"].get("regularMarketPrice")
            if price:
                return float(price), "실시간 조회"
    except Exception:
        pass
    return float(fallback_price), "저장 단가"


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_ticker_period_returns(ticker: str) -> dict:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?range=1y&interval=1d"
        req = Request(url, headers=headers)
        with urlopen(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            res0 = payload.get("chart", {}).get("result", [{}])[0]
            timestamps = res0.get("timestamp", [])
            closes = res0.get("indicators", {}).get("quote", [{}])[0].get("close", [])
            pts = []
            for ts, c in zip(timestamps, closes):
                if c is not None and float(c) > 0:
                    dt = datetime.fromtimestamp(int(ts), tz=timezone.utc)
                    pts.append((dt, float(c)))
            if len(pts) < 2:
                return {}

            latest_dt, latest_p = pts[-1]
            cur_year = latest_dt.year

            dt_1m = latest_dt - timedelta(days=30)
            dt_3m = latest_dt - timedelta(days=90)

            p_1m = next((p for dt, p in pts if dt >= dt_1m), pts[0][1])
            p_3m = next((p for dt, p in pts if dt >= dt_3m), pts[0][1])
            p_ytd = next((p for dt, p in pts if dt.year == cur_year), pts[0][1])
            p_1y = pts[0][1]

            return {
                "1M": (latest_p - p_1m) / p_1m * 100 if p_1m else None,
                "3M": (latest_p - p_3m) / p_3m * 100 if p_3m else None,
                "YTD": (latest_p - p_ytd) / p_ytd * 100 if p_ytd else None,
                "1Y": (latest_p - p_1y) / p_1y * 100 if p_1y else None,
            }
    except Exception:
        return {}


def compute_benchmark_and_portfolio_returns(data: dict, fx_rate: float) -> dict:
    weighted_sums = {"1M": 0.0, "3M": 0.0, "YTD": 0.0, "1Y": 0.0}
    weight_totals = {"1M": 0.0, "3M": 0.0, "YTD": 0.0, "1Y": 0.0}

    cost_total_krw = 0
    eval_with_cost_krw = 0
    cost_stock_rows = []

    for s in data.get("stocks", []):
        ticker = (s.get("ticker") or "").strip()
        shares = float(s.get("shares", 0))
        price = float(s.get("price", 0))
        avg_p = float(s.get("avg_price") or 0)
        curr = s.get("currency", "USD").upper()
        fx_mult = fx_rate if curr == "USD" else 1.0
        val_krw = shares * price * fx_mult

        if ticker and val_krw > 0:
            rets = fetch_ticker_period_returns(ticker)
            for period in ("1M", "3M", "YTD", "1Y"):
                r_val = rets.get(period)
                if r_val is not None:
                    weighted_sums[period] += val_krw * r_val
                    weight_totals[period] += val_krw

        if avg_p > 0 and shares > 0:
            c_krw = round(shares * avg_p * fx_mult)
            e_krw = round(val_krw)
            pnl_krw = e_krw - c_krw
            pnl_pct = (price - avg_p) / avg_p * 100
            cost_total_krw += c_krw
            eval_with_cost_krw += e_krw
            cost_stock_rows.append({
                "종목명": s.get("name", ticker),
                "평단가": f"${avg_p:,.2f}" if curr == "USD" else f"{avg_p:,.0f}원",
                "현재가": f"${price:,.2f}" if curr == "USD" else f"{price:,.0f}원",
                "수익률": f"{pnl_pct:+.2f}%",
                "평가손익(원)": f"{pnl_krw:+,}원",
                "_pnl_pct": pnl_pct,
            })

    port_rets = {
        p: (weighted_sums[p] / weight_totals[p]) if weight_totals[p] > 0 else None
        for p in ("1M", "3M", "YTD", "1Y")
    }
    sp500_rets = fetch_ticker_period_returns("^GSPC")
    kospi_rets = fetch_ticker_period_returns("^KS11")

    actual_total_pct = ((eval_with_cost_krw - cost_total_krw) / cost_total_krw * 100) if cost_total_krw > 0 else None
    actual_total_pnl = (eval_with_cost_krw - cost_total_krw) if cost_total_krw > 0 else 0

    return {
        "port_rets": port_rets,
        "sp500_rets": sp500_rets,
        "kospi_rets": kospi_rets,
        "cost_total_krw": cost_total_krw,
        "eval_with_cost_krw": eval_with_cost_krw,
        "actual_total_pct": actual_total_pct,
        "actual_total_pnl": actual_total_pnl,
        "cost_stock_rows": cost_stock_rows,
    }


def analyze_portfolio_pros_cons(calc: dict) -> tuple:
    strengths = []
    weaknesses = []

    total_asset = calc["total_asset_krw"] or 1
    stock_total = calc["stock_total_krw"] or 1
    re_pct = calc["re_total_krw"] / total_asset * 100
    cash_pct = calc["cash_total_krw"] / total_asset * 100
    us_stock_pct = calc["us_total_krw"] / stock_total * 100

    rows = sorted(calc["stock_rows"], key=lambda x: x["원화환산액"], reverse=True)
    top1 = rows[0] if rows else None
    top2_sum_pct = sum(r["비중(%)"] for r in rows[:2])

    div_tickers = {"SCHD", "DGRO", "VIG", "O", "ABBV", "XOM", "PG", "458730.KS"}
    div_krw = sum(r["원화환산액"] for r in rows if r["티커"].upper() in div_tickers)
    div_pct = div_krw / stock_total * 100

    index_tickers = {"VOO", "IVV", "069500.KS", "360750.KS"}
    index_krw = sum(r["원화환산액"] for r in rows if r["티커"].upper() in index_tickers)
    index_pct = index_krw / stock_total * 100

    gold_krw = sum(r["원화환산액"] for r in rows if "GLDM" in r["티커"].upper() or "411060" in r["티커"])
    gold_pct = gold_krw / stock_total * 100

    if div_pct >= 30:
        strengths.append(f"**안정적 배당성장 현금흐름:** 주식 내 배당주·배당 ETF 비중이 **{div_pct:.1f}%**로 하락장 방어력과 꾸준한 현금 인컴이 우수합니다.")
    if index_pct >= 15:
        strengths.append(f"**한·미 대표 지수 코어 보유:** S&P500(VOO·IVV)과 KOSPI200(KODEX 200)이 **{index_pct:.1f}%**를 차지해 시장 평균 성장성을 안정적으로 추종합니다.")
    if 40 <= us_stock_pct <= 75:
        strengths.append(f"**글로벌 통화 분산 균형:** 미국({us_stock_pct:.1f}%)과 국내({100 - us_stock_pct:.1f}%) 주식 비중이 균형을 이루어 단일 국가 리스크가 완화됩니다.")
    if gold_pct > 0 or calc["cash_total_krw"] > 0:
        strengths.append(f"**안전판(현금·금) 확보:** CMA 현금({calc['cash_total_krw']/1e4:,.0f}만 원)과 금 ETF(GLDM)를 함께 보유해 급락 시 추가 매수 여력을 갖추고 있습니다.")

    if top2_sum_pct >= 45 and len(rows) >= 2:
        weaknesses.append(f"**상위 2개 종목 집중도 높음:** {rows[0]['종목명']}({rows[0]['비중(%)']}%)과 {rows[1]['종목명']}({rows[1]['비중(%)']}%) 합산 비중이 **{top2_sum_pct:.1f}%**로 특정 테마·반도체 업황 변동에 민감합니다.")
    elif top1 and top1["비중(%)"] >= 28:
        weaknesses.append(f"**단일 종목 편중 주의:** {top1['종목명']} 비중이 주식의 **{top1['비중(%)']}%**를 차지해 리밸런싱 기준선 관리가 필요합니다.")

    if re_pct >= 50:
        weaknesses.append(f"**부동산 비중 편중 ({re_pct:.1f}%):** 전체 자산의 절반 이상이 실물 부동산에 묶여 있어 즉시 현금화 가능한 유동성 비율({cash_pct:.1f}%)이 낮은 편입니다.")
    if us_stock_pct >= 55:
        weaknesses.append(f"**원/달러 환율 변동 노출:** 미국 자산 비중({us_stock_pct:.1f}%)이 높아 원화 강세(환율 하락) 구간에서는 원화 환산 평가액이 일시 축소될 수 있습니다.")

    if not strengths:
        strengths.append("**다자산 분산 구조:** 부동산·주식·현금성 자산으로 포트폴리오가 체계적으로 분산되어 있습니다.")
    if not weaknesses:
        weaknesses.append("**특이 편중 리스크 양호:** 현재 자산군 및 종목별 비중이 안정적인 분산 범위 내에 있습니다.")

    return strengths, weaknesses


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
        with urlopen(req, timeout=6) as resp:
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
        with urlopen(req2, timeout=5) as resp2:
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

    today_str = datetime.now().strftime("%Y-%m-%d")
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
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "upcoming_ex_date": upcoming_ex_date,
        "upcoming_pay_date": official_pay_date,
        "last_received_ex_date": last_received_ex_date,
        "last_received_pay_date": last_received_pay_date,
        "last_received_dps": last_received_dps,
        "history": events_list,
    }


def sync_all_official_dividends(data: dict) -> tuple:
    tracking = data.setdefault("dividend_tracking", {})
    success_cnt = 0
    total_cnt = 0
    for s in data.get("stocks", []):
        ticker = (s.get("ticker") or "").strip()
        if not ticker:
            continue
        total_cnt += 1
        res = fetch_official_dividend_history(ticker)
        if res.get("history") or res.get("upcoming_ex_date"):
            res["name"] = s.get("name", ticker)
            res["currency"] = s.get("currency", "USD")
            tracking[ticker] = res
            success_cnt += 1
    return success_cnt, total_cnt


def auto_daily_refresh_on_open(data: dict) -> bool:
    """
    대시보드 접속 시 오늘(KST 기준) 아직 시세·환율·배당이 갱신되지 않았다면
    자동으로 1회 최신화하고 클라우드에 저장합니다.
    """
    if st.session_state.get("auto_refreshed_checked"):
        return False
    st.session_state["auto_refreshed_checked"] = True

    kst_now = datetime.now(timezone(timedelta(hours=9)))
    today_kst = kst_now.strftime("%Y-%m-%d")
    meta = data.setdefault("meta", {})

    if meta.get("last_auto_update_date") == today_kst:
        return False

    try:
        new_fx, _ = fetch_latest_fx_usd_krw(meta.get("fx_usd_krw", 1325.955))
        meta["fx_usd_krw"] = new_fx

        for s in data.get("stocks", []):
            if s.get("ticker"):
                p, src = fetch_stock_price(s["ticker"], float(s["price"]))
                if src == "실시간 조회":
                    s["price"] = p

        sync_all_official_dividends(data)
        fetch_ticker_period_returns.clear()
        meta["last_auto_update_date"] = today_kst
        meta["baseline_date"] = today_kst
        persist_portfolio_state(data)
        return True
    except Exception:
        return False


def parse_korean_price_text_to_krw(price_str: str) -> int:
    clean = (price_str or "").replace(",", "").replace(" ", "")
    total = 0
    m_eok = re.search(r"(\d+)억", clean)
    if m_eok:
        total += int(m_eok.group(1)) * 100_000_000
    after_eok = clean.split("억")[-1] if "억" in clean else clean
    m_man = re.search(r"(\d+)", after_eok)
    if m_man:
        total += int(m_man.group(1)) * 10_000
    return total


def fetch_real_estate_quote(name: str, existing_item: dict = None) -> tuple:
    preset = REAL_ESTATE_PRESETS.get(name, {})
    complex_no = (existing_item or {}).get("naver_complex_no") or preset.get("naver_complex_no", "")
    area_m2 = (existing_item or {}).get("area_m2") or preset.get("area_m2", 84)
    fallback_val = int((existing_item or {}).get("value_krw", 0))

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Referer": "https://m.land.naver.com/",
    }
    if complex_no:
        try:
            url = f"https://m.land.naver.com/complex/getComplexArticleList?hscpNo={complex_no}&tradTpCd=A1&order=date_&showR0=N&page=1"
            req = Request(url, headers=headers)
            with urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                articles = data.get("result", {}).get("list", [])
                prices = []
                for art in articles:
                    spc = float(art.get("spc2") or art.get("spc1") or 0)
                    if area_m2 and spc and abs(spc - float(area_m2)) > 15:
                        continue
                    p_krw = parse_korean_price_text_to_krw(art.get("prcInfo", ""))
                    if p_krw >= 100_000_000:
                        prices.append(p_krw)
                if not prices:
                    for art in articles:
                        p_krw = parse_korean_price_text_to_krw(art.get("prcInfo", ""))
                        if p_krw >= 100_000_000:
                            prices.append(p_krw)
                if prices:
                    prices.sort()
                    mid_val = prices[len(prices) // 2]
                    info = f"네이버 부동산 매물 {len(prices)}건 중앙값 ({prices[0]/1e8:.2f}억~{prices[-1]/1e8:.2f}억)"
                    return mid_val, info
        except Exception:
            pass

    keyword = preset.get("search_keyword") or re.sub(r"\d+동.*$", "", name).strip()
    search_url = f"https://new.land.naver.com/search?sk={quote(keyword)}"
    return fallback_val, search_url


def calculate_portfolio(data: dict, fx_rate: float) -> dict:
    stock_rows = []
    us_total_usd = 0.0
    us_total_krw = 0
    kr_total_krw = 0
    account_summary = {}

    for item in data.get("stocks", []):
        shares = float(item["shares"])
        price = float(item["price"])
        if item.get("currency", "USD").upper() == "USD":
            usd_val = shares * price
            krw_val = round(usd_val * fx_rate)
            us_total_usd += usd_val
            us_total_krw += krw_val
            calc_text = f"{shares:g}주 × ${price:,.2f} × {fx_rate:,.2f}"
            price_text = f"${price:,.2f}"
        else:
            usd_val = None
            krw_val = round(shares * price)
            kr_total_krw += krw_val
            calc_text = f"{shares:g}주 × {price:,.0f}원"
            price_text = f"{price:,.0f}원"

        acc_label = (item.get("account") or "미지정 계좌").strip()
        acc_entry = account_summary.setdefault(acc_label, {"계좌명": acc_label, "평가금액": 0, "종목수": 0, "보유종목": []})
        acc_entry["평가금액"] += krw_val
        acc_entry["종목수"] += 1
        acc_entry["보유종목"].append(item.get("name", item.get("ticker", "")))

        stock_rows.append({
            "종목명": item.get("name", ""),
            "티커": item.get("ticker", ""),
            "시장": "미국" if item.get("currency", "USD").upper() == "USD" else "국내",
            "보유계좌": acc_label,
            "보유수량": shares,
            "단가표시": price_text,
            "계산식": calc_text,
            "원화환산액": krw_val,
        })

    stock_total_krw = us_total_krw + kr_total_krw
    for r in stock_rows:
        r["비중(%)"] = round(r["원화환산액"] / stock_total_krw * 100, 1) if stock_total_krw else 0.0

    account_rows = sorted(account_summary.values(), key=lambda x: x["평가금액"], reverse=True)
    for ar in account_rows:
        ar["비중(%)"] = round(ar["평가금액"] / stock_total_krw * 100, 1) if stock_total_krw else 0.0
        ar["보유종목"] = ", ".join(ar["보유종목"])

    re_total_krw = sum(int(x.get("value_krw", 0)) for x in data.get("real_estate", []))
    cash_total_krw = sum(int(x.get("value_krw", 0)) for x in data.get("cash", []))
    total_asset_krw = re_total_krw + stock_total_krw + cash_total_krw

    return {
        "fx_rate": fx_rate,
        "stock_rows": stock_rows,
        "account_rows": account_rows,
        "us_total_krw": us_total_krw,
        "kr_total_krw": kr_total_krw,
        "stock_total_krw": stock_total_krw,
        "re_total_krw": re_total_krw,
        "cash_total_krw": cash_total_krw,
        "total_asset_krw": total_asset_krw,
    }


def get_top5_stocks_by_weight(data: dict, fx_rate: float) -> list:
    enriched = []
    for s in data.get("stocks", []):
        shares = float(s.get("shares", 0))
        price = float(s.get("price", 0))
        curr = s.get("currency", "USD").upper()
        krw_val = round(shares * price * fx_rate) if curr == "USD" else round(shares * price)
        enriched.append((krw_val, s))
    enriched.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in enriched[:5]]


def format_dps_value(val: float, currency: str) -> str:
    if val is None or val <= 0:
        return "-"
    if currency.upper() == "USD":
        return f"${val:,.4f}"
    return f"{val:,.0f}원"


# ================= 메인 UI =================
load_portfolio_state()
data = st.session_state["portfolio_data"]

if auto_daily_refresh_on_open(data):
    st.toast("🌅 오늘 첫 접속 시세·환율·배당 자동 업데이트 완료!", icon="✅")

st.markdown(
    """
    <style>
      .block-container { padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1200px; }
      div[data-testid="stMetric"] {
        background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 14px;
      }
      .stTabs [data-baseweb="tab-list"] { gap: 6px; flex-wrap: wrap; }
      .stTabs [data-baseweb="tab"] { padding: 8px 14px; border-radius: 8px; font-weight: 600; }
      .diag-box-pro {
        background: #f0fdf4; border-left: 4px solid #16a34a; border-radius: 10px; padding: 14px 16px; height: 100%;
      }
      .diag-box-con {
        background: #fef2f2; border-left: 4px solid #dc2626; border-radius: 10px; padding: 14px 16px; height: 100%;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

app_pw = ""
try:
    app_pw = st.secrets.get("app_password", "")
except Exception:
    app_pw = os.environ.get("APP_PASSWORD", "")

if app_pw and not st.session_state.get("authenticated", False):
    st.title("🔒 자산 관리 대시보드 로그인")
    pw_in = st.text_input("접속 비밀번호를 입력하세요", type="password")
    if st.button("로그인", use_container_width=True, type="primary"):
        if pw_in == app_pw:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("비밀번호가 일치하지 않습니다.")
    st.stop()

st.title("📊 실시간 자산 관리 대시보드")
st.caption(f"동기화 상태: {st.session_state.get('sync_status', '')}")

b1, b2 = st.columns(2)
with b1:
    if st.button("🔄 실시간 시세·환율·배당 갱신", use_container_width=True, type="primary"):
        with st.spinner("미국/국내 시세, 환율 및 공식 배당 기록 조회 중..."):
            new_fx, fx_src = fetch_latest_fx_usd_krw(data["meta"].get("fx_usd_krw", 1325.955))
            data["meta"]["fx_usd_krw"] = new_fx
            updated_cnt = 0
            for s in data.get("stocks", []):
                if s.get("ticker"):
                    p, src = fetch_stock_price(s["ticker"], float(s["price"]))
                    if src == "실시간 조회":
                        s["price"] = p
                        updated_cnt += 1
            div_ok, div_tot = sync_all_official_dividends(data)
            fetch_ticker_period_returns.clear()
            kst_today = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")
            data["meta"]["last_auto_update_date"] = kst_today
            data["meta"]["baseline_date"] = kst_today
            msg = persist_portfolio_state(data)
            st.success(f"환율 {new_fx:,.2f}원 ({fx_src}) / 시세 {updated_cnt}종목 / 배당공시 {div_ok}/{div_tot}종목 갱신 완료 ({msg})")
            st.rerun()
with b2:
    if st.button("☁️ 클라우드 새로고침", use_container_width=True):
        if "portfolio_data" in st.session_state:
            del st.session_state["portfolio_data"]
        fetch_ticker_period_returns.clear()
        st.rerun()

fx_rate = float(data["meta"].get("fx_usd_krw", 1325.955))
calc = calculate_portfolio(data, fx_rate=fx_rate)

k1, k2, k3, k4 = st.columns(4)
k1.metric("전체 자산 합계", f"{calc['total_asset_krw']/1e8:.2f}억 원", f"{calc['total_asset_krw']:,}원")
k2.metric("주식 자산 합계", f"{calc['stock_total_krw']/1e8:.2f}억 원", f"미국 {calc['us_total_krw']/1e8:.2f}억 / 국내 {calc['kr_total_krw']/1e8:.2f}억")
k3.metric("부동산 / 현금(CMA)", f"{(calc['re_total_krw']+calc['cash_total_krw'])/1e8:.2f}억 원", f"부동산 {calc['re_total_krw']/1e8:.2f}억 + CMA {calc['cash_total_krw']/1e4:,.0f}만")
k4.metric("적용 환율 (USD/KRW)", f"{fx_rate:,.2f}원", f"기준일: {data['meta'].get('baseline_date', '')}")

# ================= 상단 핵심 브리핑: ① 시장 대비 수익률 비교 & ② 포트폴리오 장/단점 진단 =================
with st.expander("🧭 포트폴리오 장/단점 진단 & 시장 대비 수익률 비교 (상단 브리핑)", expanded=True):
    strengths, weaknesses = analyze_portfolio_pros_cons(calc)
    c_pro, c_con = st.columns(2)
    with c_pro:
        pro_html = "<div class='diag-box-pro'><b>✅ 현재 포트폴리오 강점 (장점)</b><ul style='margin-top:6px; margin-bottom:0; padding-left:18px;'>"
        for item in strengths:
            item_html = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", item)
            pro_html += f"<li style='margin-bottom:4px;'>{item_html}</li>"
        pro_html += "</ul></div>"
        st.markdown(pro_html, unsafe_allow_html=True)

    with c_con:
        con_html = "<div class='diag-box-con'><b>⚠️ 점검이 필요한 리스크 (보완점)</b><ul style='margin-top:6px; margin-bottom:0; padding-left:18px;'>"
        for item in weaknesses:
            item_html = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", item)
            con_html += f"<li style='margin-bottom:4px;'>{item_html}</li>"
        con_html += "</ul></div>"
        st.markdown(con_html, unsafe_allow_html=True)

    st.markdown("##### 📈 전체 시장 지수 대비 기간별 수익률 비교 (현재 보유 비중 가중 기준)")
    bench = compute_benchmark_and_portfolio_returns(data, fx_rate)
    p_r = bench["port_rets"]
    sp_r = bench["sp500_rets"]
    ks_r = bench["kospi_rets"]

    def fmt_pct(val):
        return f"{val:+.2f}%" if val is not None else "-"

    def fmt_alpha(p_val, b_val):
        if p_val is None or b_val is None:
            return "-"
        diff = p_val - b_val
        icon = "🔵" if diff >= 0 else "🔴"
        return f"{icon} {diff:+.2f}%p"

    comp_rows = [
        {
            "구분": "내 주식 포트폴리오 (가중평균)",
            "최근 1개월": fmt_pct(p_r.get("1M")),
            "최근 3개월": fmt_pct(p_r.get("3M")),
            "연초 대비 (YTD)": fmt_pct(p_r.get("YTD")),
            "최근 1년": fmt_pct(p_r.get("1Y")),
        },
        {
            "구분": "미국 S&P 500 지수 (^GSPC)",
            "최근 1개월": fmt_pct(sp_r.get("1M")),
            "최근 3개월": fmt_pct(sp_r.get("3M")),
            "연초 대비 (YTD)": fmt_pct(sp_r.get("YTD")),
            "최근 1년": fmt_pct(sp_r.get("1Y")),
        },
        {
            "구분": "한국 KOSPI 지수 (^KS11)",
            "최근 1개월": fmt_pct(ks_r.get("1M")),
            "최근 3개월": fmt_pct(ks_r.get("3M")),
            "연초 대비 (YTD)": fmt_pct(ks_r.get("YTD")),
            "최근 1년": fmt_pct(ks_r.get("1Y")),
        },
        {
            "구분": "S&P 500 대비 초과성과 (Alpha)",
            "최근 1개월": fmt_alpha(p_r.get("1M"), sp_r.get("1M")),
            "최근 3개월": fmt_alpha(p_r.get("3M"), sp_r.get("3M")),
            "연초 대비 (YTD)": fmt_alpha(p_r.get("YTD"), sp_r.get("YTD")),
            "최근 1년": fmt_alpha(p_r.get("1Y"), sp_r.get("1Y")),
        },
    ]
    st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)

    if bench["cost_stock_rows"]:
        st.markdown(
            f"##### 💵 평단가 입력 종목 실제 투자원금 대비 누적 성과: **{bench['actual_total_pct']:+.2f}%** ({bench['actual_total_pnl']:+,}원)"
        )
        df_cost = pd.DataFrame(bench["cost_stock_rows"]).drop(columns=["_pnl_pct"])
        st.dataframe(df_cost, use_container_width=True, hide_index=True)
    else:
        st.caption("💡 각 종목의 실제 매수 평균단가를 알고 계시면 **'💹 주식 추가/수정/매도'** 탭에서 입력해 원금 대비 실제 누적 수익률도 함께 추적할 수 있습니다.")

tab_dash, tab_div, tab_stock, tab_re_cash, tab_acc, tab_month = st.tabs([
    "📈 리포트 & 차트",
    "💰 배당 일정 & 성장 분석",
    "💹 주식 추가/수정/매도",
    "🏠 부동산·CMA 관리",
    "🏦 계좌 Tracking",
    "📅 월별 자산·배당 기록",
])

with tab_dash:
    c_pie1, c_pie2 = st.columns(2)
    with c_pie1:
        st.subheader("전체 자산 비중")
        fig_total = go.Figure(
            data=[
                go.Pie(
                    labels=["부동산", "주식", "현금성(CMA)"],
                    values=[calc["re_total_krw"], calc["stock_total_krw"], calc["cash_total_krw"]],
                    hole=0.45,
                    textinfo="label+percent",
                    marker=dict(colors=["#2563eb", "#16a34a", "#f59e0b"]),
                )
            ]
        )
        fig_total.update_layout(height=300, margin=dict(t=10, b=10, l=10, r=10), showlegend=False)
        st.plotly_chart(fig_total, use_container_width=True)

    with c_pie2:
        st.subheader("미국 vs 국내 주식 비중")
        fig_st = go.Figure(
            data=[
                go.Pie(
                    labels=["미국 주식/ETF", "국내 주식/ETF"],
                    values=[calc["us_total_krw"], calc["kr_total_krw"]],
                    hole=0.45,
                    textinfo="label+percent",
                    marker=dict(colors=["#0284c7", "#7c3aed"]),
                )
            ]
        )
        fig_st.update_layout(height=300, margin=dict(t=10, b=10, l=10, r=10), showlegend=False)
        st.plotly_chart(fig_st, use_container_width=True)

    st.subheader("계좌별 주식 자산 요약")
    if calc["account_rows"]:
        df_acc = pd.DataFrame(calc["account_rows"])
        df_acc["평가금액"] = df_acc["평가금액"].map(lambda x: f"{x:,}원")
        st.dataframe(df_acc, use_container_width=True, hide_index=True)

    st.subheader("종목별 평가 내역")
    if calc["stock_rows"]:
        df_st = pd.DataFrame(calc["stock_rows"])
        df_st["원화환산액"] = df_st["원화환산액"].map(lambda x: f"{x:,}원")
        st.dataframe(df_st, use_container_width=True, hide_index=True)

    x_trend_labels, y_trend_vals, text_trend_vals = build_asset_trend_series(data.get("monthly_history", []))
    st.subheader("전체 자산 누적 Trend (1년 이내: 년/월 · 1년 초과: 연도 압축)")
    fig_bar = go.Figure(
        data=[
            go.Bar(
                x=x_trend_labels,
                y=y_trend_vals,
                marker_color="#16a34a",
                text=text_trend_vals,
                textposition="outside",
            )
        ]
    )
    y_max_bar = max(y_trend_vals) * 1.15 if y_trend_vals else 35
    fig_bar.update_layout(
        height=330,
        xaxis=dict(type="category", title="기간 (1년 초과: 연도 / 1년 이내: 년/월)"),
        yaxis=dict(title="전체 자산 (억 원)", range=[0, y_max_bar]),
        margin=dict(t=20, b=20, l=20, r=20),
    )
    st.plotly_chart(fig_bar, use_container_width=True)

    history_map = {h["month"]: h for h in data.get("monthly_history", [])}
    months_2027 = ["27/01", "27/02", "27/03", "27/04", "27/05", "27/06", "27/07", "27/08", "27/09", "27/10", "27/11", "27/12"]
    div_m, div_c, cum = [], [], 0
    for m in months_2027:
        h = history_map.get(m)
        if h and h.get("dividend_krw") is not None:
            d_val = int(h["dividend_krw"])
            cum += d_val
            div_m.append(d_val)
            div_c.append(cum)
        else:
            div_m.append(None)
            div_c.append(None)

    st.subheader("2027년 월별 배당금 & 누적 배당금")
    fig_div = go.Figure()
    fig_div.add_trace(go.Bar(x=months_2027, y=div_m, name="월별 배당금", marker_color="#2563eb"))
    fig_div.add_trace(go.Scatter(x=months_2027, y=div_c, name="누적 배당금", mode="lines+markers", line=dict(color="#dc2626", width=3), yaxis="y2"))
    fig_div.update_layout(
        height=320,
        yaxis=dict(title="월별 배당금 (원)"),
        yaxis2=dict(title="누적 배당금 (원)", overlaying="y", side="right"),
        margin=dict(t=20, b=20, l=20, r=20),
    )
    st.plotly_chart(fig_div, use_container_width=True)

# ================= 배당 일정 & 성장 분석 (핵심 TOP 5 종목 중심) =================
with tab_div:
    col_d1, col_d2 = st.columns([3, 1.3])
    with col_d1:
        st.subheader("💰 핵심 보유 TOP 5 배당 일정 · 1주당 배당금 성장 Tracking")
        st.caption("주식 평가금액 비중 상위 5개 종목을 기준으로 공식 배당락일, 최근 배당수령일, 1주당 배당금 추이를 자동 추적합니다.")
    with col_d2:
        if st.button("📡 공식 배당 기록 자동 수집 실행", use_container_width=True, type="primary"):
            with st.spinner("보유 종목의 공식 배당 공시 기록 수집 중..."):
                ok_c, tot_c = sync_all_official_dividends(data)
                msg = persist_portfolio_state(data)
                st.success(f"{ok_c}/{tot_c}개 종목 배당 이력 동기화 완료 ({msg})")
                st.rerun()

    div_tracking = data.get("dividend_tracking", {})
    top5_stocks = get_top5_stocks_by_weight(data, fx_rate)

    if not div_tracking:
        st.info("아직 수집된 공식 배당 기록이 없습니다. 우측 상단 **'📡 공식 배당 기록 자동 수집 실행'** 버튼을 누르면 상위 5개 종목의 배당락일·최근 배당일·1주당 배당금이 자동으로 채워집니다.")
    else:
        today_str = datetime.now().strftime("%Y-%m-%d")
        latest_summary_rows = []
        top5_histories = {}

        for s in top5_stocks:
            ticker = s.get("ticker", "")
            name = s.get("name", ticker)
            shares = float(s.get("shares", 0))
            curr = s.get("currency", "USD").upper()
            fx_mult = fx_rate if curr == "USD" else 1.0
            is_kr = curr == "KRW"

            t_info = div_tracking.get(ticker)
            if not t_info or not t_info.get("history"):
                continue

            hist = sorted(t_info["history"], key=lambda x: x["ts"])
            top5_histories[name] = {"currency": curr, "history": hist}

            past_evs = [e for e in hist if e["ex_div_date"] <= today_str]
            recent_ev = past_evs[-1] if past_evs else hist[-1]

            last_ex = recent_ev["ex_div_date"]
            last_pay = t_info.get("last_received_pay_date") or recent_ev.get("pay_date") or estimate_payment_date_from_ex(last_ex, is_kr)
            if last_pay == "-" or last_pay > today_str:
                last_pay = estimate_payment_date_from_ex(last_ex, is_kr)

            last_dps = float(recent_ev["dps"])
            dps_fmt = format_dps_value(last_dps, curr)
            est_payout_krw = round(last_dps * shares * fx_mult)
            weight_pct = (round(shares * float(s["price"]) * fx_mult) / calc["stock_total_krw"] * 100) if calc["stock_total_krw"] else 0.0

            latest_summary_rows.append({
                "종목명": name,
                "티커": ticker,
                "주식비중": f"{weight_pct:.1f}%",
                "최신 배당락일": last_ex,
                "최근 배당지급일": last_pay,
                "1주당 배당금": dps_fmt,
                "보유수량": f"{shares:g}주",
                "회차 배당금(원)": f"{est_payout_krw:,}원",
            })

        if latest_summary_rows:
            st.markdown("#### 1) 핵심 TOP 5 종목 최신 배당락일 · 최근 배당지급일 · 1주당 배당금")
            st.dataframe(pd.DataFrame(latest_summary_rows), use_container_width=True, hide_index=True)

        if top5_histories:
            st.divider()
            st.markdown("#### 2) 1주당 배당금 추이 (1년 초과: 연도별 총액 · 1년 이내: 월별) & 배당 성장 신호등")
            st.caption("각 종목별로 직전 해 대비 연간 1주당 배당 총액이 증가했으면 🔵(배당 성장), 감소했으면 🔴(배당 감소) 신호등으로 표시합니다.")

            now = datetime.now()
            cutoff_abs_month = (now.year * 12 + now.month) - 11

            yearly_dps_by_stock = {}
            for name, info in top5_histories.items():
                yr_map = {}
                for ev in info["history"]:
                    y = int(ev["year"])
                    yr_map[y] = yr_map.get(y, 0.0) + float(ev["dps"])
                yearly_dps_by_stock[name] = yr_map

            all_years = sorted({y for ym in yearly_dps_by_stock.values() for y in ym.keys()})
            completed_years = [y for y in all_years if y < now.year]
            cur_yr = now.year

            signal_row = {"기간 구분": "🚦 배당 성장 신호등 (전년 대비)"}
            for name, info in top5_histories.items():
                ym = yearly_dps_by_stock[name]
                if cur_yr in ym and (cur_yr - 1) in ym and ym[cur_yr] > ym[cur_yr - 1]:
                    base_y, prev_y = cur_yr, cur_yr - 1
                elif len(completed_years) >= 2:
                    base_y, prev_y = completed_years[-1], completed_years[-2]
                elif len(all_years) >= 2:
                    base_y, prev_y = all_years[-1], all_years[-2]
                else:
                    base_y, prev_y = None, None

                if base_y is not None and prev_y in ym and ym[prev_y] > 0:
                    diff_pct = (ym[base_y] - ym[prev_y]) / ym[prev_y] * 100
                    if diff_pct > 0.01:
                        signal_row[name] = f"🔵 성장 (+{diff_pct:.1f}%)"
                    elif diff_pct < -0.01:
                        signal_row[name] = f"🔴 감소 ({diff_pct:.1f}%)"
                    else:
                        signal_row[name] = "⚪ 유지 (0.0%)"
                else:
                    signal_row[name] = "⚪ 데이터 부족"

            table_rows = [signal_row]

            past_years = sorted({
                int(ev["year"])
                for info in top5_histories.values()
                for ev in info["history"]
                if (int(ev["year"]) * 12 + int(ev["month"])) < cutoff_abs_month
            })

            for yr in past_years:
                row_dict = {"기간 구분": f"{yr}년 (연간 총액)"}
                for name, info in top5_histories.items():
                    curr = info["currency"]
                    ym = yearly_dps_by_stock[name]
                    tot_dps = ym.get(yr, 0.0)
                    if tot_dps > 0:
                        val_str = format_dps_value(tot_dps, curr)
                        prev_tot = ym.get(yr - 1, 0.0)
                        if prev_tot > 0:
                            if tot_dps > prev_tot * 1.0001:
                                val_str = f"🔵 {val_str}"
                            elif tot_dps < prev_tot * 0.9999:
                                val_str = f"🔴 {val_str}"
                        row_dict[name] = val_str
                    else:
                        row_dict[name] = "-"
                table_rows.append(row_dict)

            recent_ym_set = sorted({
                (int(ev["year"]), int(ev["month"]))
                for info in top5_histories.values()
                for ev in info["history"]
                if (int(ev["year"]) * 12 + int(ev["month"])) >= cutoff_abs_month
            })

            for (yr, mo) in recent_ym_set:
                row_dict = {"기간 구분": f"{yr % 100:02d}/{mo:02d} (월별)"}
                for name, info in top5_histories.items():
                    curr = info["currency"]
                    m_sum = sum(
                        float(ev["dps"])
                        for ev in info["history"]
                        if int(ev["year"]) == yr and int(ev["month"]) == mo
                    )
                    row_dict[name] = format_dps_value(m_sum, curr) if m_sum > 0 else "-"
                table_rows.append(row_dict)

            df_div_trend = pd.DataFrame(table_rows)
            st.dataframe(df_div_trend, use_container_width=True, hide_index=True)

with tab_stock:
    st.subheader("기존 보유 종목 수정")
    stocks = data.get("stocks", [])
    accounts_list = get_tracked_accounts(data)

    if stocks:
        stock_labels = [f"{s['name']} ({s['ticker']}) - {float(s['shares']):g}주 | {s.get('account','')}" for s in stocks]
        sel_idx = st.selectbox("수정할 종목 선택", range(len(stocks)), format_func=lambda i: stock_labels[i])
        target = stocks[sel_idx]

        with st.form("edit_stock_form"):
            c1, c2, c3 = st.columns(3)
            new_shares = c1.number_input("보유 수량", value=float(target["shares"]), min_value=0.0, step=1.0)
            unit_lbl = "현재 단가 (USD)" if target.get("currency", "USD") == "USD" else "현재 단가 (KRW)"
            new_price = c2.number_input(unit_lbl, value=float(target["price"]), min_value=0.0, step=0.01)
            avg_lbl = "평균 매수단가 (선택사항, USD)" if target.get("currency", "USD") == "USD" else "평균 매수단가 (선택사항, KRW)"
            new_avg_price = c3.number_input(avg_lbl, value=float(target.get("avg_price") or 0.0), min_value=0.0, step=0.01)

            default_accs = [a for a in accounts_list if a in target.get("account", "")]
            if not default_accs and target.get("account") in accounts_list:
                default_accs = [target["account"]]
            sel_accs = st.multiselect("보유 계좌 (복수 선택 시 '+' 합산 저장)", options=accounts_list, default=default_accs)
            custom_acc_inline = st.text_input("또는 새 계좌 직접 입력 (선택사항)")

            col_save, col_live = st.columns(2)
            submitted = col_save.form_submit_button("💾 수정 내용 저장", use_container_width=True, type="primary")
            live_one = col_live.form_submit_button("🔄 실시간 주가 반영 후 저장", use_container_width=True)

            if submitted or live_one:
                final_price = new_price
                if live_one:
                    final_price, _ = fetch_stock_price(target["ticker"], new_price)
                chosen_accs = list(sel_accs)
                if custom_acc_inline.strip() and is_valid_account_name(custom_acc_inline):
                    register_custom_account(data, custom_acc_inline.strip())
                    chosen_accs.append(custom_acc_inline.strip())
                target["shares"] = new_shares
                target["price"] = final_price
                target["avg_price"] = new_avg_price
                if chosen_accs:
                    target["account"] = " + ".join(dict.fromkeys(chosen_accs))
                msg = persist_portfolio_state(data)
                st.success(f"{target['name']} 업데이트 완료! ({msg})")
                st.rerun()

    st.divider()
    st.subheader("신규 종목 추가")
    with st.form("add_stock_form"):
        c1, c2, c3 = st.columns(3)
        mkt_sel = c1.selectbox("시장 구분", ["USD (미국)", "KRW (코스피)", "KRW (코스닥)"])
        raw_ticker = c2.text_input("티커 또는 한국 종목명 (예: AAPL, 삼성전자, 005930)")
        custom_name = c3.text_input("표시 종목명 (비워두면 자동 설정)")

        c4, c5, c6 = st.columns(3)
        add_shares = c4.number_input("보유 수량", min_value=0.0, value=1.0, step=1.0)
        add_price = c5.number_input("현재 단가 (0 입력 시 실시간 조회)", min_value=0.0, value=0.0, step=0.01)
        add_avg_price = c6.number_input("평균 매수단가 (선택사항, 0=미입력)", min_value=0.0, value=0.0, step=0.01)

        add_accs = st.multiselect("보유 계좌 선택", options=accounts_list, default=[accounts_list[0]] if accounts_list else [])
        add_submitted = st.form_submit_button("➕ 신규 종목 등록", use_container_width=True)

        if add_submitted and raw_ticker.strip():
            if mkt_sel.startswith("USD"):
                currency, market = "USD", "US"
                ticker = raw_ticker.strip().upper()
                disp_name = custom_name.strip() or ticker
            else:
                currency, market = "KRW", "KR"
                suffix = "KQ" if "코스닥" in mkt_sel else "KS"
                ticker, resolved = resolve_kr_ticker(raw_ticker, default_suffix=suffix)
                disp_name = custom_name.strip() or resolved

            final_p = add_price
            if final_p <= 0:
                final_p, _ = fetch_stock_price(ticker, 0.0)
            acc_str = " + ".join(add_accs) if add_accs else accounts_list[0]

            existing = next((s for s in stocks if s.get("ticker", "").upper() == ticker.upper()), None)
            if existing:
                existing.update({"name": disp_name, "shares": add_shares, "price": final_p, "avg_price": add_avg_price, "account": acc_str})
            else:
                stocks.append({"ticker": ticker, "name": disp_name, "market": market, "shares": add_shares, "price": final_p, "avg_price": add_avg_price, "currency": currency, "account": acc_str})
            msg = persist_portfolio_state(data)
            st.success(f"{disp_name} ({ticker}) 등록 완료! ({msg})")
            st.rerun()

    st.divider()
    st.subheader("전량 매도 / 종목 삭제 (현금 계좌 입금 연동)")
    if stocks:
        del_idx = st.selectbox("삭제할 종목 선택", range(len(stocks)), format_func=lambda i: f"{stocks[i]['name']} ({stocks[i]['ticker']})", key="del_sel")
        add_cash_chk = st.checkbox("매도 대금을 현금성(CMA) 계좌에 더하기")
        cash_names = [c["name"] for c in data.get("cash", [])] or BASE_CASH_ACCOUNT_CHOICES
        target_cash_acc = st.selectbox("입금할 현금 계좌", cash_names)
        sell_amt_raw = st.text_input("입금할 매도 대금 (원 단위 숫자, 예: 15000000)", value="0")

        if st.button("🗑️ 선택한 종목 삭제 실행", type="secondary"):
            removed = stocks.pop(del_idx)
            if add_cash_chk:
                amt = parse_krw_amount(sell_amt_raw, small_num_is_eok=False)
                for c in data.setdefault("cash", []):
                    if c["name"] == target_cash_acc:
                        c["value_krw"] = int(c.get("value_krw", 0)) + amt
                        c["note"] = f"{removed['name']} 매도 대금 입금"
                        break
                else:
                    data["cash"].append({"name": target_cash_acc, "value_krw": amt, "note": f"{removed['name']} 매도 대금 입금"})
            msg = persist_portfolio_state(data)
            st.warning(f"{removed['name']} 삭제 완료 ({msg})")
            st.rerun()

with tab_re_cash:
    st.subheader("🏠 부동산 시세 조회 & 수정 ('17.2' 입력 시 17.2억 원 자동 환산)")
    re_list = data.setdefault("real_estate", [])
    re_names = [r["name"] for r in re_list] + ["+ 새 부동산 직접 추가"]
    sel_re_name = st.selectbox("부동산 항목 선택", re_names)

    is_new_re = sel_re_name == "+ 새 부동산 직접 추가"
    existing_re = None if is_new_re else next((r for r in re_list if r["name"] == sel_re_name), None)

    if existing_re:
        st.info(f"현재 등록 시세: **{format_eok_krw(existing_re['value_krw'])}** ({existing_re.get('note', '')})")
        if st.button("🔍 네이버 부동산 시세 자동 조회 시도"):
            fetched_v, info_str = fetch_real_estate_quote(existing_re["name"], existing_re)
            if not info_str.startswith("http"):
                st.success(f"조회 결과: {format_eok_krw(fetched_v)} — {info_str}")
                st.session_state["re_prefill"] = f"{fetched_v / 1e8:.2f}"
            else:
                st.warning(f"모바일/클라우드에서 직접 호가 확인: [네이버 부동산 검색 바로가기]({info_str})")

    with st.form("re_form"):
        re_title = st.text_input("부동산 명칭", value="" if is_new_re else existing_re["name"])
        default_re_str = st.session_state.pop("re_prefill", f"{existing_re['value_krw']/1e8:.2f}" if existing_re else "17.2")
        re_val_raw = st.text_input("시세 입력 (예: 17.2 입력 시 17.2억 원 자동 환산 / 또는 원 단위 숫자)", value=default_re_str)
        re_note = st.selectbox("메모/비고", NOTE_CHOICES, index=0)
        if st.form_submit_button("💾 부동산 시세 저장", use_container_width=True, type="primary"):
            val_krw = parse_krw_amount(re_val_raw, small_num_is_eok=True)
            if existing_re:
                existing_re["name"] = re_title.strip() or existing_re["name"]
                existing_re["value_krw"] = val_krw
                existing_re["note"] = re_note
            else:
                re_list.append({"name": re_title.strip(), "value_krw": val_krw, "note": re_note})
            msg = persist_portfolio_state(data)
            st.success(f"부동산 반영 완료: {format_eok_krw(val_krw)} ({msg})")
            st.rerun()

    st.divider()
    st.subheader("💵 현금성 자산 (CMA-RP / 예수금) 수정")
    cash_list = data.setdefault("cash", [])
    cash_names = [c["name"] for c in cash_list] + ["+ 새 현금 계좌 추가"]
    sel_cash_name = st.selectbox("현금 계좌 선택", cash_names)
    is_new_cash = sel_cash_name == "+ 새 현금 계좌 추가"
    existing_cash = None if is_new_cash else next((c for c in cash_list if c["name"] == sel_cash_name), None)

    with st.form("cash_form"):
        c_title = st.text_input("현금 계좌명", value="" if is_new_cash else existing_cash["name"])
        c_val_raw = st.text_input("잔액 입력 (원 단위 숫자 또는 '1.5억' 형식)", value=str(existing_cash["value_krw"]) if existing_cash else "0")
        c_note = st.selectbox("메모", NOTE_CHOICES, index=1)
        if st.form_submit_button("💾 현금 자산 저장", use_container_width=True):
            c_krw = parse_krw_amount(c_val_raw, small_num_is_eok=False)
            if existing_cash:
                existing_cash["name"] = c_title.strip() or existing_cash["name"]
                existing_cash["value_krw"] = c_krw
                existing_cash["note"] = c_note
            else:
                cash_list.append({"name": c_title.strip(), "value_krw": c_krw, "note": c_note})
            msg = persist_portfolio_state(data)
            st.success(f"현금 자산 반영 완료: {format_eok_krw(c_krw)} ({msg})")
            st.rerun()

with tab_acc:
    st.subheader("🏦 등록된 모든 계좌 Tracking 현황")
    all_accs = get_tracked_accounts(data)
    acc_summary_rows = []
    for acc in all_accs:
        matched = [s["name"] for s in data.get("stocks", []) if (s.get("account") or "").strip() == acc]
        acc_summary_rows.append({"계좌명": acc, "보유 종목 수": len(matched), "포함 종목": ", ".join(matched) if matched else "-"})
    st.dataframe(pd.DataFrame(acc_summary_rows), use_container_width=True, hide_index=True)

    c_a1, c_a2 = st.columns(2)
    with c_a1:
        with st.form("new_acc_form"):
            st.markdown("**새 계좌 Tracking 목록 추가**")
            new_acc_name = st.text_input("새 계좌명 (예: 삼성증권 (ISA))")
            if st.form_submit_button("➕ 계좌 추가", use_container_width=True):
                if is_valid_account_name(new_acc_name):
                    register_custom_account(data, new_acc_name.strip())
                    msg = persist_portfolio_state(data)
                    st.success(f"'{new_acc_name.strip()}' 추가 완료 ({msg})")
                    st.rerun()
                else:
                    st.error("숫자만으로는 계좌명을 등록할 수 없습니다.")

    with c_a2:
        with st.form("bulk_acc_form"):
            st.markdown("**기존 계좌명 일괄 변경/통합**")
            old_acc = st.selectbox("변경 대상 기존 계좌", all_accs)
            new_acc_target = st.text_input("변경할 새 계좌명 (예: 유안타증권 (일반/ISA/RIA) + 하나증권)")
            if st.form_submit_button("🔄 일괄 변경 적용", use_container_width=True):
                if is_valid_account_name(new_acc_target):
                    for s in data.get("stocks", []):
                        if (s.get("account") or "").strip() == old_acc:
                            s["account"] = new_acc_target.strip()
                    register_custom_account(data, new_acc_target.strip())
                    msg = persist_portfolio_state(data)
                    st.success(f"일괄 변경 완료 ({msg})")
                    st.rerun()

with tab_month:
    st.subheader("📅 월별 전체 자산 & 배당금 스냅샷 저장")
    st.write(f"현재 계산된 전체 자산 합계: **{format_eok_krw(calc['total_asset_krw'])}**")

    month_choices = [f"{y % 100:02d}/{m:02d}" for y in range(2026, 2031) for m in range(1, 13) if not (y == 2026 and m < 12)]
    cur_ym_str = f"{datetime.now().year % 100:02d}/{datetime.now().month:02d}"
    default_m_idx = month_choices.index(cur_ym_str) if cur_ym_str in month_choices else 0

    with st.form("monthly_snap_form"):
        m_sel = st.selectbox("기록할 년/월 선택", month_choices, index=default_m_idx)
        div_in = st.text_input("해당 월 배당금 합계 (원 단위 숫자, 미기록 시 비워둠)", value="")
        if st.form_submit_button("💾 현재 전체 자산 & 배당금 월별 기록 저장", use_container_width=True, type="primary"):
            div_val = parse_krw_amount(div_in, small_num_is_eok=False) if div_in.strip() else None
            history = data.setdefault("monthly_history", [])
            for h in history:
                if h.get("month") == m_sel:
                    h["total_krw"] = int(calc["total_asset_krw"])
                    if div_val is not None:
                        h["dividend_krw"] = div_val
                    break
            else:
                history.append({"month": m_sel, "total_krw": int(calc["total_asset_krw"]), "dividend_krw": div_val})
            data["monthly_history"] = compact_monthly_history(history)
            msg = persist_portfolio_state(data)
            st.success(f"{m_sel} 기록 저장 완료! ({msg})")
            st.rerun()

    if data.get("monthly_history"):
        st.subheader("누적 기록 내역 (1년 초과 과거 연도는 연말 기준 자동 압축)")
        df_hist = pd.DataFrame(data["monthly_history"])
        df_hist["전체자산"] = df_hist["total_krw"].map(lambda x: f"{int(x):,}원 ({int(x)/1e8:.2f}억)" if pd.notna(x) else "-")
        df_hist["월배당금"] = df_hist["dividend_krw"].map(lambda x: f"{int(x):,}원" if pd.notna(x) else "-")
        st.dataframe(df_hist[["month", "전체자산", "월배당금"]], use_container_width=True, hide_index=True)

    st.divider()
    st.download_button(
        label="📥 현재 portfolio_data.json 파일 백업 다운로드",
        data=json.dumps(data, ensure_ascii=False, indent=2),
        file_name="portfolio_data.json",
        mime="application/json",
        use_container_width=True,
    )
