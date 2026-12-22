import base64
import json
import os
import re
import statistics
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

# ================= 공통 차트 출력 (모바일 터치 줌 방지) =================
PLOTLY_CONFIG = {"displayModeBar": False, "scrollZoom": False, "doubleClick": False}


def show_chart(fig):
    fig.update_layout(dragmode=False, xaxis=dict(fixedrange=True), yaxis=dict(fixedrange=True))
    if "yaxis2" in fig.layout:
        fig.update_layout(yaxis2=dict(fixedrange=True))
    st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CONFIG)


LOCAL_TARGET_DIR = r"C:\자산관리"
LOCAL_DATA_FILE = os.path.join(LOCAL_TARGET_DIR, "portfolio_data.json") if os.name == "nt" else "portfolio_data.json"

DEFAULT_PORTFOLIO = {
    "meta": {
        "baseline_date": "2026-12-11",
        "baseline_month": "26/12",
        "fx_usd_krw": 1325.955,
        "notes": "위례 롯데캐슬 6403동 12층 추정 시세 17.20억 원, CMA-RP 32,528,956원, GLDM 120주 및 계좌별 상세 분리 반영",
    },
    "real_estate": [{"name": "위례 롯데캐슬 6403동 12층", "value_krw": 1720000000, "note": "추정 시세", "naver_complex_no": "107549", "area_m2": 84}],
    "cash": [{"name": "CMA-RP 계좌", "value_krw": 32528956, "note": "현금성 유동성 자산"}],
    "stocks": [
        {"ticker": "SCHD", "name": "SCHD", "market": "US", "shares": 4450, "price": 34.35, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "SCHD", "name": "SCHD", "market": "US", "shares": 4450, "price": 34.35, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 배우자)"},
        {"ticker": "DGRO", "name": "DGRO", "market": "US", "shares": 1329, "price": 78.12, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "VOO", "name": "VOO", "market": "US", "shares": 110, "price": 646.73, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "IVV", "name": "IVV", "market": "US", "shares": 38, "price": 706.65, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "VIG", "name": "VIG", "market": "US", "shares": 40, "price": 238.74, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "O", "name": "리얼티인컴 (O)", "market": "US", "shares": 179, "price": 58.6, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "ABBV", "name": "애브비 (ABBV)", "market": "US", "shares": 47, "price": 293.04, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "XOM", "name": "엑슨모빌 (XOM)", "market": "US", "shares": 57, "price": 161.01, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "PG", "name": "P&G (PG)", "market": "US", "shares": 8, "price": 173.73, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "GLDM", "name": "GLDM", "market": "US", "shares": 120, "price": 73.01, "avg_price": 0.0, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 564, "price": 78885, "avg_price": 74542.0, "currency": "KRW", "account": "유안타증권 (ISA)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 1883, "price": 78885, "avg_price": 61299.0, "currency": "KRW", "account": "유안타증권 (일반 - 본인)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 427, "price": 78885, "avg_price": 117332.0, "currency": "KRW", "account": "유안타증권 (RIA)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 9, "price": 78885, "avg_price": 75578.0, "currency": "KRW", "account": "하나증권 (일반)"},
        {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 174, "price": 1165000, "avg_price": 297310.34, "currency": "KRW", "account": "하나증권 (일반)"},
        {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 9, "price": 1165000, "avg_price": 26463.33, "currency": "KRW", "account": "한국투자증권 (일반)"},
        {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 52, "price": 1165000, "avg_price": 0.0, "is_free_grant": True, "currency": "KRW", "account": "한국증권금융 (우리사주)"},
        {"ticker": "082740.KS", "name": "한화엔진", "market": "KR", "shares": 1, "price": 26750, "avg_price": 0.0, "currency": "KRW", "account": "하나증권 (일반)"},
        {"ticker": "003470.KS", "name": "유안타증권", "market": "KR", "shares": 2, "price": 4095, "avg_price": 0.0, "currency": "KRW", "account": "하나증권 (일반)"},
    ],
    "monthly_history": [{"month": "26/12", "total_krw": 2997187501, "dividend_krw": None}],
    "dividend_tracking": {},
    "target_weights": {},
}

KR_STOCK_PRESETS = {
    "KODEX 200": ("069500.KS", "KODEX 200"), "069500": ("069500.KS", "KODEX 200"),
    "SK하이닉스": ("000660.KS", "SK하이닉스"), "SK하이닉스우": ("000665.KS", "SK하이닉스우"), "000660": ("000660.KS", "SK하이닉스"),
    "삼성전자": ("005930.KS", "삼성전자"), "005930": ("005930.KS", "삼성전자"), "삼성전자우": ("005935.KS", "삼성전자우"), "005935": ("005935.KS", "삼성전자우"),
    "한화엔진": ("082740.KS", "한화엔진"), "082740": ("082740.KS", "한화엔진"), "유안타증권": ("003470.KS", "유안타증권"), "003470": ("003470.KS", "유안타증권"),
    "TIGER 미국S&P500": ("360750.KS", "TIGER 미국S&P500"), "360750": ("360750.KS", "TIGER 미국S&P500"),
    "TIGER 미국배당다우존스": ("458730.KS", "TIGER 미국배당다우존스"), "458730": ("458730.KS", "TIGER 미국배당다우존스"),
    "ACE KRX금현물": ("411060.KS", "ACE KRX금현물"), "411060": ("411060.KS", "ACE KRX금현물"),
}

BASE_ACCOUNT_CHOICES = [
    "유안타증권 (일반 - 본인)", "유안타증권 (일반 - 배우자)", "유안타증권 (ISA)", "유안타증권 (RIA)",
    "하나증권 (일반)", "한국투자증권 (일반)", "한국증권금융 (우리사주)",
    "삼성증권 (일반)", "삼성증권 (ISA)", "미래에셋 (연금저축)", "한국투자 (IRP)",
]
BASE_CASH_ACCOUNT_CHOICES = ["CMA-RP 계좌", "종합매매 예수금"]
REAL_ESTATE_PRESETS = {"위례 롯데캐슬 6403동 12층": {"search_keyword": "위례롯데캐슬", "naver_complex_no": "107549", "area_m2": 84}}
NOTE_CHOICES = ["추정 시세", "현금성 유동성 자산", "매도 대금 반영", "추가 입금", "배당금 입금", "실거래가/호가 조회 반영"]


# ================= 유틸리티 함수 =================
def parse_krw_amount(raw_text: str, small_num_is_eok: bool = False) -> int:
    s = str(raw_text or "").strip().replace(",", "").replace(" ", "")
    if not s:
        raise ValueError("금액이 입력되지 않았습니다.")
    if "억" in s or "만" in s:
        total = 0.0
        m_eok = re.search(r"([0-9]+(?:\.[0-9]+)?)억", s)
        m_man = re.search(r"([0-9]+(?:\.[0-9]+)?)만", s)
        if m_eok:
            total += float(m_eok.group(1)) * 1e8
        if m_man:
            total += float(m_man.group(1)) * 1e4
        if total > 0:
            return round(total)
    val = float(re.sub(r"원$", "", s))
    return round(val * 1e8) if (small_num_is_eok and 0 < val < 1000) else round(val)


def format_eok_krw(val_krw: int) -> str:
    val = int(val_krw)
    return f"{val:,}원 (약 {val / 1e8:.2f}억 원)" if val >= 1e8 else f"{val:,}원"


def is_valid_account_name(name: str) -> bool:
    clean = (name or "").strip()
    return bool(clean) and not clean.isdigit()


def sanitize_portfolio_accounts(data: dict) -> dict:
    for s in data.get("stocks", []):
        acc = (s.get("account") or "").strip()
        if acc.isdigit():
            s["account"] = "미지정 계좌"
        s.setdefault("avg_price", float(s.get("avg_cost", 0) or 0))
    data["custom_accounts"] = [c.strip() for c in data.get("custom_accounts", []) if is_valid_account_name(c)]
    for k in ("dividend_tracking", "target_weights"):
        if not isinstance(data.get(k), dict):
            data[k] = {}
    return data


def get_tracked_accounts(data: dict) -> list:
    ordered = []
    for src in (
        [s.get("account", "") for s in data.get("stocks", [])],
        data.get("custom_accounts", []),
        BASE_ACCOUNT_CHOICES,
    ):
        for acc in src:
            c = (acc or "").strip()
            if is_valid_account_name(c) and c != "미지정 계좌" and c not in ordered:
                ordered.append(c)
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
    for key, val in KR_STOCK_PRESETS.items():
        if key.upper() == upper:
            return val
    if upper.endswith((".KS", ".KQ")):
        return upper, raw
    if raw.isdigit() and len(raw) == 6:
        return f"{raw}.{'KQ' if default_suffix == 'KQ' else 'KS'}", raw
    return upper, raw


def parse_month_key(m_str: str) -> tuple:
    s = str(m_str or "").strip()
    sep = "/" if "/" in s else ("-" if "-" in s else None)
    if not sep:
        return None
    parts = s.split(sep)
    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
        y, m = int(parts[0]), int(parts[1])
        y = 2000 + y if y < 100 else y
        if 1 <= m <= 12:
            return y, m
    return None


def compact_monthly_history(history_list: list) -> list:
    if not history_list:
        return []
    parsed_map = {}
    for h in history_list:
        ym = parse_month_key(h.get("month", ""))
        if ym:
            parsed_map[ym] = {"month": f"{ym[0] % 100:02d}/{ym[1]:02d}", "total_krw": h.get("total_krw"), "dividend_krw": h.get("dividend_krw")}
    if not parsed_map:
        return history_list
    keys = sorted(parsed_map.keys())
    now = datetime.now()
    latest_y, latest_m = max(keys[-1], (now.year, now.month))
    cutoff = latest_y * 12 + latest_m - 11
    recent, older = [], {}
    for ym in keys:
        if ym[0] * 12 + ym[1] >= cutoff:
            recent.append(parsed_map[ym])
        else:
            older[ym[0]] = parsed_map[ym]
    return [older[y] for y in sorted(older)] + recent


def build_asset_trend_series(history_list: list) -> tuple:
    compacted = compact_monthly_history(history_list)
    parsed = [(parse_month_key(h.get("month", "")), float(h["total_krw"]) / 1e8) for h in compacted if parse_month_key(h.get("month", "")) and h.get("total_krw") is not None]
    if not parsed:
        return [], [], []
    now = datetime.now()
    latest_y, latest_m = max(parsed[-1][0], (now.year, now.month))
    cutoff = latest_y * 12 + latest_m - 11
    xs = [f"{yr}년" if (yr * 12 + mo) < cutoff else f"{yr % 100:02d}/{mo:02d}" for (yr, mo), _ in parsed]
    ys = [v for _, v in parsed]
    return xs, ys, [f"{v:.2f}억" for v in ys]


# ================= GitHub / 로컬 상태 저장 =================
def get_github_config() -> dict:
    try:
        if "github" in st.secrets:
            cfg = st.secrets["github"]
            if cfg.get("token") and cfg.get("repo"):
                return {"token": cfg["token"], "repo": cfg["repo"], "path": cfg.get("path", "portfolio_data.json"), "branch": cfg.get("branch", "main")}
    except Exception:
        pass
    token, repo = os.environ.get("GITHUB_TOKEN", "").strip(), os.environ.get("GITHUB_REPO", "").strip()
    if token and repo:
        return {"token": token, "repo": repo, "path": os.environ.get("GITHUB_PATH", "portfolio_data.json"), "branch": os.environ.get("GITHUB_BRANCH", "main")}
    return {}


def _gh_request(url: str, token: str, method: str = "GET", body: bytes = None) -> dict:
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "AssetTrackerApp"}
    if method == "GET":
        headers["Cache-Control"] = "no-cache"
    else:
        headers["Content-Type"] = "application/json"
    with urlopen(Request(url, data=body, method=method, headers=headers), timeout=8) as resp:
        return json.loads(resp.read().decode("utf-8"))


def github_get_latest_sha(cfg: dict) -> str:
    try:
        url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}?ref={cfg['branch']}&_t={int(time.time()*1000)}"
        return _gh_request(url, cfg["token"]).get("sha", "")
    except Exception:
        return ""


def github_load_data(cfg: dict) -> tuple:
    try:
        url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}?ref={cfg['branch']}&_t={int(time.time()*1000)}"
        p = _gh_request(url, cfg["token"])
        data = sanitize_portfolio_accounts(json.loads(base64.b64decode(p.get("content", "")).decode("utf-8")))
        return data, p.get("sha", ""), "GitHub 클라우드 동기화 완료"
    except Exception as e:
        return None, "", f"GitHub 불러오기 실패 ({e})"


def github_save_data(cfg: dict, data: dict, sha: str = "", max_retries: int = 3) -> tuple:
    api_url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}"
    sanitize_portfolio_accounts(data)
    if "monthly_history" in data:
        data["monthly_history"] = compact_monthly_history(data["monthly_history"])
    content_b64 = base64.b64encode(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")
    latest_sha, last_err = github_get_latest_sha(cfg) or sha, ""
    for attempt in range(max_retries):
        if attempt > 0:
            time.sleep(0.4 * attempt)
            latest_sha = github_get_latest_sha(cfg)
        body = {"message": f"Update portfolio ({datetime.now().strftime('%Y-%m-%d %H:%M')})", "content": content_b64, "branch": cfg["branch"]}
        if latest_sha:
            body["sha"] = latest_sha
        try:
            res = _gh_request(api_url, cfg["token"], "PUT", json.dumps(body).encode("utf-8"))
            return True, res.get("content", {}).get("sha", latest_sha), "PC·모바일 클라우드 저장 완료"
        except HTTPError as e:
            last_err = f"HTTP {e.code}: {e.reason}"
            if e.code in (409, 422):
                continue
            return False, latest_sha, f"GitHub 저장 오류: {last_err}"
        except Exception as e:
            return False, latest_sha, f"GitHub 저장 오류: {e}"
    return False, latest_sha, f"GitHub 저장 오류 (재시도 초과): {last_err}"


def load_portfolio_state() -> None:
    if "portfolio_data" in st.session_state:
        return
    gh_cfg = get_github_config()
    if gh_cfg:
        data, sha, msg = github_load_data(gh_cfg)
        if data is not None:
            st.session_state.update({"portfolio_data": data, "github_sha": sha, "sync_status": msg})
            return
    if os.path.exists(LOCAL_DATA_FILE):
        with open(LOCAL_DATA_FILE, "r", encoding="utf-8") as f:
            st.session_state.update({"portfolio_data": sanitize_portfolio_accounts(json.load(f)), "github_sha": "", "sync_status": f"로컬 로드 ({LOCAL_DATA_FILE})"})
        return
    st.session_state.update({"portfolio_data": sanitize_portfolio_accounts(json.loads(json.dumps(DEFAULT_PORTFOLIO))), "github_sha": "", "sync_status": "기본 포트폴리오 로드됨"})


def persist_portfolio_state(data: dict) -> str:
    sanitize_portfolio_accounts(data)
    if "monthly_history" in data:
        data["monthly_history"] = compact_monthly_history(data["monthly_history"])
    st.session_state["portfolio_data"] = data
    msgs = []
    try:
        parent = os.path.dirname(LOCAL_DATA_FILE)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(LOCAL_DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        msgs.append("로컬 JSON 저장됨")
    except Exception:
        pass
    gh_cfg = get_github_config()
    if gh_cfg:
        ok, new_sha, gh_msg = github_save_data(gh_cfg, data, st.session_state.get("github_sha", ""))
        if ok:
            st.session_state["github_sha"] = new_sha
        msgs.append(gh_msg)
    status = " | ".join(msgs) if msgs else "세션 반영 완료"
    st.session_state["sync_status"] = status
    return status


# ================= 시세 / 환율 / 배당 조회 =================
def fetch_latest_fx_usd_krw(fallback_fx: float) -> tuple:
    for url, src in (
        ("https://query1.finance.yahoo.com/v8/finance/chart/KRW=X?range=1d&interval=1m", "Yahoo Finance 실시간"),
        ("https://open.er-api.com/v6/latest/USD", "ExchangeRate-API 실시간"),
    ):
        try:
            with urlopen(url, timeout=4) as resp:
                p = json.loads(resp.read().decode("utf-8"))
                price = p["chart"]["result"][0]["meta"].get("regularMarketPrice") if "chart" in p else p.get("rates", {}).get("KRW")
                if price:
                    return float(price), src
        except (URLError, TimeoutError, ValueError, KeyError, Exception):
            continue
    return float(fallback_fx), "저장된 기준 환율"


def fetch_stock_price(ticker: str, fallback_price: float) -> tuple:
    try:
        with urlopen(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?range=1d&interval=1m", timeout=4) as resp:
            price = json.loads(resp.read().decode("utf-8"))["chart"]["result"][0]["meta"].get("regularMarketPrice")
            if price:
                return float(price), "실시간 조회"
    except Exception:
        pass
    return float(fallback_price), "저장 단가"


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_ticker_period_returns(ticker: str) -> dict:
    try:
        req = Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?range=1y&interval=1d", headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urlopen(req, timeout=5) as resp:
            r0 = json.loads(resp.read().decode("utf-8")).get("chart", {}).get("result", [{}])[0]
            pts = [(datetime.fromtimestamp(ts, tz=timezone.utc), float(c)) for ts, c in zip(r0.get("timestamp", []), r0.get("indicators", {}).get("quote", [{}])[0].get("close", [])) if c is not None and float(c) > 0]
            if len(pts) < 2:
                return {}
            latest_dt, latest_p = pts[-1]
            p_1m = next((p for dt, p in pts if dt >= latest_dt - timedelta(days=30)), pts[0][1])
            p_3m = next((p for dt, p in pts if dt >= latest_dt - timedelta(days=90)), pts[0][1])
            p_ytd = next((p for dt, p in pts if dt.year == latest_dt.year), pts[0][1])
            p_1y = pts[0][1]
            return {"1M": (latest_p - p_1m) / p_1m * 100, "3M": (latest_p - p_3m) / p_3m * 100, "YTD": (latest_p - p_ytd) / p_ytd * 100, "1Y": (latest_p - p_1y) / p_1y * 100}
    except Exception:
        return {}


def compute_benchmark_and_portfolio_returns(data: dict, fx_rate: float) -> dict:
    w_sums, w_tots = {"1M": 0.0, "3M": 0.0, "YTD": 0.0, "1Y": 0.0}, {"1M": 0.0, "3M": 0.0, "YTD": 0.0, "1Y": 0.0}
    cost_rows, tot_cost, tot_eval = [], 0, 0
    for s in data.get("stocks", []):
        tk, sh, pr, avg_p = (s.get("ticker") or "").strip(), float(s.get("shares", 0)), float(s.get("price", 0)), float(s.get("avg_price", 0) or 0)
        curr = s.get("currency", "USD").upper()
        fx_m = fx_rate if curr == "USD" else 1.0
        eval_krw = round(sh * pr * fx_m)
        if eval_krw > 0 and tk:
            rets = fetch_ticker_period_returns(tk)
            for k in w_sums:
                if k in rets:
                    w_sums[k] += rets[k] * eval_krw
                    w_tots[k] += eval_krw
        if (avg_p > 0 or s.get("is_free_grant")) and sh > 0:
            c_krw = round(sh * avg_p * fx_m)
            tot_cost += c_krw
            tot_eval += eval_krw
            cost_rows.append({
                "종목명": f"{s.get('name', tk)} [{s.get('account', '')}]",
                "매입단가": f"${avg_p:,.2f}" if curr == "USD" else f"{avg_p:,.0f}원",
                "현재단가": f"${pr:,.2f}" if curr == "USD" else f"{pr:,.0f}원",
                "수익률": f"{(pr - avg_p) / avg_p * 100:+.1f}%" if avg_p > 0 else "무상출연",
                "평가손익(원)": f"{eval_krw - c_krw:+,}원",
            })
    return {
        "port_rets": {k: (w_sums[k] / w_tots[k]) if w_tots[k] > 0 else None for k in w_sums},
        "sp500_rets": fetch_ticker_period_returns("^GSPC"),
        "kospi_rets": fetch_ticker_period_returns("^KS11"),
        "cost_stock_rows": cost_rows,
        "actual_total_pnl": tot_eval - tot_cost,
        "actual_total_pct": ((tot_eval - tot_cost) / tot_cost * 100) if tot_cost > 0 else 0.0,
    }


def analyze_portfolio_pros_cons(calc: dict) -> tuple:
    strengths, weaknesses = [], []
    tot, st_tot = calc["total_asset_krw"] or 1, calc["stock_total_krw"] or 1
    re_pct, cash_pct, us_pct = calc["re_total_krw"] / tot * 100, calc["cash_total_krw"] / tot * 100, calc["us_total_krw"] / st_tot * 100

    agg = {}
    for r in calc["stock_rows"]:
        e = agg.setdefault(r["티커"], {"종목명": r["종목명"], "티커": r["티커"], "원화환산액": 0})
        e["원화환산액"] += r["원화환산액"]
    agg_rows = sorted(agg.values(), key=lambda x: x["원화환산액"], reverse=True)
    for ar in agg_rows:
        ar["비중(%)"] = round(ar["원화환산액"] / st_tot * 100, 1)

    div_pct = sum(r["원화환산액"] for r in agg_rows if r["티커"].upper() in {"SCHD", "DGRO", "VIG", "O", "ABBV", "XOM", "PG", "458730.KS"}) / st_tot * 100
    idx_pct = sum(r["원화환산액"] for r in agg_rows if r["티커"].upper() in {"VOO", "IVV", "069500.KS", "360750.KS"}) / st_tot * 100
    gold_pct = sum(r["원화환산액"] for r in agg_rows if "GLDM" in r["티커"].upper() or "411060" in r["티커"]) / st_tot * 100

    if div_pct >= 30:
        strengths.append(f"**안정적 배당성장 현금흐름:** 주식 내 배당주·배당 ETF 비중이 **{div_pct:.1f}%**로 하락장 방어력과 꾸준한 현금 인컴이 우수합니다.")
    if idx_pct >= 15:
        strengths.append(f"**대표 지수 코어 확보:** S&P 500 및 KOSPI 200 지수 추종 비중이 **{idx_pct:.1f}%**로 장기 시장 수익률 추종 기반이 탄탄합니다.")
    if 45 <= us_pct <= 75:
        strengths.append(f"**균형 잡힌 한·미 통화 분산:** 미국 주식({us_pct:.1f}%)과 국내 주식({100 - us_pct:.1f}%)이 균형을 이루어 환율 변동 리스크를 완충합니다.")
    if gold_pct > 0 or calc["cash_total_krw"] > 0:
        strengths.append(f"**안전판(현금·금) 확보:** CMA 현금({calc['cash_total_krw']/1e4:,.0f}만 원)과 금 ETF(GLDM)를 함께 보유해 급락 시 추가 매수 여력을 갖추고 있습니다.")

    if len(agg_rows) >= 2 and (agg_rows[0]["비중(%)"] + agg_rows[1]["비중(%)"]) >= 45:
        weaknesses.append(f"**상위 2개 종목 집중도 높음:** {agg_rows[0]['종목명']}({agg_rows[0]['비중(%)']}%)과 {agg_rows[1]['종목명']}({agg_rows[1]['비중(%)']}%) 합산 비중이 **{agg_rows[0]['비중(%)']+agg_rows[1]['비중(%)']:.1f}%**로 업황 변동에 민감합니다.")
    elif agg_rows and agg_rows[0]["비중(%)"] >= 28:
        weaknesses.append(f"**단일 종목 편중 주의:** {agg_rows[0]['종목명']} 비중이 **{agg_rows[0]['비중(%)']}%**로 높아 주기적 리밸런싱 점검이 필요합니다.")
    if re_pct >= 55:
        weaknesses.append(f"**부동산 자산 편중 ({re_pct:.1f}%):** 전체 순자산 중 부동산 비중이 절반을 넘어 유동화 속도가 제한적입니다.")
    if cash_pct < 3.0:
        weaknesses.append(f"**현금성 유동성 비중 낮음 ({cash_pct:.1f}%):** 대규모 조정장 대응 여력이 다소 타이트합니다.")

    return strengths or ["**다계좌 절세 구조화:** 일반·ISA·RIA 및 부부 증여 계좌로 자산을 분산해 세후 수익률 구조를 갖추었습니다."], weaknesses or ["**목표 비중 정기 점검 권장:** 현재 자산 배분이 안정적입니다."]


def estimate_payment_date_from_ex(ex_date_str: str, is_kr: bool) -> str:
    try:
        pay_dt = datetime.strptime(ex_date_str[:10], "%Y-%m-%d") + timedelta(days=30 if is_kr else 10)
        if pay_dt.weekday() >= 5:
            pay_dt += timedelta(days=7 - pay_dt.weekday())
        return pay_dt.strftime("%Y-%m-%d")
    except Exception:
        return "-"


def classify_dividend_events(events_list: list) -> list:
    if not events_list:
        return []
    evs = sorted(events_list, key=lambda x: x.get("ts", 0))
    n = len(evs)
    m_counts = {}
    for e in evs:
        m = int(e.get("month", 0))
        if 1 <= m <= 12:
            m_counts[m] = m_counts.get(m, 0) + 1
    reg_months = {m for m, cnt in m_counts.items() if cnt >= 2}

    ym_groups = {}
    for idx, e in enumerate(evs):
        ym_groups.setdefault((int(e.get("year", 0)), int(e.get("month", 0))), []).append(idx)
    dup_spc = set()
    all_dps = [float(e.get("dps", 0)) for e in evs if float(e.get("dps", 0)) > 0]
    ref_med = statistics.median(all_dps) if all_dps else 0.0
    for idxs in ym_groups.values():
        if len(idxs) > 1:
            best = min(idxs, key=lambda i: abs(float(evs[i].get("dps", 0)) - ref_med))
            dup_spc.update(i for i in idxs if i != best)

    out = []
    for idx, e in enumerate(evs):
        ec, dps, mo = dict(e), float(e.get("dps", 0)), int(e.get("month", 0))
        nb = [float(evs[j].get("dps", 0)) for j in range(max(0, idx - 4), min(n, idx + 3)) if j != idx and j not in dup_spc and float(evs[j].get("dps", 0)) > 0]
        med = statistics.median(nb) if nb else dps
        is_spc, reason = False, "정규 주기 배당"
        if idx in dup_spc:
            is_spc, reason = True, "동일 월 추가 특별배당"
        elif med > 0 and dps >= med * 1.60:
            is_spc, reason = True, f"평상시 대비 +{((dps / med) - 1) * 100:.0f}% 급등(특별배당)"
        elif len(reg_months) >= 2 and mo not in reg_months and n >= 4:
            is_spc, reason = True, f"비정기 월({mo}월) 수시/특별배당"
        ec["div_type"], ec["div_reason"] = ("특별" if is_spc else "정기"), reason
        out.append(ec)
    return out


def fetch_official_dividend_history(ticker: str) -> dict:
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    is_kr = ticker.upper().endswith((".KS", ".KQ"))
    evs, up_ex, off_pay = [], "", ""
    try:
        with urlopen(Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}?range=6y&interval=1mo&events=div", headers=headers), timeout=6) as resp:
            div_dict = json.loads(resp.read().decode("utf-8")).get("chart", {}).get("result", [{}])[0].get("events", {}).get("dividends", {})
            for ts_str, info in div_dict.items():
                amt = float(info.get("amount", 0))
                if amt <= 0:
                    continue
                ts = int(info.get("date", ts_str))
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)
                ex_s = dt.strftime("%Y-%m-%d")
                evs.append({"ts": ts, "year": dt.year, "month": dt.month, "quarter": f"{dt.year}-Q{(dt.month-1)//3+1}", "ex_div_date": ex_s, "pay_date": estimate_payment_date_from_ex(ex_s, is_kr), "dps": round(amt, 6)})
    except Exception:
        pass
    try:
        with urlopen(Request(f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{quote(ticker)}?modules=calendarEvents,summaryDetail", headers=headers), timeout=5) as resp:
            cal = json.loads(resp.read().decode("utf-8")).get("quoteSummary", {}).get("result", [{}])[0].get("calendarEvents", {})
            up_ex = str(cal.get("exDividendDate", {}).get("fmt") or "")[:10]
            off_pay = str(cal.get("dividendDate", {}).get("fmt") or "")[:10]
    except Exception:
        pass

    evs = classify_dividend_events(evs)
    if evs and off_pay:
        matched = False
        for ev in evs:
            if up_ex and ev["ex_div_date"] == up_ex:
                ev["pay_date"], matched = off_pay, True
        if not matched:
            evs[-1]["pay_date"] = off_pay

    today = datetime.now().strftime("%Y-%m-%d")
    last_pay, last_ex, last_dps = (off_pay if off_pay and off_pay <= today else "-"), "-", None
    for ev in reversed(evs):
        p_dt = ev.get("pay_date", "-")
        if p_dt != "-" and p_dt <= today:
            if last_pay == "-" or p_dt >= last_pay:
                last_pay = p_dt
            last_ex, last_dps = ev["ex_div_date"], ev["dps"]
            break
    if last_pay == "-" and evs:
        t_ev = ([e for e in evs if e["ex_div_date"] <= today] or evs)[-1]
        last_ex, last_pay, last_dps = t_ev["ex_div_date"], t_ev["pay_date"], t_ev["dps"]

    return {"ticker": ticker, "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "upcoming_ex_date": up_ex, "upcoming_pay_date": off_pay, "last_received_ex_date": last_ex, "last_received_pay_date": last_pay, "last_received_dps": last_dps, "history": evs}


def sync_all_official_dividends(data: dict) -> tuple:
    tracking, seen, ok = data.setdefault("dividend_tracking", {}), set(), 0
    for s in data.get("stocks", []):
        tk = (s.get("ticker") or "").strip()
        if not tk or tk in seen:
            continue
        seen.add(tk)
        res = fetch_official_dividend_history(tk)
        if res.get("history") or res.get("upcoming_ex_date"):
            res.update({"name": s.get("name", tk), "currency": s.get("currency", "USD")})
            tracking[tk] = res
            ok += 1
    return ok, len(seen)


def fetch_real_estate_quote(name: str, existing_item: dict = None) -> tuple:
    preset = REAL_ESTATE_PRESETS.get(name, {})
    cno = (existing_item or {}).get("naver_complex_no") or preset.get("naver_complex_no", "")
    area = (existing_item or {}).get("area_m2") or preset.get("area_m2", 84)
    fallback = int((existing_item or {}).get("value_krw", 0))
    if cno:
        try:
            url = f"https://m.land.naver.com/complex/getComplexArticleList?hscpNo={cno}&tradTpCd=A1&order=date_&showR0=N&page=1"
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://m.land.naver.com/"}), timeout=5) as resp:
                arts = json.loads(resp.read().decode("utf-8", errors="ignore")).get("result", {}).get("list", [])
                def _parse_p(txt):
                    cl = (txt or "").replace(",", "").replace(" ", "")
                    m_e, m_m = re.search(r"(\d+)억", cl), re.search(r"(\d+)", cl.split("억")[-1] if "억" in cl else cl)
                    return (int(m_e.group(1)) * 10**8 if m_e else 0) + (int(m_m.group(1)) * 10**4 if m_m else 0)
                prices = sorted([p for a in arts if (not area or not float(a.get("spc2") or a.get("spc1") or 0) or abs(float(a.get("spc2") or a.get("spc1") or 0) - float(area)) <= 15) and (p := _parse_p(a.get("prcInfo", ""))) >= 10**8])
                if not prices:
                    prices = sorted([p for a in arts if (p := _parse_p(a.get("prcInfo", ""))) >= 10**8])
                if prices:
                    return prices[len(prices) // 2], f"네이버 부동산 매물 {len(prices)}건 중앙값 ({prices[0]/1e8:.2f}억~{prices[-1]/1e8:.2f}억)"
        except Exception:
            pass
    kw = preset.get("search_keyword") or re.sub(r"\d+동.*$", "", name).strip()
    return fallback, f"https://new.land.naver.com/search?sk={quote(kw)}"


def calculate_portfolio(data: dict, fx_rate: float) -> dict:
    stock_rows, acc_sum, us_usd, us_krw, kr_krw = [], {}, 0.0, 0, 0
    for item in data.get("stocks", []):
        sh, pr, avg_p = float(item["shares"]), float(item["price"]), float(item.get("avg_price", 0) or 0)
        is_fg, is_usd = bool(item.get("is_free_grant")), item.get("currency", "USD").upper() == "USD"
        if is_usd:
            krw_val, cost_krw = round(sh * pr * fx_rate), round(sh * avg_p * fx_rate)
            us_usd += sh * pr
            us_krw += krw_val
            p_txt, c_txt = f"${pr:,.2f}", (f"${avg_p:,.2f}" if avg_p > 0 else "-")
        else:
            krw_val, cost_krw = round(sh * pr), round(sh * avg_p)
            kr_krw += krw_val
            p_txt, c_txt = f"{pr:,.0f}원", ("0원 (무상출연)" if is_fg else (f"{avg_p:,.0f}원" if avg_p > 0 else "-"))
        pnl_txt = f"{krw_val - cost_krw:+,}원" if (avg_p > 0 or is_fg) else "-"
        ret_txt = f"{(pr - avg_p) / avg_p * 100:+.1f}%" if avg_p > 0 else ("무상출연" if is_fg else "-")
        acc = (item.get("account") or "미지정 계좌").strip()
        e = acc_sum.setdefault(acc, {"계좌명": acc, "평가금액": 0, "종목수": 0, "보유종목": []})
        e["평가금액"] += krw_val
        e["종목수"] += 1
        e["보유종목"].append(f"{item.get('name', item.get('ticker', ''))}({sh:g}주)")
        stock_rows.append({"종목명": item.get("name", ""), "티커": item.get("ticker", ""), "시장": "미국" if is_usd else "국내", "보유계좌": acc, "보유수량": sh, "매입단가": c_txt, "현재단가": p_txt, "수익률": ret_txt, "평가손익": pnl_txt, "원화환산액": krw_val})

    st_tot = us_krw + kr_krw
    for r in stock_rows:
        r["비중(%)"] = round(r["원화환산액"] / st_tot * 100, 1) if st_tot else 0.0
    acc_rows = sorted(acc_sum.values(), key=lambda x: x["평가금액"], reverse=True)
    for ar in acc_rows:
        ar["비중(%)"] = round(ar["평가금액"] / st_tot * 100, 1) if st_tot else 0.0
        ar["보유종목"] = ", ".join(ar["보유종목"])
    re_tot = sum(int(x.get("value_krw", 0)) for x in data.get("real_estate", []))
    cash_tot = sum(int(x.get("value_krw", 0)) for x in data.get("cash", []))
    return {"fx_rate": fx_rate, "stock_rows": stock_rows, "account_rows": acc_rows, "us_total_usd": us_usd, "us_total_krw": us_krw, "kr_total_krw": kr_krw, "stock_total_krw": st_tot, "re_total_krw": re_tot, "cash_total_krw": cash_tot, "total_asset_krw": re_tot + st_tot + cash_tot}


def get_top5_stocks_by_weight(data: dict, fx_rate: float) -> list:
    grp = {}
    for s in data.get("stocks", []):
        tk = (s.get("ticker") or "").strip()
        if not tk:
            continue
        sh, pr, curr = float(s.get("shares", 0)), float(s.get("price", 0)), s.get("currency", "USD").upper()
        kv = round(sh * pr * (fx_rate if curr == "USD" else 1.0))
        if tk not in grp:
            grp[tk] = {"ticker": tk, "name": s.get("name", tk), "currency": curr, "shares": sh, "price": pr, "total_krw": kv}
        else:
            grp[tk]["shares"] += sh
            grp[tk]["total_krw"] += kv
    return sorted(grp.values(), key=lambda x: x["total_krw"], reverse=True)[:5]


def format_dps_value(val: float, currency: str) -> str:
    return "-" if (val is None or val <= 0) else (f"${val:,.4f}" if currency.upper() == "USD" else f"{val:,.0f}원")


def get_ttm_dps_breakdown(data: dict) -> dict:
    now = datetime.now()
    cutoff = now.year * 12 + now.month - 11
    res = {}
    for tk, info in data.get("dividend_tracking", {}).items():
        hist = classify_dividend_events(info.get("history", []))
        evs = [e for e in hist if int(e.get("year", 0)) * 12 + int(e.get("month", 0)) >= cutoff] or [e for e in hist if int(e.get("year", 0)) == now.year - 1]
        reg = sum(float(e.get("dps", 0)) for e in evs if e.get("div_type") != "특별")
        spc = sum(float(e.get("dps", 0)) for e in evs if e.get("div_type") == "특별")
        res[tk] = {"total": reg + spc, "regular": reg, "special": spc}
    return res


def get_ttm_dps_map(data: dict, regular_only: bool = False) -> dict:
    k = "regular" if regular_only else "total"
    return {tk: v[k] for tk, v in get_ttm_dps_breakdown(data).items()}


def compute_current_after_tax_dividend_krw(data: dict, fx_rate: float, isa_limit: int = 2_000_000, regular_only: bool = False) -> tuple:
    if not data.get("dividend_tracking") or not data.get("stocks"):
        return 0, 0
    dps_map, acc_g = get_ttm_dps_map(data, regular_only=regular_only), {}
    for s in data["stocks"]:
        tk, sh = (s.get("ticker") or "").strip(), float(s.get("shares", 0))
        g = round(sh * dps_map.get(tk, 0.0) * (fx_rate if s.get("currency", "USD").upper() == "USD" else 1.0))
        acc = (s.get("account") or "미지정 계좌").strip()
        acc_g[acc] = acc_g.get(acc, 0) + g
    tot_g, tot_n = 0, 0
    for acc, g in acc_g.items():
        tot_g += g
        u = acc.upper()
        tax = 0 if any(k in u for k in ("연금", "IRP", "RIA", "DC", "DB")) else (round(max(0, g - isa_limit) * 0.099) if "ISA" in u else round(g * 0.154))
        tot_n += (g - tax)
    return tot_g, tot_n


def compute_weighted_dividend_growth_rate(data: dict, fx_rate: float) -> tuple:
    dt_map, stocks = data.get("dividend_tracking", {}), data.get("stocks", [])
    if not dt_map or not stocks:
        return 7.0, []
    vals, names = {}, {}
    for s in stocks:
        tk = (s.get("ticker") or "").strip()
        if tk:
            kv = round(float(s.get("shares", 0)) * float(s.get("price", 0)) * (fx_rate if s.get("currency", "USD").upper() == "USD" else 1.0))
            vals[tk] = vals.get(tk, 0) + kv
            names[tk] = s.get("name", tk)
    cur_y, w_sum, w_tot, rows = datetime.now().year, 0.0, 0, []
    for tk, ev_krw in sorted(vals.items(), key=lambda x: x[1], reverse=True):
        if ev_krw <= 0 or tk not in dt_map:
            continue
        yr_tot = {}
        for ev in classify_dividend_events(dt_map[tk].get("history", [])):
            y = int(ev.get("year", 0))
            if 0 < y < cur_y and ev.get("div_type") != "특별":
                yr_tot[y] = yr_tot.get(y, 0.0) + float(ev.get("dps", 0))
        vy = sorted([y for y, a in yr_tot.items() if a > 0])
        if len(vy) < 2:
            continue
        cagr = ((yr_tot[vy[-1]] / yr_tot[vy[0]]) ** (1.0 / (vy[-1] - vy[0])) - 1.0) * 100.0
        w_sum += max(-10.0, min(25.0, cagr)) * ev_krw
        w_tot += ev_krw
        rows.append({"종목명": names[tk], "티커": tk, "산출기간(정기배당 기준)": f"{vy[0]}~{vy[-1]}년 ({vy[-1]-vy[0]}년)", "연평균 배당성장률(CAGR)": f"{cagr:+.2f}%", "평가금액(원)": ev_krw})
    if w_tot <= 0:
        return 7.0, []
    for r in rows:
        r["가중치(비중)"] = f"{r['평가금액(원)'] / w_tot * 100:.1f}%"
        r["평가금액(원)"] = f"{r['평가금액(원)']:,}원"
    return max(0.0, min(15.0, round(w_sum / w_tot, 1))), rows


# ================= 각 탭 렌더링 함수 =================
def render_monthly_dividend_calendar(data: dict, fx_rate: float) -> None:
    st.divider()
    st.markdown("#### 4) 📅 연간 배당 현금흐름 지도 (최근 12개월 공시 기준 · 정기 vs ⭐ 특별 배당)")
    dt_map, stocks = data.get("dividend_tracking", {}), data.get("stocks", [])
    if not dt_map or not stocks:
        st.info("상단의 **'📡 공식 배당 기록 자동 수집 실행'** 버튼을 누르면 1월~12월 배당 캘린더가 생성됩니다.")
        return

    now = datetime.now()
    cutoff = now.year * 12 + now.month - 11
    m_reg, m_spc, m_stocks, spc_log = {m: 0 for m in range(1, 13)}, {m: 0 for m in range(1, 13)}, {m: {} for m in range(1, 13)}, []

    for s in stocks:
        tk = (s.get("ticker") or "").strip()
        if tk not in dt_map:
            continue
        hist = classify_dividend_events(dt_map[tk].get("history", []))
        evs = [e for e in hist if int(e.get("year", 0)) * 12 + int(e.get("month", 0)) >= cutoff] or [e for e in hist if int(e.get("year", 0)) == now.year - 1]
        u = str(s.get("account", "")).upper()
        net_m = 1.0 if any(k in u for k in ("연금", "IRP", "RIA", "DC", "DB")) else (0.901 if "ISA" in u else 0.846)
        fx_m = fx_rate if s.get("currency", "USD").upper() == "USD" else 1.0
        for ev in evs:
            p_dt = str(ev.get("pay_date", ""))
            pm = int(p_dt[5:7]) if (len(p_dt) >= 7 and p_dt[4] == "-" and p_dt[5:7].isdigit() and 1 <= int(p_dt[5:7]) <= 12) else int(ev.get("month", 1))
            net_krw = round(float(s.get("shares", 0)) * float(ev.get("dps", 0)) * fx_m * net_m)
            if net_krw <= 0:
                continue
            if ev.get("div_type") == "특별":
                m_spc[pm] += net_krw
                lbl = f"⭐{s.get('name', tk)}[특별]"
                spc_log.append({"종목명": s.get("name", tk), "계좌": s.get("account", ""), "배당락일": ev.get("ex_div_date", "-"), "지급일": p_dt, "1주당 배당금": format_dps_value(float(ev.get("dps", 0)), s.get("currency", "USD")), "세후 수령액": f"{net_krw:,}원", "판별 사유": ev.get("div_reason", "")})
            else:
                m_reg[pm] += net_krw
                lbl = s.get("name", tk)
            m_stocks[pm][lbl] = m_stocks[pm].get(lbl, 0) + net_krw

    tot_reg, tot_spc = sum(m_reg.values()), sum(m_spc.values())
    tot_all = tot_reg + tot_spc
    if tot_all <= 0:
        st.info("최근 12개월 내 배당 지급 이력이 확인되지 않았습니다.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("연간 정기 배당금 (세후)", f"{tot_reg:,.0f} 원", f"월 평균 {round(tot_reg/12):,}원")
    c2.metric("연간 ⭐ 특별 배당금 (세후)", f"{tot_spc:,.0f} 원", f"비중 {tot_spc/tot_all*100:.1f}%" if tot_spc > 0 else "특별배당 없음")
    c3.metric("배당 유입 개월 수", f"연간 {sum(1 for m in range(1,13) if m_reg[m]+m_spc[m]>0)}개월 유입", "월+분기배당 조합")

    mlbl = [f"{m}월" for m in range(1, 13)]
    rm, sm = [round(m_reg[m] / 1e4, 1) for m in range(1, 13)], [round(m_spc[m] / 1e4, 1) for m in range(1, 13)]
    tlbl = [f"{rm[i]+sm[i]:,.1f}만" if rm[i] + sm[i] > 0 else "" for i in range(12)]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=mlbl, y=rm, name="정기 배당 (만 원)", marker_color="#0ea5e9", text=(tlbl if tot_spc <= 0 else None), textposition="outside", hovertemplate="%{x}<br>정기: %{y:,.1f}만 원<extra></extra>"))
    if tot_spc > 0:
        fig.add_trace(go.Bar(x=mlbl, y=sm, name="⭐ 특별 배당 (만 원)", marker_color="#f59e0b", text=tlbl, textposition="outside", hovertemplate="%{x}<br>특별: %{y:,.1f}만 원<extra></extra>"))
    fig.update_layout(barmode="stack", height=320, yaxis=dict(title="세후 예상 배당금 (만 원)", range=[0, max([rm[i]+sm[i] for i in range(12)]+[10])*1.2], ticksuffix="만"), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1), margin=dict(t=35, b=20, l=20, r=20))
    show_chart(fig)

    if spc_log:
        with st.expander(f"⭐ 감지된 특별(비정기) 배당 상세 내역 ({len(spc_log)}건)", expanded=False):
            st.dataframe(pd.DataFrame(spc_log), use_container_width=True, hide_index=True)

    st.dataframe(pd.DataFrame([{
        "지급 월": f"{m}월", "정기 배당(세후)": f"{m_reg[m]:,}원", "⭐ 특별 배당(세후)": (f"{m_spc[m]:,}원" if m_spc[m] > 0 else "-"),
        "합계(세후)": f"{m_reg[m]+m_spc[m]:,}원", "연간 비중": f"{(m_reg[m]+m_spc[m])/tot_all*100:.1f}%",
        "해당 월 지급 종목 내역": ", ".join(f"{k}({v/1e4:,.1f}만)" for k, v in sorted(m_stocks[m].items(), key=lambda x: x[1], reverse=True)) or "-",
    } for m in range(1, 13)]), use_container_width=True, hide_index=True)


def render_actual_dividend_ledger_chart(data: dict) -> None:
    st.divider()
    st.markdown("#### 5) 📈 연도별 실제 수령 배당금 & 연간 누적 실적 (실제 입금 장부)")
    hmap = {h["month"]: h for h in data.get("monthly_history", [])}
    years = sorted({(2000 + int(m.split("/")[0]) if int(m.split("/")[0]) < 100 else int(m.split("/")[0])) for m in hmap if "/" in m and m.split("/")[0].isdigit()} | {2026, 2027, datetime.now().year})
    sel_yr = st.selectbox("조회 연도 선택", years, index=years.index(2027 if 2027 in years else years[-1]), format_func=lambda y: f"{y}년 실제 수령 배당 실적", key="actual_div_year_sel")
    m_list = [f"{sel_yr%100:02d}/{m:02d}" for m in range(1, 13)]
    dm, dc, lbls, cum = [], [], [], 0
    for m in m_list:
        h = hmap.get(m)
        if h and h.get("dividend_krw") is not None:
            v = int(h["dividend_krw"])
            cum += v
            dm.append(round(v / 1e4, 1))
            dc.append(round(cum / 1e4, 1))
            lbls.append(f"{v/1e4:,.1f}만" if v > 0 else "0")
        else:
            dm.append(None); dc.append(None); lbls.append("")
    valid_c = [v for v in dc if v is not None]
    y_up = (max(valid_c) * 1.25) if (valid_c and max(valid_c) > 0) else 100.0
    fig = go.Figure([
        go.Bar(x=m_list, y=dm, name="월별 실제 수령액 (만 원)", marker_color="#2563eb", width=0.45, text=lbls, textposition="outside"),
        go.Scatter(x=m_list, y=dc, name="연간 누적 수령액 (만 원)", mode="lines+markers", line=dict(color="#dc2626", width=3), yaxis="y2"),
    ])
    fig.update_layout(height=340, bargap=0.35, yaxis=dict(title="월별 (만 원)", range=[0, y_up], ticksuffix="만"), yaxis2=dict(title="누적 (만 원)", overlaying="y", side="right", range=[0, y_up], ticksuffix="만", showgrid=False), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1), margin=dict(t=40, b=20, l=20, r=20))
    show_chart(fig)


def render_dividend_tax_analysis(data: dict, fx_rate: float) -> None:
    st.divider()
    st.markdown("#### 3) 🧾 계좌별 세후 예상 배당금 및 부부 합산·개인별 종합과세(연 2,000만 원) 한도")
    stocks = data.get("stocks", [])
    if not stocks:
        return
    ttm_bd = get_ttm_dps_breakdown(data)
    rows = []
    for s in stocks:
        tk, sh = (s.get("ticker") or "").strip(), float(s.get("shares", 0))
        fx_m = fx_rate if s.get("currency", "USD").upper() == "USD" else 1.0
        bd = ttm_bd.get(tk, {"regular": 0.0, "special": 0.0})
        reg, spc = round(sh * bd["regular"] * fx_m), round(sh * bd["special"] * fx_m)
        acc = (s.get("account") or "미지정 계좌").strip()
        u = acc.upper()
        owner = "배우자" if any(k in u for k in ("배우자", "와이프", "SPOUSE")) else "본인"
        if any(k in u for k in ("연금", "IRP", "RIA", "DC", "DB")):
            ttype, rate, subj = "연금/RIA (과세이연)", 0.0, False
        elif "ISA" in u:
            ttype, rate, subj = "ISA (분리과세)", 0.099, False
        else:
            ttype, rate, subj = ("우리사주 (종합과세)" if "우리사주" in u else f"{owner} 일반계좌 (종합과세)"), 0.154, True
        rows.append({"계좌": acc, "명의": owner, "과세구분": ttype, "적용세율": rate, "종합과세합산": subj, "정기": reg, "특별": spc, "합계": reg + spc})

    df_c = pd.DataFrame(rows)
    if df_c["합계"].sum() <= 0:
        st.info("상단의 **'📡 공식 배당 기록 자동 수집 실행'** 버튼을 먼저 눌러주세요.")
        return

    c1, c2, c3 = st.columns(3)
    isa_lim = 2_000_000 if "일반형" in c1.selectbox("ISA 비과세 한도", ["일반형 (200만 원)", "서민형 (400만 원)"]) else 4_000_000
    me_int = c2.number_input("본인 기타 이자소득 (만 원)", min_value=0, value=0, step=50) * 10_000
    sp_int = c3.number_input("배우자 기타 이자소득 (만 원)", min_value=0, value=0, step=50) * 10_000

    acc_df = df_c.groupby(["계좌", "명의", "과세구분", "적용세율", "종합과세합산"], as_index=False)[["정기", "특별", "합계"]].sum()
    acc_df["세금"] = acc_df.apply(lambda r: round(max(0, r["합계"] - isa_lim) * 0.099) if "ISA" in r["과세구분"] else round(r["합계"] * r["적용세율"]), axis=1)
    acc_df["세후"] = acc_df["합계"] - acc_df["세금"]

    k1, k2, k3 = st.columns(3)
    k1.metric("부부 합산 세전 연배당", f"{acc_df['합계'].sum():,.0f} 원", f"정기 {acc_df['정기'].sum():,.0f} + ⭐특별 {acc_df['특별'].sum():,.0f}")
    k2.metric("부부 합산 세후 실수령", f"{acc_df['세후'].sum():,.0f} 원", delta=f"-세금 {acc_df['세금'].sum():,.0f} 원", delta_color="inverse")
    k3.metric("월 평균 세후 현금흐름", f"{round(acc_df['세후'].sum()/12):,.0f} 원")

    LIMIT = 20_000_000
    for col, label, owner, extra in zip(st.columns(2), ("👤 본인", "👥 배우자"), ("본인", "배우자"), (me_int, sp_int)):
        tot = acc_df.loc[(acc_df["명의"] == owner) & (acc_df["종합과세합산"]), "합계"].sum() + extra
        ratio = tot / LIMIT
        with col:
            st.markdown(f"**{label} 종합과세 합산:** `{tot:,.0f}원` / 2,000만 원 (**{ratio*100:.1f}%**)")
            st.progress(min(ratio, 1.0))
            (st.error if ratio >= 1 else (st.warning if ratio >= 0.8 else st.success))(f"{'🚨 초과: ' if ratio>=1 else ('⚠️ 주의 — 잔여: ' if ratio>=0.8 else '✅ 안전 — 잔여: ')}{abs(LIMIT-tot):,.0f}원")

    disp = acc_df.sort_values("합계", ascending=False)[["계좌", "명의", "과세구분", "정기", "특별", "세금", "세후"]].copy()
    disp.columns = ["계좌명", "명의", "과세 유형", "정기배당(세전)", "⭐특별배당(세전)", "예상 세금(원)", "세후 수령액(원)"]
    for cn in disp.columns[3:]:
        disp[cn] = disp[cn].map(lambda x: f"{int(x):,}" if int(x) > 0 else "-")
    st.dataframe(disp, use_container_width=True, hide_index=True)


def render_us_capital_gains_simulator(data: dict, fx_rate: float) -> None:
    st.subheader("🧾 해외주식 양도소득세(연 250만 원 비과세) & 손익통산 시뮬레이터")
    us_h = [s for s in data.get("stocks", []) if s.get("currency", "").upper() == "USD" and float(s.get("shares", 0)) > 0 and float(s.get("avg_price", 0)) > 0 and not any(k in str(s.get("account", "")).upper() for k in ("ISA", "연금", "IRP"))]
    if not us_h:
        st.info("매수 평단가가 입력된 일반 계좌 해외주식(USD) 종목이 없습니다. **'💹 주식 추가/수정/매도'** 탭에서 평단가를 입력해 주세요.")
        return
    c1, c2 = st.columns(2)
    already = c1.number_input("올해 이미 확정한 해외주식 실현 손익 (원)", value=0, step=100000)
    rem = max(0, 2_500_000 - int(already))
    c2.metric("남은 연 250만 원 비과세 한도", f"{rem:,}원", delta="세금 0원 익절 가능" if rem > 0 else "초과분 22% 과세")
    rows = []
    for s in us_h:
        sh, g_ps = float(s["shares"]), (float(s["price"]) - float(s["avg_price"])) * fx_rate
        tot_g = g_ps * sh
        tax_all = max(0.0, (tot_g - rem) * 0.22) if g_ps > 0 else 0.0
        guide = f"최대 {min(sh, int(rem//g_ps)):,.0f}주 세금 0원 익절 가능" if g_ps > 0 else (f"전량 매도 시 {abs(int(round(tot_g))):,}원 손실상계" if g_ps < 0 else "평가손익 0원")
        rows.append({"계좌": s.get("account", "-"), "종목명": s.get("name"), "보유수량": f"{sh:,.0f}주", "평가손익(원)": f"{int(round(tot_g)):+,}원", "1주당 손익": f"{int(round(g_ps)):+,}원", "전량매도 예상세금": f"{int(round(tax_all)):,}원", "절세 가이드": guide})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.divider()
    sel = st.selectbox("가상 매도 시뮬레이션 종목", range(len(us_h)), format_func=lambda i: f"{us_h[i].get('name')} [{us_h[i].get('account')}] ({int(us_h[i]['shares'])}주)")
    t = us_h[sel]
    sell_sh = st.slider("가상 매도 주수", 1, max(1, int(t["shares"])), min(10, max(1, int(t["shares"]))))
    sg = (float(t["price"]) - float(t["avg_price"])) * fx_rate * sell_sh
    taxable = max(0.0, already + sg - 2_500_000)
    m1, m2, m3 = st.columns(3)
    m1.metric("선택 주수 양도차익", f"{int(round(sg)):+,}원")
    m2.metric("250만 원 공제 후 과표", f"{int(round(taxable)):,}원")
    m3.metric("예상 양도소득세 (22%)", f"{int(round(taxable*0.22)):,}원")


def render_fx_sensitivity_analyzer(data: dict, calc: dict, current_fx: float) -> None:
    st.subheader("💱 환율 민감도 및 종합과세(연 2,000만 원) 임계 환율 계산기")
    dps_map = get_ttm_dps_map(data)
    has_div = bool(data.get("dividend_tracking")) and any(v > 0 for v in dps_map.values())
    c1, c2, c3 = st.columns(3)
    me_oth = c1.number_input("본인 기타 금융소득 (만 원)", min_value=0, value=0, step=50, key="fx_me") * 10_000
    sp_oth = c2.number_input("배우자 기타 금융소득 (만 원)", min_value=0, value=0, step=50, key="fx_sp") * 10_000
    step = c3.selectbox("환율 간격", [25, 50, 100], index=1, format_func=lambda x: f"{x}원 단위")

    us_usd, kr_st, re_cash = float(calc["us_total_usd"]), int(calc["kr_total_krw"]), int(calc["re_total_krw"] + calc["cash_total_krw"])
    me_u = me_k = sp_u = sp_k = 0.0
    buckets = {}
    for s in data.get("stocks", []):
        tk, sh, acc = (s.get("ticker") or "").strip(), float(s.get("shares", 0)), (s.get("account") or "미지정 계좌").strip()
        u = acc.upper()
        owner = "배우자" if any(k in u for k in ("배우자", "와이프", "SPOUSE")) else "본인"
        kind = "DEF" if any(k in u for k in ("연금", "IRP", "RIA", "DC", "DB")) else ("ISA" if "ISA" in u else "GEN")
        b = buckets.setdefault(acc, {"kind": kind, "u": 0.0, "k": 0})
        d = sh * dps_map.get(tk, 0.0)
        if s.get("currency", "USD").upper() == "USD":
            b["u"] += d
            if kind == "GEN":
                sp_u += d if owner == "배우자" else 0
                me_u += d if owner == "본인" else 0
        else:
            b["k"] += round(d)
            if kind == "GEN":
                sp_k += round(d) if owner == "배우자" else 0
                me_k += round(d) if owner == "본인" else 0

    LIMIT = 20_000_000
    me_fx = (LIMIT - me_k - me_oth) / me_u if me_u > 0 else None
    sp_fx = (LIMIT - sp_k - sp_oth) / sp_u if sp_u > 0 else None
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("달러 보유 평가액", f"${us_usd:,.0f}", f"10원 변동 시 ±{round(us_usd*10)/1e4:,.0f}만")
    k2.metric("연간 달러 배당금", f"${sum(b['u'] for b in buckets.values()):,.0f}" if has_div else "배당수집 필요")
    k3.metric("👤 본인 임계 환율", f"{me_fx:,.1f}원" if (has_div and me_fx and me_fx > 0) else "-", f"현재 대비 {me_fx-current_fx:+,.1f}원" if (has_div and me_fx and me_fx > 0) else "")
    k4.metric("👥 배우자 임계 환율", f"{sp_fx:,.1f}원" if (has_div and sp_fx and sp_fx > 0) else "-", f"현재 대비 {sp_fx-current_fx:+,.1f}원" if (has_div and sp_fx and sp_fx > 0) else "")

    rows = []
    for fx in sorted(set(list(range(1150, 1601, step)) + [round(current_fx)])):
        sk = round(us_usd * fx) + kr_st
        net_d = sum((g := round(b["u"]*fx)+b["k"]) - (0 if b["kind"]=="DEF" else (round(max(0,g-2_000_000)*0.099) if b["kind"]=="ISA" else round(g*0.154))) for b in buckets.values())
        mi, si = round(me_u * fx) + me_k + me_oth, round(sp_u * fx) + sp_k + sp_oth
        rows.append({"fx": fx, "환율": f"👉 {fx:,}원 (현재)" if fx == round(current_fx) else f"{fx:,}원", "주식평가액": f"{sk/1e8:.2f}억", "전체순자산": f"{(sk+re_cash)/1e8:.2f}억", "세후연배당": f"{net_d:,}원" if has_div else "-", "본인한도": f"{mi/LIMIT*100:.1f}%" if has_div else "-", "배우자한도": f"{si/LIMIT*100:.1f}%" if has_div else "-", "s_eok": round(sk/1e8, 2), "m_man": round(mi/1e4, 1), "sp_man": round(si/1e4, 1)})
    df = pd.DataFrame(rows)
    ch1, ch2 = st.columns(2)
    with ch1:
        f1 = go.Figure(go.Scatter(x=df["fx"], y=df["s_eok"], mode="lines+markers", line=dict(color="#2563eb", width=3)))
        f1.add_vline(x=current_fx, line_dash="dash", line_color="#16a34a")
        f1.update_layout(height=280, margin=dict(t=15, b=15, l=15, r=15), yaxis=dict(title="주식평가액 (억)"))
        show_chart(f1)
    with ch2:
        f2 = go.Figure([go.Scatter(x=df["fx"], y=df["m_man"], name="본인", line=dict(color="#0284c7", width=3)), go.Scatter(x=df["fx"], y=df["sp_man"], name="배우자", line=dict(color="#7c3aed", width=3))])
        f2.add_hline(y=2000, line_dash="dot", line_color="#dc2626")
        f2.add_vline(x=current_fx, line_dash="dash", line_color="#16a34a")
        f2.update_layout(height=280, margin=dict(t=15, b=15, l=15, r=15), yaxis=dict(title="과세소득 (만)"))
        show_chart(f2)
    st.dataframe(df[["환율", "주식평가액", "전체순자산", "세후연배당", "본인한도", "배우자한도"]], use_container_width=True, hide_index=True)


def render_rebalancing_calculator(data: dict, calc: dict, fx_rate: float) -> None:
    st.subheader("⚖️ 목표 비중 & 리밸런싱 계산기 (자동 100% 맞춤)")
    stocks = data.get("stocks", [])
    if not stocks:
        st.info("보유 종목 데이터가 없습니다.")
        return
    c1, c2, c3 = st.columns([1.4, 1.2, 1.0])
    mode = c1.radio("방식", ["적립식 매수 전용", "전체 리밸런싱 (매도+매수)"], index=0)
    new_cash = int(c2.number_input("추가 투입 현금 (만 원)", min_value=0, value=(1000 if "적립식" in mode else 0), step=100)) * 10_000
    inc_cma = c3.checkbox("CMA 포함", value=False)

    grp = {}
    for s in stocks:
        tk = (s.get("ticker") or "").strip()
        if not tk:
            continue
        sh, pr, curr = float(s["shares"]), float(s["price"]), s.get("currency", "USD").upper()
        u_krw = pr * (fx_rate if curr == "USD" else 1.0)
        e = grp.setdefault(tk, {"ticker": tk, "name": s.get("name", tk), "currency": curr, "unit_price": pr, "unit_krw": u_krw, "eval_krw": 0, "accounts": []})
        e["eval_krw"] += round(sh * u_krw)
        if s.get("account") and s["account"] not in e["accounts"]:
            e["accounts"].append(s["account"])
    items = sorted(grp.values(), key=lambda x: x["eval_krw"], reverse=True)
    if inc_cma and calc["cash_total_krw"] > 0:
        items.append({"ticker": "CASH_CMA", "name": "현금성 자산 (CMA)", "currency": "KRW", "unit_price": 1.0, "unit_krw": 1.0, "eval_krw": int(calc["cash_total_krw"]), "accounts": ["CMA-RP 계좌"]})

    base_tot = sum(x["eval_krw"] for x in items) or 1
    saved_w = data.get("target_weights", {})
    defs = [float(saved_w[it["ticker"]]) if it["ticker"] in saved_w else round(it["eval_krw"] / base_tot * 100, 1) for it in items]
    if not saved_w and defs:
        defs[0] = max(0.0, round(defs[0] + 100.0 - sum(defs), 1))

    ed_df = st.data_editor(
        pd.DataFrame([{"티커": it["ticker"], "종목명": it["name"], "현재비중(%)": round(it["eval_krw"]/base_tot*100, 2), "입력비중(%)": defs[i]} for i, it in enumerate(items)]),
        use_container_width=True, hide_index=True, disabled=["티커", "종목명", "현재비중(%)"],
        column_config={"현재비중(%)": st.column_config.NumberColumn(format="%.2f%%"), "입력비중(%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=0.5, format="%.1f")},
    )
    raw_sum = float(ed_df["입력비중(%)"].sum())
    b1, b2, b3 = st.columns([1.4, 1.4, 1.0])
    f_idx = b1.selectbox("잔여 비중 채움 종목", range(len(ed_df)), format_func=lambda i: ed_df.iloc[i]["종목명"])
    if b2.button("✨ 잔여 비중 채움 & 저장", use_container_width=True, type="primary"):
        nt = {str(r["티커"]): round(float(r["입력비중(%)"]), 2) for idx, r in ed_df.iterrows() if idx != f_idx}
        nt[str(ed_df.iloc[f_idx]["티커"])] = max(0.0, round(100.0 - sum(nt.values()), 2))
        data["target_weights"] = nt
        persist_portfolio_state(data)
        st.rerun()
    if b3.button("🔄 비중 초기화", use_container_width=True):
        data["target_weights"] = {}
        persist_portfolio_state(data)
        st.rerun()

    tgt_tot = base_tot + new_cash
    it_map = {x["ticker"]: x for x in items}
    calc_l = [{"it": it_map[str(r["티커"])], "pct": (float(r["입력비중(%)"])/raw_sum*100 if raw_sum > 0 else 0), "diff": round(tgt_tot*((float(r["입력비중(%)"])/raw_sum) if raw_sum>0 else 0)) - it_map[str(r["티커"])]["eval_krw"]} for _, r in ed_df.iterrows()]
    orders, t_buy, t_sell = [], 0, 0
    sum_def = sum(max(0, c["diff"]) for c in calc_l)
    for c in calc_l:
        it = c["it"]
        if "적립식" in mode:
            alloc = round(new_cash * (max(0, c["diff"]) / sum_def)) if (sum_def > 0 and new_cash > 0) else 0
            sh_est = 0 if (it["ticker"] == "CASH_CMA" or it["unit_krw"] <= 0) else int(alloc // it["unit_krw"])
            ex_k = alloc if it["ticker"] == "CASH_CMA" else round(sh_est * it["unit_krw"])
            t_buy += ex_k
            act = f"🟢 매수 +{sh_est:,}주" if sh_est > 0 else ("🟢 현금 유보" if (it["ticker"]=="CASH_CMA" and ex_k>0) else "⏸️ 유지/보류")
        else:
            sh_est = 0 if (it["ticker"] == "CASH_CMA" or it["unit_krw"] <= 0) else int(round(c["diff"] / it["unit_krw"]))
            ex_k = c["diff"] if it["ticker"] == "CASH_CMA" else round(sh_est * it["unit_krw"])
            if ex_k > 0: t_buy += ex_k
            else: t_sell += abs(ex_k)
            act = f"🟢 매수 +{sh_est:,}주" if sh_est > 0 else (f"🔴 매도 {sh_est:,}주" if sh_est < 0 else "⚪ 유지")
        orders.append({"종목명": it["name"], "현재비중": f"{it['eval_krw']/base_tot*100:.1f}%", "목표비중": f"{c['pct']:.1f}%", "권장 액션": act, "체결금액": f"{ex_k:+,}원"})
    st.dataframe(pd.DataFrame(orders), use_container_width=True, hide_index=True)

    fig = go.Figure([go.Bar(x=[i["name"] for i in items], y=[round(i["eval_krw"]/base_tot*100,1) for i in items], name="현재(%)", marker_color="#94a3b8"), go.Bar(x=[c["it"]["name"] for c in calc_l], y=[round(c["pct"],1) for c in calc_l], name="목표(%)", marker_color="#2563eb")])
    fig.update_layout(barmode="group", height=300, margin=dict(t=15, b=15, l=15, r=15))
    show_chart(fig)


def render_retirement_simulator(data: dict, calc: dict, fx_rate: float) -> None:
    st.subheader("🔮 은퇴 현금흐름 복리 시뮬레이터")
    st_krw, c_krw = int(calc["stock_total_krw"]), int(calc["cash_total_krw"])
    c1, c2, c3 = st.columns(3)
    inc_cash = c1.checkbox("시작 원금에 CMA 포함", value=True)
    excl_spc = c1.checkbox("일회성 특별 배당 제외", value=True)
    init_cap = st_krw + (c_krw if inc_cash else 0)
    c1.info(f"시작 원금: **{init_cap/1e8:.2f}억 원**")

    _, net_d = compute_current_after_tax_dividend_krw(data, fx_rate, regular_only=excl_spc)
    det_y = round(net_d / st_krw * 100, 2) if (st_krw > 0 and net_d > 0) else 2.8
    det_g, _ = compute_weighted_dividend_growth_rate(data, fx_rate)

    pg = c2.slider("연 주가상승률 (%)", 0.0, 15.0, 6.0, 0.5)
    iy = c2.slider("초기 세후 배당률 (%)", 0.5, 10.0, min(10.0, max(0.5, det_y)), 0.1)
    dg = c3.slider("연 배당성장률 (%)", 0.0, 15.0, det_g, 0.1)
    inf = c3.slider("물가상승률 (%)", 0.0, 6.0, 2.5, 0.5)

    i1, i2, i3, i4 = st.columns(4)
    yrs = i1.slider("투자 기간 (년)", 1, 30, 10)
    mc = i2.number_input("월 추가 적립금 (만 원)", 0, value=300, step=50) * 10_000 * 12
    drip = i3.slider("배당 재투자율 (%)", 0, 100, 100, 10) / 100.0
    tgt_mo = i4.number_input("은퇴 목표 월 생활비 (만 원)", 100, value=600, step=50) * 10_000

    s1, s2, s3, s4 = st.columns(4)
    sw_on = s1.checkbox("은퇴 시 배당주 전환", value=True)
    sw_r = s2.slider("전환 비중 (%)", 10, 100, 50, 5, disabled=not sw_on) / 100.0
    sw_y = s3.slider("전환 배당률 (%)", 2.0, 8.0, 3.5, 0.1, disabled=not sw_on) / 100.0
    tax_m = 1.0 - s4.slider("건보료·추가세율 (%)", 0.0, 25.0, 8.0, 0.5) / 100.0
    real_v = st.checkbox("물가 차감 현재가치(실질) 기준", value=False)

    cap, div, by, rows = float(init_cap), float(init_cap) * (iy / 100.0), datetime.now().year, []
    for y in range(yrs + 1):
        defl = (1 + inf / 100.0) ** y if real_v else 1.0
        d_cap = cap / defl
        m_hold = (div / defl) * tax_m / 12.0
        m_sw = (max(div, div * (1 - sw_r) + cap * sw_r * sw_y) / defl) * tax_m / 12.0 if sw_on else m_hold
        rows.append({"연도": f"{by+y}년", "자산": round(d_cap), "유지월": round(m_hold), "전환월": round(m_sw), "충당률": round((m_sw if sw_on else m_hold) / tgt_mo * 100, 1)})
        cy = (div / cap) if cap > 0 else (iy / 100.0)
        inflow = mc + div * drip
        cap = cap * (1 + pg / 100.0) + inflow
        div = div * (1 + dg / 100.0) + inflow * cy

    fin = rows[-1]
    m1, m2, m3 = st.columns(3)
    m1.metric(f"{yrs}년 후 예상 금융자산", f"{fin['자산']/1e8:.2f}억 원")
    m2.metric("실수령 월 배당금", f"{(fin['전환월'] if sw_on else fin['유지월'])/1e4:,.0f}만 원")
    m3.metric("목표 생활비 충당률", f"{fin['충당률']:.1f}%")

    c_l, c_r = st.columns(2)
    xs = [r["연도"] for r in rows]
    with c_l:
        f_c = go.Figure(go.Scatter(x=xs, y=[round(r["자산"]/1e8, 2) for r in rows], mode="lines+markers", line=dict(color="#16a34a", width=3)))
        f_c.update_layout(height=280, yaxis=dict(title="금융자산 (억)"), margin=dict(t=15, b=15, l=15, r=15))
        show_chart(f_c)
    with c_r:
        f_m = go.Figure([go.Bar(x=xs, y=[round(r["유지월"]/1e4, 1) for r in rows], name="유지", marker_color="#93c5fd")])
        if sw_on:
            f_m.add_trace(go.Scatter(x=xs, y=[round(r["전환월"]/1e4, 1) for r in rows], name="전환", line=dict(color="#1d4ed8", width=3)))
        f_m.add_hline(y=tgt_mo/1e4, line_dash="dot", line_color="#dc2626")
        f_m.update_layout(height=280, yaxis=dict(title="월 배당 (만)"), margin=dict(t=15, b=15, l=15, r=15))
        show_chart(f_m)


# ================= 메인 UI 실행 =================
load_portfolio_state()
data = st.session_state["portfolio_data"]

st.markdown("""
<style>
  .block-container { padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1200px; }
  div[data-testid="stMetric"] { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 14px; }
  .stTabs [data-baseweb="tab-list"] { gap: 6px; flex-wrap: wrap; }
  .stTabs [data-baseweb="tab"] { padding: 8px 14px; border-radius: 8px; font-weight: 600; }
</style>
""", unsafe_allow_html=True)

app_pw = ""
try:
    app_pw = st.secrets.get("app_password", "")
except Exception:
    app_pw = os.environ.get("APP_PASSWORD", "")

if app_pw and not st.session_state.get("authenticated", False):
    st.title("🔒 자산 관리 대시보드 로그인")
    if st.button("로그인", type="primary") and st.text_input("접속 비밀번호", type="password") == app_pw:
        st.session_state["authenticated"] = True
        st.rerun()
    st.stop()

st.title("📊 실시간 자산 관리 대시보드")
st.caption(f"동기화 상태: {st.session_state.get('sync_status', '')}")

b1, b2 = st.columns(2)
if b1.button("🔄 실시간 시세·환율·배당 갱신", use_container_width=True, type="primary"):
    with st.spinner("미국/국내 시세, 환율 및 공식 배당 기록 조회 중..."):
        new_fx, fx_src = fetch_latest_fx_usd_krw(data["meta"].get("fx_usd_krw", 1325.955))
        data["meta"]["fx_usd_krw"] = new_fx
        p_cache, updated = {}, set()
        for s in data.get("stocks", []):
            tk = s.get("ticker", "")
            if tk:
                if tk not in p_cache:
                    p_cache[tk] = fetch_stock_price(tk, float(s["price"]))
                if p_cache[tk][1] == "실시간 조회":
                    s["price"] = p_cache[tk][0]
                    updated.add(tk)
        d_ok, d_tot = sync_all_official_dividends(data)
        msg = persist_portfolio_state(data)
        st.session_state.pop("bench_cache", None)
        st.success(f"환율 {new_fx:,.2f}원 ({fx_src}) / 시세 {len(updated)}종목 / 배당 {d_ok}/{d_tot}종목 갱신 ({msg})")
        st.rerun()
if b2.button("☁️ 클라우드 새로고침", use_container_width=True):
    st.session_state.pop("portfolio_data", None)
    st.session_state.pop("bench_cache", None)
    st.rerun()

fx_rate = float(data["meta"].get("fx_usd_krw", 1325.955))
calc = calculate_portfolio(data, fx_rate)

k1, k2, k3, k4 = st.columns(4)
k1.metric("전체 자산 합계", f"{calc['total_asset_krw']/1e8:.2f}억 원", f"{calc['total_asset_krw']:,}원")
k2.metric("주식 자산 합계", f"{calc['stock_total_krw']/1e8:.2f}억 원", f"미국 {calc['us_total_krw']/1e8:.2f}억 / 국내 {calc['kr_total_krw']/1e8:.2f}억")
k3.metric("부동산 / 현금(CMA)", f"{(calc['re_total_krw']+calc['cash_total_krw'])/1e8:.2f}억 원", f"부동산 {calc['re_total_krw']/1e8:.2f}억 + CMA {calc['cash_total_krw']/1e4:,.0f}만")
k4.metric("적용 환율 (USD/KRW)", f"{fx_rate:,.2f}원", f"기준일: {data['meta'].get('baseline_date', '')}")

# 초기 로딩 속도 최적화: 버튼 클릭 시에만 벤치마크 네트워크 조회
with st.expander("🏆 시장 대비 수익률 비교 (기간별 자동 비교 & 평단가 기준 실제 수익률)", expanded=False):
    if st.button("📊 시장 대비 수익률 조회 (실시간 지수 비교)", key="btn_bench"):
        with st.spinner("S&P 500, KOSPI 및 보유 종목 1년 추이 비교 중..."):
            st.session_state["bench_cache"] = compute_benchmark_and_portfolio_returns(data, fx_rate)
    bench = st.session_state.get("bench_cache")
    if bench:
        fmt_r = lambda v: f"{v:+.2f}%" if v is not None else "-"
        fmt_a = lambda p, b: f"{p-b:+.2f}%p" if (p is not None and b is not None) else "-"
        st.dataframe(pd.DataFrame([{"비교 기간": lbl, "내 주식": fmt_r(bench["port_rets"].get(k)), "S&P 500": fmt_r(bench["sp500_rets"].get(k)), "vs S&P": fmt_a(bench["port_rets"].get(k), bench["sp500_rets"].get(k)), "KOSPI": fmt_r(bench["kospi_rets"].get(k)), "vs KOSPI": fmt_a(bench["port_rets"].get(k), bench["kospi_rets"].get(k))} for lbl, k in (("1개월", "1M"), ("3개월", "3M"), ("YTD", "YTD"), ("1년", "1Y"))]), use_container_width=True, hide_index=True)
        if bench["cost_stock_rows"]:
            st.markdown(f"**💵 평단가 기준 실제 성과:** **{bench['actual_total_pct']:+.2f}%** ({bench['actual_total_pnl']:+,}원)")
            st.dataframe(pd.DataFrame(bench["cost_stock_rows"]), use_container_width=True, hide_index=True)
    else:
        st.caption("앱 초기 로딩 속도를 높이기 위해 위 버튼을 누를 때만 지수 비교 데이터를 불러옵니다.")

with st.expander("🧭 포트폴리오 실시간 강점 · 보완점 진단", expanded=False):
    pros, cons = analyze_portfolio_pros_cons(calc)
    cp, cc = st.columns(2)
    with cp:
        st.markdown("##### ✅ 강점")
        for t in pros: st.success(t)
    with cc:
        st.markdown("##### 🛠️ 보완점")
        for t in cons: st.warning(t)

tabs = st.tabs([
    "📈 리포트 & 차트", "💰 배당 일정 & 성장·캘린더", "🧾 해외주식 양도세 절세", "💱 환율 민감도 & 임계환율",
    "⚖️ 목표 비중 & 리밸런싱", "🔮 은퇴 현금흐름 시뮬레이터", "💹 주식 추가/수정/매도", "🏠 부동산·CMA 관리",
    "🏦 계좌 Tracking", "📅 월별 자산·배당 기록",
])

with tabs[0]:
    cp1, cp2 = st.columns(2)
    with cp1:
        st.subheader("전체 자산 비중")
        ft = go.Figure(go.Pie(labels=["부동산", "주식", "현금성(CMA)"], values=[calc["re_total_krw"], calc["stock_total_krw"], calc["cash_total_krw"]], hole=0.45, textinfo="label+percent", marker=dict(colors=["#2563eb", "#16a34a", "#f59e0b"])))
        ft.update_layout(height=290, margin=dict(t=10, b=10, l=10, r=10), showlegend=False)
        show_chart(ft)
    with cp2:
        st.subheader("미국 vs 국내 주식 비중")
        fs = go.Figure(go.Pie(labels=["미국 주식/ETF", "국내 주식/ETF"], values=[calc["us_total_krw"], calc["kr_total_krw"]], hole=0.45, textinfo="label+percent", marker=dict(colors=["#0284c7", "#7c3aed"])))
        fs.update_layout(height=290, margin=dict(t=10, b=10, l=10, r=10), showlegend=False)
        show_chart(fs)

    st.subheader("계좌별 주식 자산 요약")
    if calc["account_rows"]:
        df_a = pd.DataFrame(calc["account_rows"])
        df_a["평가금액"] = df_a["평가금액"].map(lambda x: f"{x:,}원")
        st.dataframe(df_a, use_container_width=True, hide_index=True)

    st.subheader("종목·계좌별 평가 내역")
    if calc["stock_rows"]:
        df_s = pd.DataFrame(calc["stock_rows"])
        df_s["원화환산액"] = df_s["원화환산액"].map(lambda x: f"{x:,}원")
        st.dataframe(df_s, use_container_width=True, hide_index=True)

    xs, ys, ts = build_asset_trend_series(data.get("monthly_history", []))
    st.subheader("전체 자산 누적 Trend")
    fb = go.Figure(go.Bar(x=xs, y=ys, marker_color="#16a34a", width=0.45, text=ts, textposition="outside"))
    fb.update_layout(height=320, xaxis=dict(type="category"), yaxis=dict(title="전체 자산 (억 원)", range=[0, (max(ys)*1.2 if ys else 35)], ticksuffix="억"), margin=dict(t=25, b=20, l=20, r=20))
    show_chart(fb)

with tabs[1]:
    cd1, cd2 = st.columns([3, 1.3])
    cd1.subheader("💰 배당 일정 D-Day · 정기/특별 구분 · 성장 & 실적 통합")
    if cd2.button("📡 공식 배당 기록 자동 수집", use_container_width=True, type="primary"):
        with st.spinner("공식 배당 공시 수집 중..."):
            ok_c, tot_c = sync_all_official_dividends(data)
            st.success(f"{ok_c}/{tot_c}종목 동기화 완료 ({persist_portfolio_state(data)})")
            st.rerun()

    dt_map = data.get("dividend_tracking", {})
    if dt_map:
        kst = datetime.now(timezone(timedelta(hours=9))).date()
        t_str = kst.strftime("%Y-%m-%d")
        agg = {}
        for s in data.get("stocks", []):
            tk = (s.get("ticker") or "").strip()
            if not tk: continue
            sh, curr, u = float(s.get("shares", 0)), s.get("currency", "USD").upper(), str(s.get("account", "")).upper()
            nm = 1.0 if any(k in u for k in ("연금", "IRP", "RIA", "DC", "DB")) else (0.901 if "ISA" in u else 0.846)
            e = agg.setdefault(tk, {"name": s.get("name", tk), "curr": curr, "sh": 0.0, "ev": 0, "nw": 0.0})
            e["sh"] += sh; e["ev"] += round(sh * float(s.get("price", 0)) * (fx_rate if curr == "USD" else 1.0)); e["nw"] += sh * nm
        uni = []
        for tk, info in agg.items():
            ti = dt_map.get(tk)
            if not ti: continue
            hist = classify_dividend_events(ti.get("history", []))
            up_ex, up_pay = str(ti.get("upcoming_ex_date") or ""), str(ti.get("upcoming_pay_date") or "")
            rev = ([e for e in hist if e["ex_div_date"] <= t_str] or hist)[-1] if hist else None
            l_ex, l_dps = (rev["ex_div_date"], float(rev["dps"])) if rev else ("-", float(ti.get("last_received_dps") or 0))
            l_pay = (ti.get("last_received_pay_date") or (rev.get("pay_date") if rev else "-"))
            if l_pay == "-" or l_pay > t_str: l_pay = estimate_payment_date_from_ex(l_ex, info["curr"] == "KRW")
            tgt_ex = up_ex if len(up_ex) >= 10 else (l_ex if len(l_ex) >= 10 else "")
            d_lbl, sg, sd = "공시 대기", 2, 9999
            if tgt_ex:
                try:
                    diff = (datetime.strptime(tgt_ex[:10], "%Y-%m-%d").date() - kst).days
                    d_lbl, sg, sd = ("🔥 D-Day", 0, 0) if diff == 0 else ((f"⏳ D-{diff}", 0, diff) if diff > 0 else (f"경과 (D+{abs(diff)})", 1, abs(diff)))
                except Exception: pass
            est_n = round(l_dps * info["nw"] * (fx_rate if info["curr"] == "USD" else 1.0))
            uni.append({"_sg": sg, "_sd": sd, "_ev": info["ev"], "일정 상태": d_lbl, "종목명": f"{info['name']} ({tk})", "비중": f"{info['ev']/(calc['stock_total_krw'] or 1)*100:.1f}%", "구분": ("⭐ 특별" if (rev and rev.get("div_type")=="특별") else "정기"), "배당락일": up_ex if up_ex >= t_str else l_ex, "지급일": up_pay if up_pay >= t_str else l_pay, "1주당 배당": format_dps_value(l_dps, info["curr"]), "예상 세후": f"{est_n:,}원" if est_n > 0 else "-"})
        if uni:
            uni.sort(key=lambda x: (x["_sg"], x["_sd"], -x["_ev"]))
            st.markdown("#### 1) 전 종목 배당락일 D-Day & 1회 예상 세후 배당금")
            st.dataframe(pd.DataFrame(uni).drop(columns=["_sg", "_sd", "_ev"]), use_container_width=True, hide_index=True)

        top5 = {s["name"]: {"curr": s["currency"], "hist": classify_dividend_events(dt_map[s["ticker"]]["history"])} for s in get_top5_stocks_by_weight(data, fx_rate) if s["ticker"] in dt_map and dt_map[s["ticker"]].get("history")}
        if top5:
            st.divider()
            st.markdown("#### 2) 핵심 TOP 5 1주당 배당금 추이 & 성장 신호등")
            now = datetime.now()
            cutoff = now.year * 12 + now.month - 11
            ym_by_st = {n: {} for n in top5}
            for n, inf in top5.items():
                for e in inf["hist"]: ym_by_st[n][int(e["year"])] = ym_by_st[n].get(int(e["year"]), 0.0) + float(e["dps"])
            all_y = sorted({y for ym in ym_by_st.values() for y in ym})
            comp_y = [y for y in all_y if y < now.year]
            sig = {"기간": "🚦 성장 신호등"}
            for n in top5:
                ym = ym_by_st[n]
                by, py = ((now.year, now.year-1) if (now.year in ym and now.year-1 in ym and ym[now.year] > ym[now.year-1]) else ((comp_y[-1], comp_y[-2]) if len(comp_y)>=2 else (None, None)))
                if by and py in ym and ym[py] > 0:
                    dp = (ym[by] - ym[py]) / ym[py] * 100
                    sig[n] = f"🔵 성장 (+{dp:.1f}%)" if dp > 0 else f"🔴 감소 ({dp:.1f}%)"
                else: sig[n] = "-"
            trows = [sig]
            for yr in sorted({int(e["year"]) for inf in top5.values() for e in inf["hist"] if int(e["year"])*12+int(e["month"]) < cutoff}, reverse=True):
                r = {"기간": f"{yr}년 (연간)"}
                for n, inf in top5.items():
                    tot = ym_by_st[n].get(yr, 0.0)
                    r[n] = format_dps_value(tot, inf["curr"]) if tot > 0 else "-"
                trows.append(r)
            st.dataframe(pd.DataFrame(trows), use_container_width=True, hide_index=True)

    render_dividend_tax_analysis(data, fx_rate)
    render_monthly_dividend_calendar(data, fx_rate)
    render_actual_dividend_ledger_chart(data)

with tabs[2]: render_us_capital_gains_simulator(data, fx_rate)
with tabs[3]: render_fx_sensitivity_analyzer(data, calc, fx_rate)
with tabs[4]: render_rebalancing_calculator(data, calc, fx_rate)
with tabs[5]: render_retirement_simulator(data, calc, fx_rate)

with tabs[6]:
    stocks, acc_list = data.get("stocks", []), get_tracked_accounts(data)

    # 1. 한 번에 끝나는 신규 종목 (+ 새 계좌 동시 생성) 등록
    st.subheader("➕ 주식 추가 (새 계좌 동시 생성 가능)")
    st.caption("종목코드(예: SCHD, AAPL, 삼성전자, 005930)와 수량만 입력하세요. 영문은 미국(USD), 한글·숫자는 국내(KRW)로 자동 인식되며 현재가는 자동 조회됩니다.")

    with st.form("quick_add_st", clear_on_submit=True):
        c1, c2 = st.columns(2)
        rtk = c1.text_input("종목코드 또는 종목명 (필수)", placeholder="예: SCHD, AAPL, 삼성전자, 005930")
        ash = c2.number_input("보유 수량 (필수)", min_value=0.0001, value=1.0, step=1.0)

        c3, c4 = st.columns(2)
        aac = c3.selectbox("기존 계좌 선택", acc_list)
        new_acc_in = c4.text_input("또는 새 계좌 이름 입력 (입력 시 자동 생성·선택)", placeholder="예: 토스증권 (일반)")

        with st.expander("선택 입력 (평단가 · 표시 이름 · 직접 단가 입력)", expanded=False):
            sc1, sc2, sc3 = st.columns(3)
            aav = sc1.number_input("평균 매수단가 (0이면 미입력)", min_value=0.0, value=0.0, step=0.01)
            apr = sc2.number_input("현재가 직접 입력 (0이면 실시간 자동 조회)", min_value=0.0, value=0.0, step=0.01)
            cnm = sc3.text_input("표시 이름 (비워두면 자동)")

        if st.form_submit_button("✅ 종목(+새 계좌) 한 번에 추가", use_container_width=True, type="primary"):
            raw = rtk.strip()
            if not raw:
                st.error("종목코드 또는 종목명을 입력해 주세요.")
            else:
                # 시장 자동 판별: 한글 포함 또는 6자리 숫자 또는 .KS/.KQ 면 국내, 그 외 영문은 미국
                is_kr = bool(re.search(r"[가-힣]", raw)) or (raw.isdigit() and len(raw) == 6) or raw.upper().endswith((".KS", ".KQ"))
                if is_kr:
                    tk, nm = resolve_kr_ticker(raw, "KS")
                    mkt, curr = "KR", "KRW"
                else:
                    tk, nm = raw.upper(), raw.upper()
                    mkt, curr = "US", "USD"
                if cnm.strip():
                    nm = cnm.strip()

                # 새 계좌 입력 시 자동 등록 및 우선 적용
                final_acc = aac
                if new_acc_in.strip():
                    if is_valid_account_name(new_acc_in):
                        register_custom_account(data, new_acc_in.strip())
                        final_acc = new_acc_in.strip()
                    else:
                        st.warning("숫자만으로는 계좌명을 만들 수 없어 기존 선택 계좌로 등록합니다.")

                fp = apr if apr > 0 else fetch_stock_price(tk, 0.0)[0]
                stocks.append({
                    "ticker": tk, "name": nm, "market": mkt,
                    "shares": float(ash), "price": float(fp), "avg_price": float(aav),
                    "currency": curr, "account": final_acc,
                })
                msg = persist_portfolio_state(data)
                st.success(f"🎉 [{final_acc}] {nm} ({tk}) {ash:g}주 등록 완료! ({msg})")
                st.rerun()

    st.divider()

    # 2. 기존 보유 종목 수량/단가/계좌 수정
st.subheader("✏️ 기존 보유 종목·계좌 수정")
    if stocks:
        sel = st.selectbox(
            "수정할 종목 선택",
            range(len(stocks)),
            format_func=lambda i: f"{stocks[i]['name']} ({stocks[i].get('ticker','')}) [{stocks[i].get('account','')}] {float(stocks[i]['shares']):g}주",
        )
        t = stocks[sel]
        with st.form("edit_st"):
            # ✅ 추가된 종목명 · 티커 수정 칸
            cn1, cn2 = st.columns(2)
            n_name = cn1.text_input("종목명", value=str(t.get("name", "")))
            n_tk = cn2.text_input("티커 (종목코드)", value=str(t.get("ticker", "")))

            c1, c2, c3 = st.columns(3)
            n_sh = c1.number_input("보유 수량", value=float(t["shares"]), min_value=0.0, step=1.0)
            n_pr = c2.number_input(f"현재 단가 ({t.get('currency','USD')})", value=float(t["price"]), min_value=0.0, step=0.01)
            n_av = c3.number_input("평균 매수단가", value=float(t.get("avg_price", 0) or 0), min_value=0.0, step=0.01)
            n_ac = st.selectbox("보유 계좌 변경", acc_list, index=acc_list.index(t["account"]) if t.get("account") in acc_list else 0)
            cus_ac = st.text_input("또는 새 계좌로 이동 (직접 입력)")

            b_sv, b_lv = st.columns(2)
            saved = b_sv.form_submit_button("💾 수정 저장", use_container_width=True, type="primary")
            live_saved = b_lv.form_submit_button("🔄 실시간 주가 반영 저장", use_container_width=True)
            if saved or live_saved:
                final_tk = n_tk.strip().upper() or t.get("ticker", "")
                final_name = n_name.strip() or t.get("name", "")
                final_p = fetch_stock_price(final_tk, n_pr)[0] if live_saved else n_pr
                if cus_ac.strip() and is_valid_account_name(cus_ac):
                    register_custom_account(data, cus_ac.strip())
                    n_ac = cus_ac.strip()
                t.update({
                    "name": final_name,
                    "ticker": final_tk,
                    "shares": n_sh,
                    "price": final_p,
                    "avg_price": n_av,
                    "account": n_ac,
                })
                st.success(f"{final_name} ({final_tk}) 수정 완료! ({persist_portfolio_state(data)})")
                st.rerun()
    st.divider()

    # 3. 전량 매도 / 종목·계좌 삭제 (현금 계좌 입금 연동)
    st.subheader("🗑️ 전량 매도 / 종목·계좌 삭제")
    if stocks:
        del_idx = st.selectbox(
            "삭제할 종목·계좌 선택",
            range(len(stocks)),
            format_func=lambda i: f"{stocks[i]['name']} ({stocks[i]['ticker']}) — [{stocks[i].get('account','')}] {float(stocks[i]['shares']):g}주",
            key="del_sel",
        )
        add_cash_chk = st.checkbox("매도 대금을 현금성(CMA) 계좌에 더하기")
        cash_names = [c["name"] for c in data.get("cash", [])] or BASE_CASH_ACCOUNT_CHOICES
        target_cash_acc = st.selectbox("입금할 현금 계좌", cash_names)
        sell_amt_raw = st.text_input("입금할 매도 대금 (원 단위 숫자, 예: 15000000)", value="0")

        if st.button("🗑️ 선택한 항목 삭제 실행", type="secondary", use_container_width=True):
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
            st.warning(f"{removed['name']} [{removed.get('account','')}] 삭제 완료 ({msg})")
            st.rerun()
with tabs[7]:
    st.subheader("🏠 부동산 시세 관리")
    re_list = data.setdefault("real_estate", [])
    sel_re = st.selectbox("부동산 선택", [r["name"] for r in re_list] + ["+ 새 부동산 추가"])
    ex_re = None if sel_re == "+ 새 부동산 추가" else next(r for r in re_list if r["name"] == sel_re)
    with st.form("re_f"):
        rn = st.text_input("명칭", value="" if not ex_re else ex_re["name"])
        rv = st.text_input("시세 ('17.2' = 17.2억)", value=f"{ex_re['value_krw']/1e8:.2f}" if ex_re else "17.2")
        if st.form_submit_button("💾 부동산 저장", type="primary"):
            vk = parse_krw_amount(rv, small_num_is_eok=True)
            if ex_re: ex_re.update({"name": rn.strip() or ex_re["name"], "value_krw": vk})
            else: re_list.append({"name": rn.strip(), "value_krw": vk, "note": "추정 시세"})
            st.success(persist_portfolio_state(data)); st.rerun()
    st.divider()
    st.subheader("💵 현금성(CMA) 관리")
    c_list = data.setdefault("cash", [])
    sel_c = st.selectbox("현금 계좌", [c["name"] for c in c_list] + ["+ 새 현금 계좌"])
    ex_c = None if sel_c == "+ 새 현금 계좌" else next(c for c in c_list if c["name"] == sel_c)
    with st.form("c_f"):
        cn = st.text_input("계좌명", value="" if not ex_c else ex_c["name"])
        cv = st.text_input("잔액 (원)", value=str(ex_c["value_krw"]) if ex_c else "0")
        if st.form_submit_button("💾 현금 저장"):
            ck = parse_krw_amount(cv)
            if ex_c: ex_c.update({"name": cn.strip() or ex_c["name"], "value_krw": ck})
            else: c_list.append({"name": cn.strip(), "value_krw": ck, "note": "현금성 자산"})
            st.success(persist_portfolio_state(data)); st.rerun()

with tabs[8]:
    st.subheader("🏦 계좌 Tracking 현황")
    all_a = get_tracked_accounts(data)
    st.dataframe(pd.DataFrame([{"계좌명": a, "종목수": sum(1 for s in data.get("stocks", []) if s.get("account")==a), "종목": ", ".join(f"{s['name']}({float(s['shares']):g})" for s in data.get("stocks", []) if s.get("account")==a) or "-"} for a in all_a]), use_container_width=True, hide_index=True)

with tabs[9]:
    st.subheader("📅 월별 전체 자산 & 배당금 기록")
    st.write(f"현재 전체 자산: **{format_eok_krw(calc['total_asset_krw'])}**")
    m_ch = [f"{y%100:02d}/{m:02d}" for y in range(2026, 2031) for m in range(1, 13) if not (y == 2026 and m < 12)]
    cur_ym = f"{datetime.now().year%100:02d}/{datetime.now().month:02d}"
    with st.form("m_snap"):
        ms = st.selectbox("년/월", m_ch, index=m_ch.index(cur_ym) if cur_ym in m_ch else 0)
        di = st.text_input("해당 월 배당금 (원 단위, 미기록 시 공백)")
        if st.form_submit_button("💾 월별 기록 저장", type="primary"):
            dv = parse_krw_amount(di) if di.strip() else None
            hist = data.setdefault("monthly_history", [])
            hit = next((h for h in hist if h.get("month") == ms), None)
            if hit:
                hit["total_krw"] = int(calc["total_asset_krw"])
                if dv is not None: hit["dividend_krw"] = dv
            else:
                hist.append({"month": ms, "total_krw": int(calc["total_asset_krw"]), "dividend_krw": dv})
            data["monthly_history"] = compact_monthly_history(hist)
            st.success(persist_portfolio_state(data)); st.rerun()
    st.download_button("📥 portfolio_data.json 백업 다운로드", json.dumps(data, ensure_ascii=False, indent=2), "portfolio_data.json", "application/json", use_container_width=True)
