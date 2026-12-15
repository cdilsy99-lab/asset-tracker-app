직전 답변에서 수정된 함수 1개(render_actual_dividend_ledger_chart)만 부분 코드로 드렸는데, 그 코드만 app.py에 덮어쓰셨다면 나머지 1,200줄 이상의 전체 기능이 사라지게 됩니다.
모든 기존 기능(10개 탭, 실시간 시세·환율·배당 수집, 리밸런싱, 은퇴 시뮬레이터, 세금 계산기, GitHub 클라우드 동기화 등)을 100% 그대로 유지하면서, 방금 개선한 만 원 단위 + 막대 위 숫자 라벨 + 여유 있는 막대 폭/상단 여백까지 모두 반영한 app.py 전체 완성본입니다.
적용 방법
 * 아래 코드 우측 상단의 복사(Copy) 버튼을 누릅니다.
 * GitHub의 app.py 편집 화면에서 기존 내용을 전체 선택(Ctrl+A → Delete)한 뒤 복사한 전체 코드를 붙여넣고 Commit changes를 눌러주세요.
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

LOCAL_TARGET_DIR = r"C:\자산관리"
LOCAL_DATA_FILE = os.path.join(LOCAL_TARGET_DIR, "portfolio_data.json") if os.name == "nt" else "portfolio_data.json"

DEFAULT_PORTFOLIO = {
    "meta": {
        "baseline_date": "2026-12-11",
        "baseline_month": "26/12",
        "fx_usd_krw": 1325.955,
        "notes": "위례 롯데캐슬 6403동 12층 추정 시세 17.20억 원, CMA-RP 32,528,956원, GLDM 120주 및 계좌별 상세 분리 반영",
        "accounts_split_v1": True,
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
    "monthly_history": [
        {"month": "26/12", "total_krw": 2997187501, "dividend_krw": None}
    ],
    "dividend_tracking": {},
    "target_weights": {},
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
    "유안타증권 (일반 - 본인)",
    "유안타증권 (일반 - 배우자)",
    "유안타증권 (ISA)",
    "유안타증권 (RIA)",
    "하나증권 (일반)",
    "한국투자증권 (일반)",
    "한국증권금융 (우리사주)",
    "삼성증권 (일반)",
    "삼성증권 (ISA)",
    "미래에셋 (연금저축)",
    "한국투자 (IRP)",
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


def migrate_split_accounts(data: dict) -> dict:
    meta = data.setdefault("meta", {})
    if meta.get("accounts_split_v1"):
        return data

    stocks = data.get("stocks", [])
    new_stocks = []
    migrated = False

    for s in stocks:
        ticker = (s.get("ticker") or "").upper()
        acc = (s.get("account") or "").strip()
        cur_price = float(s.get("price", 0))
        existing_avg = float(s.get("avg_price", s.get("avg_cost", 0)) or 0)

        if ticker == "069500.KS" and ("+" in acc or ("ISA" in acc and "RIA" in acc)):
            p = cur_price if cur_price > 0 else 78885
            new_stocks.extend([
                {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 564, "price": p, "avg_price": 74542.0, "currency": "KRW", "account": "유안타증권 (ISA)"},
                {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 1883, "price": p, "avg_price": 61299.0, "currency": "KRW", "account": "유안타증권 (일반 - 본인)"},
                {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 427, "price": p, "avg_price": 117332.0, "currency": "KRW", "account": "유안타증권 (RIA)"},
                {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 9, "price": p, "avg_price": 75578.0, "currency": "KRW", "account": "하나증권 (일반)"},
            ])
            migrated = True
            continue

        if ticker == "000660.KS" and ("+" in acc or "우리사주" in acc):
            p = cur_price if cur_price > 0 else 1165000
            new_stocks.extend([
                {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 174, "price": p, "avg_price": 297310.34, "currency": "KRW", "account": "하나증권 (일반)"},
                {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 9, "price": p, "avg_price": 26463.33, "currency": "KRW", "account": "한국투자증권 (일반)"},
                {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 52, "price": p, "avg_price": 0.0, "is_free_grant": True, "currency": "KRW", "account": "한국증권금융 (우리사주)"},
            ])
            migrated = True
            continue

        if ticker == "SCHD" and float(s.get("shares", 0)) == 8900 and "배우자" not in acc:
            p = cur_price if cur_price > 0 else 34.35
            new_stocks.extend([
                {"ticker": "SCHD", "name": "SCHD", "market": "US", "shares": 4450, "price": p, "avg_price": existing_avg, "currency": "USD", "account": "유안타증권 (일반 - 본인)"},
                {"ticker": "SCHD", "name": "SCHD", "market": "US", "shares": 4450, "price": p, "avg_price": existing_avg, "currency": "USD", "account": "유안타증권 (일반 - 배우자)"},
            ])
            migrated = True
            continue

        if acc == "유안타증권 (일반)":
            s["account"] = "유안타증권 (일반 - 본인)"
        if "avg_price" not in s:
            s["avg_price"] = existing_avg
        new_stocks.append(s)

    if migrated:
        data["stocks"] = new_stocks
    meta["accounts_split_v1"] = True
    return data


def sanitize_portfolio_accounts(data: dict) -> dict:
    migrate_split_accounts(data)
    for s in data.get("stocks", []):
        acc = (s.get("account") or "").strip()
        if acc.isdigit():
            s["account"] = "미지정 계좌"
        if "avg_price" not in s:
            s["avg_price"] = float(s.get("avg_cost", 0) or 0)
    customs = data.get("custom_accounts", [])
    data["custom_accounts"] = [c.strip() for c in customs if is_valid_account_name(c)]
    if "dividend_tracking" not in data or not isinstance(data["dividend_tracking"], dict):
        data["dividend_tracking"] = {}
    if "target_weights" not in data or not isinstance(data["target_weights"], dict):
        data["target_weights"] = {}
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

    st.session_state["portfolio_data"] = sanitize_portfolio_accounts(json.loads(json.dumps(DEFAULT_PORTFOLIO)))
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
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=1d&interval=1m"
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
            pts = [
                (datetime.fromtimestamp(ts, tz=timezone.utc), float(c))
                for ts, c in zip(timestamps, closes)
                if c is not None and float(c) > 0
            ]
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
                "1M": (latest_p - p_1m) / p_1m * 100 if p_1m else 0.0,
                "3M": (latest_p - p_3m) / p_3m * 100 if p_3m else 0.0,
                "YTD": (latest_p - p_ytd) / p_ytd * 100 if p_ytd else 0.0,
                "1Y": (latest_p - p_1y) / p_1y * 100 if p_1y else 0.0,
            }
    except Exception:
        return {}


def compute_benchmark_and_portfolio_returns(data: dict, fx_rate: float) -> dict:
    weighted_sums = {"1M": 0.0, "3M": 0.0, "YTD": 0.0, "1Y": 0.0}
    weight_totals = {"1M": 0.0, "3M": 0.0, "YTD": 0.0, "1Y": 0.0}

    cost_stock_rows = []
    total_cost_krw = 0
    total_eval_with_cost_krw = 0

    for s in data.get("stocks", []):
        ticker = (s.get("ticker") or "").strip()
        shares = float(s.get("shares", 0))
        price = float(s.get("price", 0))
        avg_p = float(s.get("avg_price", 0) or 0)
        is_free_grant = bool(s.get("is_free_grant", False))
        curr = s.get("currency", "USD").upper()
        fx_mult = fx_rate if curr == "USD" else 1.0

        eval_krw = round(shares * price * fx_mult)
        if eval_krw > 0 and ticker:
            rets = fetch_ticker_period_returns(ticker)
            for k in ["1M", "3M", "YTD", "1Y"]:
                if k in rets:
                    weighted_sums[k] += rets[k] * eval_krw
                    weight_totals[k] += eval_krw

        if (avg_p > 0 or is_free_grant) and shares > 0:
            cost_krw = round(shares * avg_p * fx_mult)
            pnl_krw = eval_krw - cost_krw
            ret_pct = ((price - avg_p) / avg_p * 100) if avg_p > 0 else 100.0
            total_cost_krw += cost_krw
            total_eval_with_cost_krw += eval_krw
            cost_stock_rows.append({
                "종목명": f"{s.get('name', ticker)} [{s.get('account', '')}]",
                "매입단가": f"${avg_p:,.2f}" if curr == "USD" else f"{avg_p:,.0f}원",
                "현재단가": f"${price:,.2f}" if curr == "USD" else f"{price:,.0f}원",
                "수익률": f"{ret_pct:+.1f}%" if avg_p > 0 else "무상출연",
                "평가손익(원)": f"{pnl_krw:+,}원",
            })

    port_rets = {
        k: (weighted_sums[k] / weight_totals[k]) if weight_totals[k] > 0 else None
        for k in ["1M", "3M", "YTD", "1Y"]
    }
    sp500_rets = fetch_ticker_period_returns("^GSPC")
    kospi_rets = fetch_ticker_period_returns("^KS11")

    actual_total_pnl = total_eval_with_cost_krw - total_cost_krw
    actual_total_pct = (actual_total_pnl / total_cost_krw * 100) if total_cost_krw > 0 else 0.0

    return {
        "port_rets": port_rets,
        "sp500_rets": sp500_rets,
        "kospi_rets": kospi_rets,
        "cost_stock_rows": cost_stock_rows,
        "actual_total_pnl": actual_total_pnl,
        "actual_total_pct": actual_total_pct,
    }


def analyze_portfolio_pros_cons(calc: dict) -> tuple:
    strengths = []
    weaknesses = []

    total_asset = calc["total_asset_krw"] or 1
    stock_total = calc["stock_total_krw"] or 1
    re_pct = calc["re_total_krw"] / total_asset * 100
    cash_pct = calc["cash_total_krw"] / total_asset * 100
    us_stock_pct = calc["us_total_krw"] / stock_total * 100

    ticker_agg = {}
    for r in calc["stock_rows"]:
        tk = r["티커"]
        entry = ticker_agg.setdefault(tk, {"종목명": r["종목명"], "티커": tk, "원화환산액": 0})
        entry["원화환산액"] += r["원화환산액"]

    agg_rows = sorted(ticker_agg.values(), key=lambda x: x["원화환산액"], reverse=True)
    for ar in agg_rows:
        ar["비중(%)"] = round(ar["원화환산액"] / stock_total * 100, 1)

    top1 = agg_rows[0] if agg_rows else None
    top2_sum_pct = sum(r["비중(%)"] for r in agg_rows[:2]) if len(agg_rows) >= 2 else 0.0

    div_tickers = {"SCHD", "DGRO", "VIG", "O", "ABBV", "XOM", "PG", "458730.KS"}
    div_krw = sum(r["원화환산액"] for r in agg_rows if r["티커"].upper() in div_tickers)
    div_pct = div_krw / stock_total * 100

    index_tickers = {"VOO", "IVV", "069500.KS", "360750.KS"}
    index_krw = sum(r["원화환산액"] for r in agg_rows if r["티커"].upper() in index_tickers)
    index_pct = index_krw / stock_total * 100

    gold_krw = sum(r["원화환산액"] for r in agg_rows if "GLDM" in r["티커"].upper() or "411060" in r["티커"])
    gold_pct = gold_krw / stock_total * 100

    if div_pct >= 30:
        strengths.append(f"**안정적 배당성장 현금흐름:** 주식 내 배당주·배당 ETF 비중이 **{div_pct:.1f}%**로 하락장 방어력과 꾸준한 현금 인컴이 우수합니다.")
    if index_pct >= 15:
        strengths.append(f"**대표 지수 코어 확보:** S&P 500 및 KOSPI 200 지수 추종 비중이 **{index_pct:.1f}%**로 장기 시장 수익률 추종 기반이 탄탄합니다.")
    if 45 <= us_stock_pct <= 75:
        strengths.append(f"**균형 잡힌 한·미 통화 분산:** 미국 주식({us_stock_pct:.1f}%)과 국내 주식({100 - us_stock_pct:.1f}%)이 균형을 이루어 환율 변동 리스크를 완충합니다.")
    if gold_pct > 0 or calc["cash_total_krw"] > 0:
        strengths.append(f"**안전판(현금·금) 확보:** CMA 현금({calc['cash_total_krw']/1e4:,.0f}만 원)과 금 ETF(GLDM)를 함께 보유해 급락 시 추가 매수 여력을 갖추고 있습니다.")

    if top2_sum_pct >= 45 and len(agg_rows) >= 2:
        weaknesses.append(f"**상위 2개 종목 집중도 높음:** {agg_rows[0]['종목명']}({agg_rows[0]['비중(%)']}%)과 {agg_rows[1]['종목명']}({agg_rows[1]['비중(%)']}%) 합산 비중이 **{top2_sum_pct:.1f}%**로 특정 테마·반도체 업황 변동에 민감합니다.")
    elif top1 and top1["비중(%)"] >= 28:
        weaknesses.append(f"**단일 종목 편중 주의:** {top1['종목명']} 비중이 **{top1['비중(%)']}%**로 높아 주기적 리밸런싱 점검이 필요합니다.")

    if re_pct >= 55:
        weaknesses.append(f"**부동산 자산 편중 ({re_pct:.1f}%):** 전체 순자산 중 부동산 비중이 절반을 넘어 유동화 속도가 제한적입니다.")
    if cash_pct < 3.0:
        weaknesses.append(f"**현금성 유동성 비중 낮음 ({cash_pct:.1f}%):** 전체 자산 대비 CMA 현금 비중이 3% 미만이라 대규모 조정장 대응 여력이 다소 타이트합니다.")

    if not strengths:
        strengths.append("**다계좌 절세 구조화:** 일반·ISA·RIA 및 부부 증여 계좌로 자산을 분산해 세후 수익률 극대화 구조를 갖추었습니다.")
    if not weaknesses:
        weaknesses.append("**목표 비중 정기 점검 권장:** 현재 자산 배분이 안정적이며 분기별 리밸런싱으로 현 수준을 유지하는 것이 좋습니다.")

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


def classify_dividend_events(events_list: list) -> list:
    if not events_list:
        return []

    sorted_evs = sorted(events_list, key=lambda x: x.get("ts", 0))
    n = len(sorted_evs)

    month_counts = {}
    for ev in sorted_evs:
        m = int(ev.get("month", 0))
        if 1 <= m <= 12:
            month_counts[m] = month_counts.get(m, 0) + 1
    regular_months = {m for m, cnt in month_counts.items() if cnt >= 2}

    ym_groups = {}
    for idx, ev in enumerate(sorted_evs):
        ym = (int(ev.get("year", 0)), int(ev.get("month", 0)))
        ym_groups.setdefault(ym, []).append(idx)

    duplicate_special_indices = set()
    for ym, idxs in ym_groups.items():
        if len(idxs) > 1:
            all_dps = [float(e.get("dps", 0)) for e in sorted_evs if float(e.get("dps", 0)) > 0]
            ref_med = statistics.median(all_dps) if all_dps else 0.0
            best_idx = min(idxs, key=lambda i: abs(float(sorted_evs[i].get("dps", 0)) - ref_med))
            for i in idxs:
                if i != best_idx:
                    duplicate_special_indices.add(i)

    enriched = []
    for idx, ev in enumerate(sorted_evs):
        ev_copy = dict(ev)
        dps = float(ev_copy.get("dps", 0))
        mo = int(ev_copy.get("month", 0))

        neighbors = [
            float(sorted_evs[j].get("dps", 0))
            for j in range(max(0, idx - 4), min(n, idx + 3))
            if j != idx and j not in duplicate_special_indices and float(sorted_evs[j].get("dps", 0)) > 0
        ]
        local_med = statistics.median(neighbors) if neighbors else dps

        is_special = False
        reason = "정규 주기 배당"

        if idx in duplicate_special_indices:
            is_special = True
            reason = "동일 월 추가 특별배당"
        elif local_med > 0 and dps >= local_med * 1.60:
            is_special = True
            reason = f"평상시 대비 +{((dps / local_med) - 1) * 100:.0f}% 급등(특별배당)"
        elif len(regular_months) >= 2 and mo not in regular_months and n >= 4:
            is_special = True
            reason = f"비정기 월({mo}월) 수시/특별배당"

        ev_copy["div_type"] = "특별" if is_special else "정기"
        ev_copy["div_reason"] = reason
        enriched.append(ev_copy)

    return enriched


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

    events_list = classify_dividend_events(events_list)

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
    seen_tickers = set()
    success_cnt = 0
    for s in data.get("stocks", []):
        ticker = (s.get("ticker") or "").strip()
        if not ticker or ticker in seen_tickers:
            continue
        seen_tickers.add(ticker)
        res = fetch_official_dividend_history(ticker)
        if res.get("history") or res.get("upcoming_ex_date"):
            res["name"] = s.get("name", ticker)
            res["currency"] = s.get("currency", "USD")
            tracking[ticker] = res
            success_cnt += 1
    return success_cnt, len(seen_tickers)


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
        avg_p = float(item.get("avg_price", 0) or 0)
        is_free_grant = bool(item.get("is_free_grant", False))

        if item.get("currency", "USD").upper() == "USD":
            usd_val = shares * price
            krw_val = round(usd_val * fx_rate)
            cost_krw = round(shares * avg_p * fx_rate)
            us_total_usd += usd_val
            us_total_krw += krw_val
            price_text = f"${price:,.2f}"
            cost_text = f"${avg_p:,.2f}" if avg_p > 0 else "-"
        else:
            krw_val = round(shares * price)
            cost_krw = round(shares * avg_p)
            kr_total_krw += krw_val
            price_text = f"{price:,.0f}원"
            cost_text = "0원 (무상출연)" if is_free_grant else (f"{avg_p:,.0f}원" if avg_p > 0 else "-")

        if avg_p > 0 or is_free_grant:
            pnl_text = f"{krw_val - cost_krw:+,}원"
            ret_text = f"{(price - avg_p) / avg_p * 100:+.1f}%" if avg_p > 0 else "무상출연"
        else:
            pnl_text = "-"
            ret_text = "-"

        acc_label = (item.get("account") or "미지정 계좌").strip()
        acc_entry = account_summary.setdefault(acc_label, {"계좌명": acc_label, "평가금액": 0, "종목수": 0, "보유종목": []})
        acc_entry["평가금액"] += krw_val
        acc_entry["종목수"] += 1
        acc_entry["보유종목"].append(f"{item.get('name', item.get('ticker', ''))}({shares:g}주)")

        stock_rows.append({
            "종목명": item.get("name", ""),
            "티커": item.get("ticker", ""),
            "시장": "미국" if item.get("currency", "USD").upper() == "USD" else "국내",
            "보유계좌": acc_label,
            "보유수량": shares,
            "매입단가": cost_text,
            "현재단가": price_text,
            "수익률": ret_text,
            "평가손익": pnl_text,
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
        "us_total_usd": us_total_usd,
        "us_total_krw": us_total_krw,
        "kr_total_krw": kr_total_krw,
        "stock_total_krw": stock_total_krw,
        "re_total_krw": re_total_krw,
        "cash_total_krw": cash_total_krw,
        "total_asset_krw": total_asset_krw,
    }


def get_top5_stocks_by_weight(data: dict, fx_rate: float) -> list:
    grouped = {}
    for s in data.get("stocks", []):
        ticker = (s.get("ticker") or "").strip()
        if not ticker:
            continue
        shares = float(s.get("shares", 0))
        price = float(s.get("price", 0))
        curr = s.get("currency", "USD").upper()
        krw_val = round(shares * price * fx_rate) if curr == "USD" else round(shares * price)
        if ticker not in grouped:
            grouped[ticker] = {
                "ticker": ticker,
                "name": s.get("name", ticker),
                "currency": curr,
                "shares": shares,
                "price": price,
                "total_krw": krw_val,
            }
        else:
            grouped[ticker]["shares"] += shares
            grouped[ticker]["total_krw"] += krw_val
    return sorted(grouped.values(), key=lambda x: x["total_krw"], reverse=True)[:5]


def format_dps_value(val: float, currency: str) -> str:
    if val is None or val <= 0:
        return "-"
    if currency.upper() == "USD":
        return f"${val:,.4f}"
    return f"{val:,.0f}원"


def get_ttm_dps_breakdown(data: dict) -> dict:
    div_tracking = data.get("dividend_tracking", {})
    now = datetime.now()
    cutoff_abs_month = (now.year * 12 + now.month) - 11
    result = {}

    for ticker, t_info in div_tracking.items():
        hist = classify_dividend_events(t_info.get("history", []))
        recent_evs = [
            ev for ev in hist
            if (int(ev.get("year", 0)) * 12 + int(ev.get("month", 0))) >= cutoff_abs_month
        ]
        if not recent_evs and hist:
            prev_yr = now.year - 1
            recent_evs = [ev for ev in hist if int(ev.get("year", 0)) == prev_yr]

        reg_sum = sum(float(ev.get("dps", 0)) for ev in recent_evs if ev.get("div_type") != "특별")
        spc_sum = sum(float(ev.get("dps", 0)) for ev in recent_evs if ev.get("div_type") == "특별")
        result[ticker] = {
            "total": reg_sum + spc_sum,
            "regular": reg_sum,
            "special": spc_sum,
        }
    return result


def get_ttm_dps_map(data: dict, regular_only: bool = False) -> dict:
    bd = get_ttm_dps_breakdown(data)
    key = "regular" if regular_only else "total"
    return {tk: info[key] for tk, info in bd.items()}


def compute_current_after_tax_dividend_krw(
    data: dict,
    fx_rate: float,
    isa_tax_free_limit: int = 2_000_000,
    regular_only: bool = False,
) -> tuple:
    div_tracking = data.get("dividend_tracking", {})
    stocks = data.get("stocks", [])
    if not div_tracking or not stocks:
        return 0, 0

    ttm_dps_map = get_ttm_dps_map(data, regular_only=regular_only)
    acc_gross = {}
    for s in stocks:
        ticker = (s.get("ticker") or "").strip()
        shares = float(s.get("shares", 0))
        curr = s.get("currency", "USD").upper()
        fx_mult = fx_rate if curr == "USD" else 1.0
        ttm_dps = ttm_dps_map.get(ticker, 0.0)
        gross_krw = round(shares * ttm_dps * fx_mult)
        acc = (s.get("account") or "미지정 계좌").strip()
        acc_gross[acc] = acc_gross.get(acc, 0) + gross_krw

    total_gross = 0
    total_net = 0
    for acc, gross in acc_gross.items():
        total_gross += gross
        acc_u = acc.upper()
        if any(k in acc_u for k in ["연금", "IRP", "RIA", "DC", "DB"]):
            tax = 0
        elif "ISA" in acc_u:
            tax = round(max(0, gross - isa_tax_free_limit) * 0.099)
        else:
            tax = round(gross * 0.154)
        total_net += (gross - tax)

    return total_gross, total_net


def compute_weighted_dividend_growth_rate(data: dict, fx_rate: float) -> tuple:
    div_tracking = data.get("dividend_tracking", {})
    stocks = data.get("stocks", [])
    if not div_tracking or not stocks:
        return 7.0, []

    val_by_ticker = {}
    name_by_ticker = {}
    for s in stocks:
        tk = (s.get("ticker") or "").strip()
        if not tk:
            continue
        shares = float(s.get("shares", 0))
        price = float(s.get("price", 0))
        curr = s.get("currency", "USD").upper()
        krw_val = round(shares * price * fx_rate) if curr == "USD" else round(shares * price)
        val_by_ticker[tk] = val_by_ticker.get(tk, 0) + krw_val
        name_by_ticker[tk] = s.get("name", tk)

    cur_year = datetime.now().year
    weighted_cagr_sum = 0.0
    total_weight_krw = 0
    detail_rows = []

    for tk, eval_krw in sorted(val_by_ticker.items(), key=lambda x: x[1], reverse=True):
        if eval_krw <= 0 or tk not in div_tracking:
            continue
        hist = classify_dividend_events(div_tracking[tk].get("history", []))
        if not hist:
            continue

        yr_totals = {}
        for ev in hist:
            y = int(ev.get("year", 0))
            if 0 < y < cur_year and ev.get("div_type") != "특별":
                yr_totals[y] = yr_totals.get(y, 0.0) + float(ev.get("dps", 0))

        valid_years = sorted([y for y, amt in yr_totals.items() if amt > 0])
        if len(valid_years) < 2:
            continue

        start_y, end_y = valid_years[0], valid_years[-1]
        span = end_y - start_y
        if span <= 0:
            continue

        cagr_pct = ((yr_totals[end_y] / yr_totals[start_y]) ** (1.0 / span) - 1.0) * 100.0
        clamped_cagr = max(-10.0, min(25.0, cagr_pct))

        weighted_cagr_sum += clamped_cagr * eval_krw
        total_weight_krw += eval_krw
        detail_rows.append({
            "종목명": name_by_ticker.get(tk, tk),
            "티커": tk,
            "산출기간(정기배당 기준)": f"{start_y}~{end_y}년 ({span}년)",
            "연평균 배당성장률(CAGR)": f"{cagr_pct:+.2f}%",
            "평가금액(원)": eval_krw,
        })

    if total_weight_krw <= 0:
        return 7.0, []

    weighted_avg = round(weighted_cagr_sum / total_weight_krw, 1)
    for r in detail_rows:
        r["가중치(비중)"] = f"{r['평가금액(원)'] / total_weight_krw * 100:.1f}%"
        r["평가금액(원)"] = f"{r['평가금액(원)']:,}원"

    return max(0.0, min(15.0, weighted_avg)), detail_rows


def render_monthly_dividend_calendar(data: dict, fx_rate: float) -> None:
    st.divider()
    st.markdown("#### 4) 📅 연간 배당 현금흐름 지도 (최근 12개월 공시 기준 · 정기 vs ⭐ 특별 배당)")
    st.caption("현재 보유 수량을 기준으로 최근 12개월 공시 배당을 1월~12월에 배치하여 연간 예상 배당 패턴을 보여줍니다. (해가 바뀌어도 최근 12개월 기준 유지)")

    div_tracking = data.get("dividend_tracking", {})
    stocks = data.get("stocks", [])
    if not div_tracking or not stocks:
        st.info("상단의 **'📡 공식 배당 기록 자동 수집 실행'** 버튼을 누르면 1월~12월 배당 캘린더가 자동으로 생성됩니다.")
        return

    now = datetime.now()
    cutoff_abs_month = (now.year * 12 + now.month) - 11

    def get_net_multiplier(acc_name: str) -> float:
        acc_u = str(acc_name).upper()
        if any(k in acc_u for k in ["연금", "IRP", "RIA", "DC", "DB"]):
            return 1.0
        elif "ISA" in acc_u:
            return 1.0 - 0.099
        return 1.0 - 0.154

    monthly_reg = {m: 0 for m in range(1, 13)}
    monthly_spc = {m: 0 for m in range(1, 13)}
    monthly_stock_map = {m: {} for m in range(1, 13)}
    special_events_log = []

    for s in stocks:
        tk = (s.get("ticker") or "").strip()
        if tk not in div_tracking:
            continue
        hist = classify_dividend_events(div_tracking[tk].get("history", []))
        if not hist:
            continue

        shares = float(s.get("shares", 0))
        curr = s.get("currency", "USD").upper()
        fx_mult = fx_rate if curr == "USD" else 1.0
        net_mult = get_net_multiplier(s.get("account", ""))
        name = s.get("name", tk)
        acc = (s.get("account") or "").strip()

        recent_evs = [
            ev for ev in hist
            if (int(ev.get("year", 0)) * 12 + int(ev.get("month", 0))) >= cutoff_abs_month
        ]
        if not recent_evs:
            prev_y = now.year - 1
            recent_evs = [ev for ev in hist if int(ev.get("year", 0)) == prev_y]

        for ev in recent_evs:
            p_dt = str(ev.get("pay_date", ""))
            pay_month = None
            if len(p_dt) >= 7 and p_dt[4] == "-" and p_dt[5:7].isdigit():
                m_cand = int(p_dt[5:7])
                if 1 <= m_cand <= 12:
                    pay_month = m_cand
            if pay_month is None:
                pay_month = int(ev.get("month", 1))

            net_krw = round(shares * float(ev.get("dps", 0)) * fx_mult * net_mult)
            if net_krw <= 0:
                continue

            is_spc = ev.get("div_type") == "특별"
            if is_spc:
                monthly_spc[pay_month] += net_krw
                label_key = f"⭐{name}[특별]"
                special_events_log.append({
                    "종목명": name,
                    "계좌": acc,
                    "배당락일": ev.get("ex_div_date", "-"),
                    "지급일": p_dt,
                    "1주당 배당금": format_dps_value(float(ev.get("dps", 0)), curr),
                    "세후 수령액": f"{net_krw:,}원",
                    "판별 사유": ev.get("div_reason", "비정기 특별배당"),
                })
            else:
                monthly_reg[pay_month] += net_krw
                label_key = name

            monthly_stock_map[pay_month][label_key] = monthly_stock_map[pay_month].get(label_key, 0) + net_krw

    tot_reg_year = sum(monthly_reg.values())
    tot_spc_year = sum(monthly_spc.values())
    total_year_net = tot_reg_year + tot_spc_year

    if total_year_net <= 0:
        st.info("최근 12개월 내 배당 지급 이력이 확인되지 않았습니다.")
        return

    c_m1, c_m2, c_m3 = st.columns(3)
    c_m1.metric(
        "연간 정기 배당금 (세후)",
        f"{tot_reg_year:,.0f} 원",
        f"월 평균 {round(tot_reg_year / 12):,}원 (지속 현금흐름)",
    )
    c_m2.metric(
        "연간 ⭐ 특별 배당금 (세후)",
        f"{tot_spc_year:,.0f} 원",
        f"전체 배당 중 {tot_spc_year / total_year_net * 100:.1f}% (일회성/비정기)" if tot_spc_year > 0 else "최근 12개월 특별배당 없음",
    )
    active_months = sum(1 for m in range(1, 13) if (monthly_reg[m] + monthly_spc[m]) > 0)
    c_m3.metric("배당 유입 개월 수", f"연간 {active_months}개월 유입", "월배당주+분기배당주 조합")

    months_lbl = [f"{m}월" for m in range(1, 13)]
    reg_man = [round(monthly_reg[m] / 1e4, 1) for m in range(1, 13)]
    spc_man = [round(monthly_spc[m] / 1e4, 1) for m in range(1, 13)]
    tot_man_labels = [
        f"{(reg_man[i] + spc_man[i]):,.1f}만" if (reg_man[i] + spc_man[i]) > 0 else ""
        for i in range(12)
    ]
    max_cal_man = max([reg_man[i] + spc_man[i] for i in range(12)] + [10.0])

    fig_cal = go.Figure()
    fig_cal.add_trace(go.Bar(
        x=months_lbl,
        y=reg_man,
        name="정기 배당 (만 원)",
        marker_color="#0ea5e9",
        text=tot_man_labels if tot_spc_year <= 0 else None,
        textposition="outside",
        hovertemplate="%{x}<br>정기 배당: %{y:,.1f}만 원<extra></extra>",
    ))
    if tot_spc_year > 0:
        fig_cal.add_trace(go.Bar(
            x=months_lbl,
            y=spc_man,
            name="⭐ 특별 배당 (만 원)",
            marker_color="#f59e0b",
            text=tot_man_labels,
            textposition="outside",
            hovertemplate="%{x}<br>특별 배당: %{y:,.1f}만 원<extra></extra>",
        ))
    fig_cal.update_layout(
        barmode="stack",
        height=320,
        xaxis=dict(title="지급 월 (1월 ~ 12월)"),
        yaxis=dict(
            title="세후 예상 배당금 (만 원)",
            range=[0, max_cal_man * 1.2],
            ticksuffix="만",
            tickformat=",.0f",
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(t=35, b=20, l=20, r=20),
    )
    st.plotly_chart(fig_cal, use_container_width=True)

    if special_events_log:
        with st.expander(f"⭐ 감지된 특별(비정기) 배당 상세 내역 ({len(special_events_log)}건)", expanded=False):
            st.dataframe(pd.DataFrame(special_events_log), use_container_width=True, hide_index=True)

    cal_rows = []
    for m in range(1, 13):
        reg_amt = monthly_reg[m]
        spc_amt = monthly_spc[m]
        tot_amt = reg_amt + spc_amt
        pct = (tot_amt / total_year_net * 100) if total_year_net > 0 else 0.0
        sorted_st = sorted(monthly_stock_map[m].items(), key=lambda x: x[1], reverse=True)
        breakdown = ", ".join([f"{k}({v/1e4:,.1f}만)" for k, v in sorted_st]) if sorted_st else "-"
        cal_rows.append({
            "지급 월": f"{m}월",
            "정기 배당(세후)": f"{reg_amt:,}원",
            "⭐ 특별 배당(세후)": f"{spc_amt:,}원" if spc_amt > 0 else "-",
            "합계(세후)": f"{tot_amt:,}원",
            "연간 비중": f"{pct:.1f}%",
            "해당 월 지급 종목 내역": breakdown,
        })

    st.dataframe(pd.DataFrame(cal_rows), use_container_width=True, hide_index=True)


def render_actual_dividend_ledger_chart(data: dict) -> None:
    st.divider()
    st.markdown("#### 5) 📈 연도별 실제 수령 배당금 & 연간 누적 실적 (실제 입금 장부)")
    st.caption("**'📅 월별 자산·배당 기록'** 탭에 누적된 실제 배당금 입금 내역을 연도별로 집계합니다. 해가 바뀌면 선택한 연도의 1월부터 새로 누적됩니다.")

    history_map = {h["month"]: h for h in data.get("monthly_history", [])}
    avail_years = sorted({
        (2000 + int(m.split("/")[0]) if int(m.split("/")[0]) < 100 else int(m.split("/")[0]))
        for m in history_map.keys()
        if "/" in m and m.split("/")[0].isdigit()
    } | {2026, 2027, datetime.now().year})

    default_yr = 2027 if 2027 in avail_years else avail_years[-1]
    sel_yr = st.selectbox(
        "조회 연도 선택",
        avail_years,
        index=avail_years.index(default_yr),
        format_func=lambda y: f"{y}년 실제 수령 배당 실적",
        key="actual_div_year_sel",
    )

    yr_prefix = f"{sel_yr % 100:02d}"
    months_yr = [f"{yr_prefix}/{m:02d}" for m in range(1, 13)]
    div_m_man, div_c_man, bar_labels, cum = [], [], [], 0

    for m in months_yr:
        h = history_map.get(m)
        if h and h.get("dividend_krw") is not None:
            d_val = int(h["dividend_krw"])
            cum += d_val
            d_man = round(d_val / 10_000, 1)
            c_man = round(cum / 10_000, 1)
            div_m_man.append(d_man)
            div_c_man.append(c_man)
            bar_labels.append(f"{d_man:,.1f}만" if d_val > 0 else "0")
        else:
            div_m_man.append(None)
            div_c_man.append(None)
            bar_labels.append("")

    valid_c = [v for v in div_c_man if v is not None]
    y_upper = (max(valid_c) * 1.25) if (valid_c and max(valid_c) > 0) else 100.0

    fig_div = go.Figure()
    fig_div.add_trace(go.Bar(
        x=months_yr,
        y=div_m_man,
        name="월별 실제 수령액 (만 원)",
        marker_color="#2563eb",
        width=0.45,
        text=bar_labels,
        textposition="outside",
        hovertemplate="%{x}<br>월 수령액: %{y:,.1f}만 원<extra></extra>",
    ))
    fig_div.add_trace(go.Scatter(
        x=months_yr,
        y=div_c_man,
        name="연간 누적 수령액 (만 원)",
        mode="lines+markers",
        line=dict(color="#dc2626", width=3),
        marker=dict(size=8),
        yaxis="y2",
        hovertemplate="%{x}<br>연간 누적: %{y:,.1f}만 원<extra></extra>",
    ))
    fig_div.update_layout(
        height=340,
        bargap=0.35,
        yaxis=dict(
            title="월별 배당금 (만 원)",
            range=[0, y_upper],
            ticksuffix="만",
            tickformat=",.0f",
        ),
        yaxis2=dict(
            title="연간 누적 배당금 (만 원)",
            overlaying="y",
            side="right",
            range=[0, y_upper],
            ticksuffix="만",
            tickformat=",.0f",
            showgrid=False,
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(t=40, b=20, l=20, r=20),
    )
    st.plotly_chart(fig_div, use_container_width=True)


def render_dividend_tax_analysis(data: dict, fx_rate: float) -> None:
    st.divider()
    st.markdown("#### 3) 🧾 계좌별 세후 예상 배당금 (정기·특별 분리) 및 부부 합산·개인별 종합과세(연 2,000만 원) 한도")
    st.caption("최근 12개월 공시 배당금(TTM)을 정기 배당과 특별 배당으로 나누어 집계하고, 계좌 유형별 세율 및 본인/배우자별 2,000만 원 한도 소진율을 계산합니다.")

    stocks = data.get("stocks", [])
    if not stocks:
        return

    ttm_bd = get_ttm_dps_breakdown(data)

    def classify_account(acc_name: str):
        acc = str(acc_name).upper()
        is_spouse = any(k in acc for k in ["배우자", "와이프", "SPOUSE"])
        owner = "배우자" if is_spouse else "본인"

        if any(k in acc for k in ["연금", "IRP", "RIA", "DC", "DB"]):
            return owner, "연금/RIA (과세이연)", 0.0, False
        elif "ISA" in acc:
            return owner, "ISA (분리과세)", 0.099, False
        elif "우리사주" in acc:
            return owner, "우리사주 (종합과세 대상)", 0.154, True
        else:
            return owner, f"{owner} 일반계좌 (종합과세 대상)", 0.154, True

    rows = []
    for s in stocks:
        ticker = (s.get("ticker") or "").strip()
        shares = float(s.get("shares", 0))
        curr = s.get("currency", "USD").upper()
        fx_mult = fx_rate if curr == "USD" else 1.0
        bd_info = ttm_bd.get(ticker, {"total": 0.0, "regular": 0.0, "special": 0.0})

        reg_krw = round(shares * bd_info["regular"] * fx_mult)
        spc_krw = round(shares * bd_info["special"] * fx_mult)
        gross_krw = reg_krw + spc_krw

        acc = (s.get("account") or "미지정 계좌").strip()
        owner, tax_type, tax_rate, is_subject = classify_account(acc)
        rows.append({
            "계좌": acc,
            "명의": owner,
            "과세구분": tax_type,
            "적용세율": tax_rate,
            "종합과세합산": is_subject,
            "정기배당금_원": reg_krw,
            "특별배당금_원": spc_krw,
            "연간배당금_원": gross_krw,
        })

    df_calc = pd.DataFrame(rows)
    if df_calc["연간배당금_원"].sum() <= 0:
        st.info("상단의 **'📡 공식 배당 기록 자동 수집 실행'** 버튼을 먼저 눌러주시면 계좌별 세후 예상 배당금과 종합과세 한도 게이지가 자동으로 계산됩니다.")
        return

    c_opt1, c_opt2, c_opt3 = st.columns(3)
    with c_opt1:
        isa_type = st.selectbox("ISA 비과세 한도 유형", ["일반형 (200만 원 비과세)", "서민·농어민형 (400만 원 비과세)"], index=0)
        isa_tax_free_limit = 2_000_000 if "일반형" in isa_type else 4_000_000
    with c_opt2:
        me_interest = st.number_input("본인 기타 이자소득 (예·적금 등 / 만 원)", min_value=0, value=0, step=50) * 10_000
    with c_opt3:
        sp_interest = st.number_input("배우자 기타 이자소득 (예·적금 등 / 만 원)", min_value=0, value=0, step=50) * 10_000

    acc_summary = (
        df_calc.groupby(["계좌", "명의", "과세구분", "적용세율", "종합과세합산"], as_index=False)[
            ["정기배당금_원", "특별배당금_원", "연간배당금_원"]
        ]
        .sum()
    )

    def calc_after_tax(row):
        gross = row["연간배당금_원"]
        if "ISA" in row["과세구분"]:
            taxable = max(0, gross - isa_tax_free_limit)
            tax = round(taxable * 0.099)
        else:
            tax = round(gross * row["적용세율"])
        return gross - tax, tax

    results = acc_summary.apply(calc_after_tax, axis=1)
    acc_summary["예상세후배당금"] = [r[0] for r in results]
    acc_summary["예상세금"] = [r[1] for r in results]

    total_gross = acc_summary["연간배당금_원"].sum()
    total_reg_gross = acc_summary["정기배당금_원"].sum()
    total_spc_gross = acc_summary["특별배당금_원"].sum()
    total_net = acc_summary["예상세후배당금"].sum()
    total_tax = acc_summary["예상세금"].sum()

    k1, k2, k3 = st.columns(3)
    k1.metric(
        "부부 합산 세전 예상 연배당금",
        f"{total_gross:,.0f} 원",
        f"정기 {total_reg_gross:,.0f}원 + ⭐특별 {total_spc_gross:,.0f}원",
    )
    k2.metric("부부 합산 세후 실제 수령액", f"{total_net:,.0f} 원", delta=f"-예상 세금 {total_tax:,.0f} 원", delta_color="inverse")
    k3.metric("월 평균 세후 현금흐름", f"{round(total_net / 12):,.0f} 원")

    st.markdown("##### 📊 개인별 금융소득종합과세(연 2,000만 원) 한도 게이지")
    TAX_LIMIT = 20_000_000
    g_me, g_sp = st.columns(2)

    with g_me:
        me_div = acc_summary.loc[(acc_summary["명의"] == "본인") & (acc_summary["종합과세합산"]), "연간배당금_원"].sum()
        me_total = me_div + me_interest
        me_ratio = me_total / TAX_LIMIT
        st.markdown(f"**👤 본인 명의 종합과세 합산:** `{me_total:,.0f}원` / 2,000만 원 (**{me_ratio * 100:.1f}%**)")
        st.progress(min(me_ratio, 1.0))
        if me_ratio >= 1.0:
            st.error(f"🚨 한도 {me_total - TAX_LIMIT:,.0f}원 초과 (종합소득세 합산·건보료 주의)")
        elif me_ratio >= 0.8:
            st.warning(f"⚠️ 주의 구간 — 잔여 한도: {TAX_LIMIT - me_total:,.0f}원")
        else:
            st.success(f"✅ 안전 구간 — 잔여 한도: {TAX_LIMIT - me_total:,.0f}원")

    with g_sp:
        sp_div = acc_summary.loc[(acc_summary["명의"] == "배우자") & (acc_summary["종합과세합산"]), "연간배당금_원"].sum()
        sp_total = sp_div + sp_interest
        sp_ratio = sp_total / TAX_LIMIT
        st.markdown(f"**👥 배우자 명의 종합과세 합산:** `{sp_total:,.0f}원` / 2,000만 원 (**{sp_ratio * 100:.1f}%**)")
        st.progress(min(sp_ratio, 1.0))
        if sp_ratio >= 1.0:
            st.error(f"🚨 한도 {sp_total - TAX_LIMIT:,.0f}원 초과 (종합소득세 합산·건보료 주의)")
        elif sp_ratio >= 0.8:
            st.warning(f"⚠️ 주의 구간 — 잔여 한도: {TAX_LIMIT - sp_total:,.0f}원")
        else:
            st.success(f"✅ 안전 구간 — 잔여 한도: {TAX_LIMIT - sp_total:,.0f}원")

    display_df = acc_summary.sort_values("연간배당금_원", ascending=False)[
        ["계좌", "명의", "과세구분", "정기배당금_원", "특별배당금_원", "예상세금", "예상세후배당금"]
    ].copy()
    display_df.columns = ["계좌명", "명의", "과세 유형", "정기배당(세전)", "⭐특별배당(세전)", "예상 세금(원)", "세후 수령액(원)"]
    for col_name in ["정기배당(세전)", "⭐특별배당(세전)", "예상 세금(원)", "세후 수령액(원)"]:
        display_df[col_name] = display_df[col_name].map(lambda x: f"{int(x):,}" if int(x) > 0 else "-")

    st.dataframe(display_df, use_container_width=True, hide_index=True)


def render_us_capital_gains_simulator(data: dict, fx_rate: float) -> None:
    st.subheader("🧾 해외주식 양도소득세(연 250만 원 비과세) & 손익통산 시뮬레이터")
    st.caption("일반 계좌 해외주식 매매차익은 연간 250만 원까지 기본공제(비과세)되며, 초과분에 대해서만 22%(지방소득세 포함) 양도소득세가 부과됩니다.")

    stocks = data.get("stocks", [])
    us_holdings = [
        s for s in stocks
        if (s.get("currency") or "").upper() == "USD"
        and float(s.get("shares", 0)) > 0
        and float(s.get("avg_price", 0)) > 0
        and not any(k in str(s.get("account", "")).upper() for k in ["ISA", "연금", "IRP"])
    ]

    if not us_holdings:
        st.info("매수 평단가가 입력된 일반 계좌 해외주식(USD) 종목이 없습니다. **'💹 주식 추가/수정/매도'** 탭에서 미국 종목의 평균 매수단가를 입력하시면 비과세 익절 주수가 자동 계산됩니다.")
        return

    c1, c2 = st.columns(2)
    with c1:
        already_realized = st.number_input(
            "올해 이미 확정한 해외주식 실현 손익 (원)",
            value=0,
            step=100000,
            help="올해 이미 매도하여 확정된 양도차익(손실은 마이너스 입력)이 있다면 입력하세요.",
        )
    with c2:
        remaining_deduction = max(0, 2_500_000 - int(already_realized))
        st.metric(
            "남은 연 250만 원 비과세 한도",
            f"{remaining_deduction:,}원",
            delta="세금 0원 익절 가능 금액" if remaining_deduction > 0 else "한도 소진 (초과분 22% 과세)",
        )

    tax_rows = []
    for s in us_holdings:
        name = s.get("name", s.get("ticker", ""))
        acc = s.get("account", "-")
        shares = float(s.get("shares", 0))
        avg_p = float(s.get("avg_price", 0))
        cur_p = float(s.get("price", 0))

        gain_per_share_krw = (cur_p - avg_p) * fx_rate
        total_unrealized_krw = gain_per_share_krw * shares

        if gain_per_share_krw > 0:
            tax_free_shares = min(shares, int(remaining_deduction // gain_per_share_krw))
            est_tax_all = max(0.0, (total_unrealized_krw - remaining_deduction) * 0.22)
            action_guide = f"최대 {tax_free_shares:,.0f}주까지 세금 0원 익절 가능"
        elif gain_per_share_krw < 0:
            est_tax_all = 0.0
            action_guide = f"전량 매도 시 {abs(int(round(total_unrealized_krw))):,}원 손실상계(절세) 활용 가능"
        else:
            est_tax_all = 0.0
            action_guide = "평가손익 0원 (세금 없음)"

        tax_rows.append({
            "계좌": acc,
            "종목명": name,
            "보유수량": f"{shares:,.0f}주",
            "현재 평가손익(원화)": f"{int(round(total_unrealized_krw)):+,}원",
            "1주당 손익(원화)": f"{int(round(gain_per_share_krw)):+,}원",
            "전량 매도시 예상 양도세": f"{int(round(est_tax_all)):,}원",
            "절세 매도 가이드": action_guide,
        })

    st.dataframe(pd.DataFrame(tax_rows), use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("##### 🎯 종목별 가상 매도 주수 양도세 시뮬레이션")
    labels = [f"{s.get('name')} [{s.get('account')}] (보유 {int(s.get('shares', 0))}주)" for s in us_holdings]
    sel_idx = st.selectbox("시뮬레이션할 해외주식 선택", range(len(labels)), format_func=lambda i: labels[i])
    target_s = us_holdings[sel_idx]
    max_sh = int(target_s.get("shares", 1))
    sell_sh = st.slider("가상 매도 주수 선택", min_value=1, max_value=max(1, max_sh), value=min(10, max(1, max_sh)))

    sim_gain_krw = (float(target_s.get("price", 0)) - float(target_s.get("avg_price", 0))) * fx_rate * sell_sh
    net_taxable = max(0.0, (already_realized + sim_gain_krw) - 2_500_000)
    sim_tax = net_taxable * 0.22

    m1, m2, m3 = st.columns(3)
    m1.metric("선택 주수 매도 시 양도차익", f"{int(round(sim_gain_krw)):+,}원")
    m2.metric("250만 원 공제 후 과세표준", f"{int(round(net_taxable)):,}원")
    m3.metric("예상 양도소득세 (22%)", f"{int(round(sim_tax)):,}원")


def render_fx_sensitivity_analyzer(data: dict, calc: dict, current_fx: float) -> None:
    st.subheader("💱 환율 민감도 및 종합과세(연 2,000만 원) 임계 환율 계산기")
    st.caption("원/달러 환율 변동에 따른 전체 자산·주식 평가액·연간 배당금 변화를 시뮬레이션하고, 본인·배우자 각각 환율 몇 원에서 금융소득종합과세(연 2,000만 원)를 돌파하는지 임계 환율을 역산합니다.")

    stocks = data.get("stocks", [])
    ttm_dps_map = get_ttm_dps_map(data, regular_only=False)
    has_div_data = bool(data.get("dividend_tracking")) and any(v > 0 for v in ttm_dps_map.values())

    c_fx1, c_fx2, c_fx3 = st.columns(3)
    with c_fx1:
        me_other_krw = st.number_input("본인 기타 금융소득 (예·적금 이자 / 만 원)", min_value=0, value=0, step=50, key="fx_me_int") * 10_000
    with c_fx2:
        sp_other_krw = st.number_input("배우자 기타 금융소득 (예·적금 이자 / 만 원)", min_value=0, value=0, step=50, key="fx_sp_int") * 10_000
    with c_fx3:
        fx_step = st.selectbox("시뮬레이션 환율 간격", [25, 50, 100], index=1, format_func=lambda x: f"{x}원 단위")

    us_total_usd = float(calc["us_total_usd"])
    kr_stock_krw = int(calc["kr_total_krw"])
    re_cash_krw = int(calc["re_total_krw"] + calc["cash_total_krw"])

    me_taxable_usd_div = 0.0
    me_taxable_krw_div = 0
    sp_taxable_usd_div = 0.0
    sp_taxable_krw_div = 0

    acc_buckets = {}
    for s in stocks:
        tk = (s.get("ticker") or "").strip()
        shares = float(s.get("shares", 0))
        curr = s.get("currency", "USD").upper()
        acc = (s.get("account") or "미지정 계좌").strip()
        acc_u = acc.upper()
        is_spouse = any(k in acc_u for k in ["배우자", "와이프", "SPOUSE"])
        owner = "배우자" if is_spouse else "본인"

        if any(k in acc_u for k in ["연금", "IRP", "RIA", "DC", "DB"]):
            tax_kind = "DEFERRED"
            is_subject = False
        elif "ISA" in acc_u:
            tax_kind = "ISA"
            is_subject = False
        else:
            tax_kind = "GENERAL"
            is_subject = True

        ttm_dps = ttm_dps_map.get(tk, 0.0)
        b = acc_buckets.setdefault(acc, {"tax_kind": tax_kind, "usd_div": 0.0, "krw_div": 0})
        if curr == "USD":
            usd_d = shares * ttm_dps
            b["usd_div"] += usd_d
            if is_subject:
                if owner == "배우자":
                    sp_taxable_usd_div += usd_d
                else:
                    me_taxable_usd_div += usd_d
        else:
            krw_d = round(shares * ttm_dps)
            b["krw_div"] += krw_d
            if is_subject:
                if owner == "배우자":
                    sp_taxable_krw_div += krw_d
                else:
                    me_taxable_krw_div += krw_d

    TAX_LIMIT = 20_000_000
    delta_10w_asset = round(us_total_usd * 10)
    total_usd_div = sum(b["usd_div"] for b in acc_buckets.values())
    delta_50w_div = round(total_usd_div * 50)

    def calc_threshold_fx(usd_div: float, fixed_krw: int):
        rem_krw = TAX_LIMIT - fixed_krw
        if usd_div <= 0:
            return None, rem_krw
        return rem_krw / usd_div, rem_krw

    me_thresh_fx, me_rem = calc_threshold_fx(me_taxable_usd_div, me_taxable_krw_div + me_other_krw)
    sp_thresh_fx, sp_rem = calc_threshold_fx(sp_taxable_usd_div, sp_taxable_krw_div + sp_other_krw)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric(
        "달러 보유 평가액 (환율 노출)",
        f"${us_total_usd:,.0f}",
        f"환율 10원 변동 시 자산 ±{delta_10w_asset / 1e4:,.0f}만 원",
    )
    k2.metric(
        "연간 달러 배당금 (세전)",
        f"${total_usd_div:,.0f}" if has_div_data else "배당수집 필요",
        f"환율 50원 변동 시 연배당 ±{delta_50w_div / 1e4:,.0f}만 원" if has_div_data else "배당 탭에서 수집 실행",
    )
    if not has_div_data or me_thresh_fx is None:
        k3.metric("👤 본인 종합과세 임계 환율", "-", "달러 과세 배당 데이터 필요")
    elif me_thresh_fx <= 0:
        k3.metric("👤 본인 종합과세 임계 환율", "이미 원화 소득 초과", "추가 달러 배당 여력 없음")
    else:
        diff_me = me_thresh_fx - current_fx
        k3.metric(
            "👤 본인 종합과세 임계 환율",
            f"{me_thresh_fx:,.1f}원",
            f"현재 환율 대비 {diff_me:+,.1f}원 ({'여유' if diff_me > 0 else '초과 중'})",
            delta_color="normal" if diff_me > 0 else "inverse",
        )

    if not has_div_data or sp_thresh_fx is None:
        k4.metric("👥 배우자 종합과세 임계 환율", "-", "달러 과세 배당 데이터 필요")
    elif sp_thresh_fx <= 0:
        k4.metric("👥 배우자 종합과세 임계 환율", "이미 원화 소득 초과", "추가 달러 배당 여력 없음")
    else:
        diff_sp = sp_thresh_fx - current_fx
        k4.metric(
            "👥 배우자 종합과세 임계 환율",
            f"{sp_thresh_fx:,.1f}원",
            f"현재 환율 대비 {diff_sp:+,.1f}원 ({'여유' if diff_sp > 0 else '초과 중'})",
            delta_color="normal" if diff_sp > 0 else "inverse",
        )

    if has_div_data:
        with st.expander("🔍 임계 환율 상세 산출 내역 보기", expanded=False):
            st.markdown(
                f"- **👤 본인 일반계좌:** 달러 배당 `${me_taxable_usd_div:,.2f}` / 원화 배당·이자 `{me_taxable_krw_div + me_other_krw:,}원` → 잔여 한도 `{max(0, me_rem):,}원` ÷ `${me_taxable_usd_div:,.2f}` = **{f'{me_thresh_fx:,.1f}원' if me_thresh_fx else '-'}**\n"
                f"- **👥 배우자 일반계좌:** 달러 배당 `${sp_taxable_usd_div:,.2f}` / 원화 배당·이자 `{sp_taxable_krw_div + sp_other_krw:,}원` → 잔여 한도 `{max(0, sp_rem):,}원` ÷ `${sp_taxable_usd_div:,.2f}` = **{f'{sp_thresh_fx:,.1f}원' if sp_thresh_fx else '-'}**"
            )

    fx_points = sorted(set(list(range(1150, 1601, fx_step)) + [round(current_fx)]))
    sim_rows = []
    for fx in fx_points:
        stock_krw_at_fx = round(us_total_usd * fx) + kr_stock_krw
        total_asset_at_fx = stock_krw_at_fx + re_cash_krw

        tot_net_at_fx = 0
        for acc, b in acc_buckets.items():
            g_amt = round(b["usd_div"] * fx) + b["krw_div"]
            if b["tax_kind"] == "DEFERRED":
                t_amt = 0
            elif b["tax_kind"] == "ISA":
                t_amt = round(max(0, g_amt - 2_000_000) * 0.099)
            else:
                t_amt = round(g_amt * 0.154)
            tot_net_at_fx += (g_amt - t_amt)

        me_tot_inc = round(me_taxable_usd_div * fx) + me_taxable_krw_div + me_other_krw
        sp_tot_inc = round(sp_taxable_usd_div * fx) + sp_taxable_krw_div + sp_other_krw
        is_cur = abs(fx - round(current_fx)) == 0

        sim_rows.append({
            "fx_num": fx,
            "환율 (USD/KRW)": f"👉 {fx:,}원 (현재)" if is_cur else f"{fx:,}원",
            "주식 평가액": f"{stock_krw_at_fx / 1e8:.2f}억 원",
            "전체 순자산": f"{total_asset_at_fx / 1e8:.2f}억 원",
            "세후 연배당금": f"{tot_net_at_fx:,}원" if has_div_data else "-",
            "세후 월배당금": f"{round(tot_net_at_fx / 12):,}원" if has_div_data else "-",
            "본인 종합과세 한도": f"{me_tot_inc / TAX_LIMIT * 100:.1f}% ({'🚨초과' if me_tot_inc > TAX_LIMIT else '안전'})" if has_div_data else "-",
            "배우자 종합과세 한도": f"{sp_tot_inc / TAX_LIMIT * 100:.1f}% ({'🚨초과' if sp_tot_inc > TAX_LIMIT else '안전'})" if has_div_data else "-",
            "stock_eok": round(stock_krw_at_fx / 1e8, 2),
            "me_inc_man": round(me_tot_inc / 1e4, 1),
            "sp_inc_man": round(sp_tot_inc / 1e4, 1),
        })

    df_fx_sim = pd.DataFrame(sim_rows)

    c_ch1, c_ch2 = st.columns(2)
    with c_ch1:
        st.markdown("##### 📈 환율별 주식 평가금액 변화 (억 원)")
        fig_fx_st = go.Figure()
        fig_fx_st.add_trace(go.Scatter(
            x=df_fx_sim["fx_num"],
            y=df_fx_sim["stock_eok"],
            mode="lines+markers",
            name="주식 평가액 (억 원)",
            line=dict(color="#2563eb", width=3),
        ))
        fig_fx_st.add_vline(x=current_fx, line_dash="dash", line_color="#16a34a", annotation_text="현재 환율")
        fig_fx_st.update_layout(height=300, xaxis=dict(title="원/달러 환율 (원)"), yaxis=dict(title="주식 평가액 (억 원)"), margin=dict(t=20, b=20, l=20, r=20))
        st.plotly_chart(fig_fx_st, use_container_width=True)

    with c_ch2:
        st.markdown("##### 🧾 환율별 개인별 종합과세 소득 추이 (한도 2,000만 원)")
        fig_fx_tax = go.Figure()
        fig_fx_tax.add_trace(go.Scatter(
            x=df_fx_sim["fx_num"],
            y=df_fx_sim["me_inc_man"],
            mode="lines+markers",
            name="본인 과세합산 (만 원)",
            line=dict(color="#0284c7", width=3),
        ))
        fig_fx_tax.add_trace(go.Scatter(
            x=df_fx_sim["fx_num"],
            y=df_fx_sim["sp_inc_man"],
            mode="lines+markers",
            name="배우자 과세합산 (만 원)",
            line=dict(color="#7c3aed", width=3),
        ))
        fig_fx_tax.add_hline(y=2000, line_dash="dot", line_color="#dc2626", annotation_text="종합과세 기준 (2,000만 원)")
        fig_fx_tax.add_vline(x=current_fx, line_dash="dash", line_color="#16a34a")
        fig_fx_tax.update_layout(height=300, xaxis=dict(title="원/달러 환율 (원)"), yaxis=dict(title="과세 대상 금융소득 (만 원)"), margin=dict(t=20, b=20, l=20, r=20))
        st.plotly_chart(fig_fx_tax, use_container_width=True)

    st.dataframe(
        df_fx_sim[["환율 (USD/KRW)", "주식 평가액", "전체 순자산", "세후 연배당금", "세후 월배당금", "본인 종합과세 한도", "배우자 종합과세 한도"]],
        use_container_width=True,
        hide_index=True,
    )


def render_rebalancing_calculator(data: dict, calc: dict, fx_rate: float) -> None:
    st.subheader("⚖️ 목표 비중 & 리밸런싱 계산기 (자동 100% 맞춤 지원)")
    st.caption("원하는 핵심 종목의 목표 비중만 수정하세요. 합계가 100%가 아니어도 자동 비율 환산 또는 기준 종목 자동 채움 기능으로 한 번에 100%가 맞춰집니다.")

    stocks = data.get("stocks", [])
    if not stocks:
        st.info("보유 종목 데이터가 없어 리밸런싱을 계산할 수 없습니다.")
        return

    c_top1, c_top2, c_top3 = st.columns([1.4, 1.2, 1.0])
    with c_top1:
        rebal_mode = st.radio(
            "리밸런싱 방식 선택",
            ["적립식 매수 전용 (매도 없음 · 세금 절감)", "전체 리밸런싱 (매도 + 매수 병행)"],
            index=0,
        )
    with c_top2:
        new_cash_man = st.number_input(
            "추가 투입 현금 (만 원)",
            min_value=0,
            value=1000 if "적립식" in rebal_mode else 0,
            step=100,
        )
        new_cash_krw = int(new_cash_man) * 10_000
    with c_top3:
        include_cma = st.checkbox("CMA 현금성 자산도 비중 대상에 포함", value=False)

    grouped = {}
    for s in stocks:
        tk = (s.get("ticker") or "").strip()
        if not tk:
            continue
        shares = float(s.get("shares", 0))
        price = float(s.get("price", 0))
        curr = s.get("currency", "USD").upper()
        unit_krw = (price * fx_rate) if curr == "USD" else price
        eval_krw = round(shares * unit_krw)
        acc = (s.get("account") or "").strip()

        if tk not in grouped:
            grouped[tk] = {
                "ticker": tk,
                "name": s.get("name", tk),
                "currency": curr,
                "unit_price": price,
                "unit_krw": unit_krw,
                "shares": shares,
                "eval_krw": eval_krw,
                "accounts": [acc] if acc else [],
            }
        else:
            grouped[tk]["shares"] += shares
            grouped[tk]["eval_krw"] += eval_krw
            if acc and acc not in grouped[tk]["accounts"]:
                grouped[tk]["accounts"].append(acc)

    items = sorted(grouped.values(), key=lambda x: x["eval_krw"], reverse=True)
    if include_cma and calc["cash_total_krw"] > 0:
        items.append({
            "ticker": "CASH_CMA",
            "name": "현금성 자산 (CMA)",
            "currency": "KRW",
            "unit_price": 1.0,
            "unit_krw": 1.0,
            "shares": float(calc["cash_total_krw"]),
            "eval_krw": int(calc["cash_total_krw"]),
            "accounts": ["CMA-RP 계좌"],
        })

    base_total_krw = sum(x["eval_krw"] for x in items)
    if base_total_krw <= 0:
        st.warning("리밸런싱 대상 자산 평가금액이 0원입니다.")
        return

    saved_weights = data.get("target_weights", {})
    raw_defaults = []
    for it in items:
        tk = it["ticker"]
        if tk in saved_weights:
            raw_defaults.append(float(saved_weights[tk]))
        else:
            raw_defaults.append(round(it["eval_krw"] / base_total_krw * 100, 1))

    if not saved_weights and raw_defaults:
        diff_100 = round(100.0 - sum(raw_defaults), 1)
        raw_defaults[0] = max(0.0, round(raw_defaults[0] + diff_100, 1))

    editor_rows = []
    for idx, it in enumerate(items):
        cur_pct = round(it["eval_krw"] / base_total_krw * 100, 2)
        editor_rows.append({
            "티커": it["ticker"],
            "종목명": it["name"],
            "현재비중(%)": cur_pct,
            "입력비중(%)": raw_defaults[idx],
        })

    st.markdown("#### 1) 종목별 목표 비중 입력 (합계가 100%가 아니어도 아래에서 자동 맞춤)")
    edited_df = st.data_editor(
        pd.DataFrame(editor_rows),
        use_container_width=True,
        hide_index=True,
        disabled=["티커", "종목명", "현재비중(%)"],
        column_config={
            "현재비중(%)": st.column_config.NumberColumn(format="%.2f%%"),
            "입력비중(%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=0.5, format="%.1f"),
        },
        key="rebal_weight_editor",
    )

    raw_sum = float(edited_df["입력비중(%)"].sum())
    rem_pct = round(100.0 - raw_sum, 2)

    c_auto1, c_auto2, c_auto3, c_auto4 = st.columns([1.3, 1.3, 1.3, 0.9])
    with c_auto1:
        item_names = [f"{r['종목명']} ({r['티커']})" for _, r in edited_df.iterrows()]
        filler_idx = st.selectbox(
            "잔여 비중 자동 채움 기준 종목",
            range(len(item_names)),
            format_func=lambda i: item_names[i],
        )
    with c_auto2:
        st.write("")
        if st.button("✨ 잔여 비중을 기준 종목에 자동 채움 & 저장", use_container_width=True, type="primary"):
            new_tw = {}
            others_sum = 0.0
            for idx, row in edited_df.iterrows():
                tk = str(row["티커"])
                if idx != filler_idx:
                    val = round(float(row["입력비중(%)"]), 2)
                    new_tw[tk] = val
                    others_sum += val
            filler_tk = str(edited_df.iloc[filler_idx]["티커"])
            new_tw[filler_tk] = max(0.0, round(100.0 - others_sum, 2))
            data["target_weights"] = new_tw
            msg = persist_portfolio_state(data)
            st.success(f"기준 종목에 잔여 비중을 채워 합계 100%로 저장했습니다! ({msg})")
            st.rerun()
    with c_auto3:
        st.write("")
        if st.button("📐 비율 유지하며 100%로 자동 환산 & 저장", use_container_width=True):
            if raw_sum > 0:
                new_tw = {}
                acc_sum = 0.0
                for idx, row in edited_df.iterrows():
                    tk = str(row["티커"])
                    if idx < len(edited_df) - 1:
                        scaled = round(float(row["입력비중(%)"]) / raw_sum * 100.0, 2)
                        new_tw[tk] = scaled
                        acc_sum += scaled
                    else:
                        new_tw[tk] = max(0.0, round(100.0 - acc_sum, 2))
                data["target_weights"] = new_tw
                msg = persist_portfolio_state(data)
                st.success(f"입력 비율을 유지한 채 합계 100%로 자동 환산 저장했습니다! ({msg})")
                st.rerun()
    with c_auto4:
        st.write("")
        if st.button("🔄 현재비중 초기화", use_container_width=True):
            data["target_weights"] = {}
            persist_portfolio_state(data)
            st.rerun()

    if abs(rem_pct) <= 0.05:
        st.success(f"현재 입력 합계: **{raw_sum:.1f}%** (정확히 100%입니다)")
    elif rem_pct > 0:
        st.info(f"현재 입력 합계: **{raw_sum:.1f}%** (부족한 **{rem_pct:.1f}%**는 아래 계산에서 자동 비율 보정되며, 위 버튼으로 즉시 100% 고정 가능합니다)")
    else:
        st.warning(f"현재 입력 합계: **{raw_sum:.1f}%** (**{abs(rem_pct):.1f}%** 초과 — 위 '비율 유지 100% 자동 환산' 버튼을 누르면 바로 맞춰집니다)")

    st.divider()
    st.markdown("#### 2) 리밸런싱 매수·매도 수량 산출 결과 (자동 100% 비율 적용)")

    target_total_krw = base_total_krw + new_cash_krw
    item_map = {it["ticker"]: it for it in items}

    calc_list = []
    for _, row in edited_df.iterrows():
        tk = str(row["티커"])
        it = item_map[tk]
        raw_t = float(row["입력비중(%)"])
        norm_pct = (raw_t / raw_sum * 100.0) if raw_sum > 0 else 0.0
        target_krw = round(target_total_krw * (norm_pct / 100.0))
        diff_krw = target_krw - it["eval_krw"]
        calc_list.append({
            "it": it,
            "target_pct": norm_pct,
            "target_krw": target_krw,
            "diff_krw": diff_krw,
        })

    order_rows = []
    total_buy_krw = 0
    total_sell_krw = 0

    if "적립식" in rebal_mode:
        deficits = [max(0, c["diff_krw"]) for c in calc_list]
        sum_deficit = sum(deficits)
        for c, d_amt in zip(calc_list, deficits):
            it = c["it"]
            alloc_buy_krw = round(new_cash_krw * (d_amt / sum_deficit)) if (sum_deficit > 0 and new_cash_krw > 0) else 0
            unit_krw = it["unit_krw"]
            if it["ticker"] == "CASH_CMA":
                est_shares = 0
                exec_krw = alloc_buy_krw
            else:
                est_shares = int(alloc_buy_krw // unit_krw) if unit_krw > 0 else 0
                exec_krw = round(est_shares * unit_krw)
            total_buy_krw += exec_krw
            post_krw = it["eval_krw"] + exec_krw
            post_pct = (post_krw / target_total_krw * 100) if target_total_krw > 0 else 0.0

            if est_shares > 0 or (it["ticker"] == "CASH_CMA" and exec_krw > 0):
                action_txt = f"🟢 매수 +{est_shares:,}주" if it["ticker"] != "CASH_CMA" else "🟢 현금 유보"
            elif c["diff_krw"] < 0:
                action_txt = "⏸️ 비중 초과 (매수 보류)"
            else:
                action_txt = "⚪ 유지"

            order_rows.append({
                "종목명": it["name"],
                "현재비중": f"{it['eval_krw'] / base_total_krw * 100:.1f}%",
                "적용 목표비중": f"{c['target_pct']:.1f}%",
                "매수후 예상비중": f"{post_pct:.1f}%",
                "1주 단가": f"${it['unit_price']:,.2f}" if it["currency"] == "USD" else (f"{it['unit_price']:,.0f}원" if it["ticker"] != "CASH_CMA" else "-"),
                "권장 액션": action_txt,
                "실행 금액(원)": f"{exec_krw:+,}원",
                "참고 계좌": ", ".join(it["accounts"]),
            })
    else:
        for c in calc_list:
            it = c["it"]
            diff_krw = c["diff_krw"]
            unit_krw = it["unit_krw"]
            if it["ticker"] == "CASH_CMA":
                est_shares = 0
                exec_krw = diff_krw
            else:
                est_shares = int(round(diff_krw / unit_krw)) if unit_krw > 0 else 0
                exec_krw = round(est_shares * unit_krw)
            if exec_krw > 0:
                total_buy_krw += exec_krw
            elif exec_krw < 0:
                total_sell_krw += abs(exec_krw)
            post_krw = it["eval_krw"] + exec_krw
            post_pct = (post_krw / target_total_krw * 100) if target_total_krw > 0 else 0.0

            if est_shares > 0:
                action_txt = f"🟢 매수 +{est_shares:,}주"
            elif est_shares < 0:
                action_txt = f"🔴 매도 {est_shares:,}주"
            elif it["ticker"] == "CASH_CMA" and exec_krw != 0:
                action_txt = f"{'🟢 현금 증가' if exec_krw > 0 else '🔴 현금 인출'}"
            else:
                action_txt = "⚪ 유지"

            order_rows.append({
                "종목명": it["name"],
                "현재비중": f"{it['eval_krw'] / base_total_krw * 100:.1f}%",
                "적용 목표비중": f"{c['target_pct']:.1f}%",
                "리밸런싱후 비중": f"{post_pct:.1f}%",
                "1주 단가": f"${it['unit_price']:,.2f}" if it["currency"] == "USD" else (f"{it['unit_price']:,.0f}원" if it["ticker"] != "CASH_CMA" else "-"),
                "권장 액션": action_txt,
                "예상 체결금액": f"{exec_krw:+,}원",
                "참고 계좌": ", ".join(it["accounts"]),
            })

    m1, m2, m3 = st.columns(3)
    m1.metric("리밸런싱 기준 총액", f"{target_total_krw:,.0f} 원", f"추가현금 {new_cash_krw:+,}원 포함" if new_cash_krw > 0 else "기존 보유액 기준")
    m2.metric("총 매수 필요 금액", f"{total_buy_krw:,.0f} 원")
    if "적립식" in rebal_mode:
        m3.metric("매수 후 잔여 현금 (단수 차이)", f"{max(0, new_cash_krw - total_buy_krw):,.0f} 원")
    else:
        m3.metric("총 매도 필요 금액", f"{total_sell_krw:,.0f} 원")

    st.dataframe(pd.DataFrame(order_rows), use_container_width=True, hide_index=True)

    fig_rb = go.Figure()
    fig_rb.add_trace(go.Bar(
        x=[it["name"] for it in items],
        y=[round(it["eval_krw"] / base_total_krw * 100, 1) for it in items],
        name="현재 비중 (%)",
        marker_color="#94a3b8",
    ))
    fig_rb.add_trace(go.Bar(
        x=[c["it"]["name"] for c in calc_list],
        y=[round(c["target_pct"], 1) for c in calc_list],
        name="적용 목표 비중 (%)",
        marker_color="#2563eb",
    ))
    fig_rb.update_layout(
        barmode="group",
        height=310,
        yaxis=dict(title="비중 (%)"),
        margin=dict(t=20, b=20, l=20, r=20),
    )
    st.plotly_chart(fig_rb, use_container_width=True)


def render_retirement_simulator(data: dict, calc: dict, fx_rate: float) -> None:
    st.subheader("🔮 은퇴 현금흐름 복리 시뮬레이터")
    st.caption("실제 보유 종목의 세후 배당수익률 및 과거 배당 이력 기반 가중평균 배당성장률을 자동 연동하고, 은퇴 시점 성장주→배당주 전환 및 건보료·종합과세 차감 후 실질 월 배당금을 시뮬레이션합니다.")

    stock_krw = int(calc["stock_total_krw"])
    cash_krw = int(calc["cash_total_krw"])

    c_base1, c_base2, c_base3 = st.columns(3)
    with c_base1:
        include_cash_start = st.checkbox("시작 원금에 CMA 현금 포함", value=True)
        exclude_special_div = st.checkbox("일회성 특별 배당 제외 (순수 정기 배당 기준)", value=True)
        init_capital_krw = stock_krw + (cash_krw if include_cash_start else 0)
        st.info(f"시뮬레이션 시작 원금: **{init_capital_krw / 1e8:.2f}억 원**")

    _, net_div_krw = compute_current_after_tax_dividend_krw(data, fx_rate, regular_only=exclude_special_div)
    detected_net_yield = round((net_div_krw / stock_krw * 100), 2) if (stock_krw > 0 and net_div_krw > 0) else 2.80
    detected_div_growth, growth_details = compute_weighted_dividend_growth_rate(data, fx_rate)

    with c_base2:
        price_growth_pct = st.slider("연평균 주가(자본) 상승률 (%)", min_value=0.0, max_value=15.0, value=6.0, step=0.5)
        init_net_yield_pct = st.slider(
            "초기 세후 배당수익률 (%)",
            min_value=0.5,
            max_value=10.0,
            value=min(10.0, max(0.5, detected_net_yield)),
            step=0.1,
        )
    with c_base3:
        div_growth_pct = st.slider(
            "연평균 배당 성장률 (%)",
            min_value=0.0,
            max_value=15.0,
            value=detected_div_growth,
            step=0.1,
        )
        inflation_pct = st.slider("예상 연 물가상승률 (% · 실질 구매력용)", min_value=0.0, max_value=6.0, value=2.5, step=0.5)

    if growth_details:
        with st.expander(f"📊 실제 배당 이력 기반 가중평균 배당성장률 산출 근거 보기 (가중평균 {detected_div_growth:.1f}%)", expanded=False):
            st.dataframe(pd.DataFrame(growth_details), use_container_width=True, hide_index=True)

    c_inp1, c_inp2, c_inp3, c_inp4 = st.columns(4)
    with c_inp1:
        years_to_retire = st.slider("은퇴까지 투자 기간 (년)", min_value=1, max_value=30, value=10, step=1)
    with c_inp2:
        monthly_contrib_man = st.number_input("월 추가 적립금 (근로소득 등 / 만 원)", min_value=0, value=300, step=50)
    with c_inp3:
        drip_ratio_pct = st.slider("은퇴 전 배당 재투자율 (%)", min_value=0, max_value=100, value=100, step=10)
    with c_inp4:
        target_monthly_man = st.number_input("은퇴 목표 월 생활비 (실수령 / 만 원)", min_value=100, value=600, step=50)

    st.markdown("##### 🔄 은퇴 시점 자산 전환(성장주 → 배당주) & 건보료·종합소득세 반영")
    c_sw1, c_sw2, c_sw3, c_sw4 = st.columns([1.2, 1.1, 1.1, 1.2])
    with c_sw1:
        enable_retire_switch = st.checkbox("은퇴 시점에 성장주 → 고배당주 전환 적용", value=True)
    with c_sw2:
        switch_portion_pct = st.slider("배당주 전환 자산 비중 (%)", min_value=10, max_value=100, value=50, step=5, disabled=not enable_retire_switch)
    with c_sw3:
        target_div_yield_pct = st.slider("전환 배당주 세후 배당률 (%)", min_value=2.0, max_value=8.0, value=3.5, step=0.1, disabled=not enable_retire_switch)
    with c_sw4:
        retire_extra_tax_pct = st.slider("은퇴 후 건보료·종합과세 추가 차감률 (%)", min_value=0.0, max_value=25.0, value=8.0, step=0.5)

    use_real_value = st.checkbox("물가상승률을 차감한 '현재 가치(실질 구매력)' 기준으로 결과 보기", value=False)

    r_price = price_growth_pct / 100.0
    r_div_g = div_growth_pct / 100.0
    r_inf = inflation_pct / 100.0
    drip_ratio = drip_ratio_pct / 100.0
    annual_contrib_krw = int(monthly_contrib_man) * 10_000 * 12
    target_monthly_krw = int(target_monthly_man) * 10_000
    extra_tax_mult = 1.0 - (retire_extra_tax_pct / 100.0)

    cap_drip = float(init_capital_krw)
    div_drip = cap_drip * (init_net_yield_pct / 100.0)

    cap_nodrip = float(init_capital_krw)
    div_nodrip = cap_nodrip * (init_net_yield_pct / 100.0)

    base_year = datetime.now().year
    sim_rows = []
    freedom_year_hold = None
    freedom_year_switch = None

    for yr_idx in range(0, years_to_retire + 1):
        cal_year = base_year + yr_idx
        deflator = ((1.0 + r_inf) ** yr_idx) if use_real_value else 1.0

        disp_cap_drip = cap_drip / deflator
        disp_div_hold = (div_drip / deflator) * extra_tax_mult
        disp_mo_hold = disp_div_hold / 12.0

        if enable_retire_switch:
            sw_ratio = switch_portion_pct / 100.0
            kept_div = div_drip * (1.0 - sw_ratio)
            switched_div = (cap_drip * sw_ratio) * (target_div_yield_pct / 100.0)
            raw_div_switch = max(div_drip, kept_div + switched_div)
        else:
            raw_div_switch = div_drip

        disp_div_switch = (raw_div_switch / deflator) * extra_tax_mult
        disp_mo_switch = disp_div_switch / 12.0
        disp_mo_nodrip = ((div_nodrip / deflator) * extra_tax_mult) / 12.0

        primary_mo = disp_mo_switch if enable_retire_switch else disp_mo_hold
        cover_pct = (primary_mo / target_monthly_krw * 100.0) if target_monthly_krw > 0 else 0.0

        if freedom_year_hold is None and disp_mo_hold >= target_monthly_krw:
            freedom_year_hold = cal_year
        if freedom_year_switch is None and disp_mo_switch >= target_monthly_krw:
            freedom_year_switch = cal_year

        sim_rows.append({
            "경과": f"{yr_idx}년차",
            "연도": f"{cal_year}년",
            "재투자_자산_원": round(disp_cap_drip),
            "유지_연배당_원": round(disp_div_hold),
            "유지_월배당_원": round(disp_mo_hold),
            "전환_연배당_원": round(disp_div_switch),
            "전환_월배당_원": round(disp_mo_switch),
            "미재투자_월배당_원": round(disp_mo_nodrip),
            "목표생활비_충당률": round(cover_pct, 1),
        })

        cur_yield_on_price = (div_drip / cap_drip) if cap_drip > 0 else (init_net_yield_pct / 100.0)
        reinvested_div = div_drip * drip_ratio
        new_inflow_drip = annual_contrib_krw + reinvested_div
        cap_drip = cap_drip * (1.0 + r_price) + new_inflow_drip
        div_drip = div_drip * (1.0 + r_div_g) + new_inflow_drip * cur_yield_on_price

        cur_yield_nodrip = (div_nodrip / cap_nodrip) if cap_nodrip > 0 else (init_net_yield_pct / 100.0)
        cap_nodrip = cap_nodrip * (1.0 + r_price) + annual_contrib_krw
        div_nodrip = div_nodrip * (1.0 + r_div_g) + annual_contrib_krw * cur_yield_nodrip

    final_row = sim_rows[-1]
    value_tag = "실질 현재가치" if use_real_value else "명목 미래가치"
    switch_bonus_mo = final_row["전환_월배당_원"] - final_row["유지_월배당_원"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        f"{years_to_retire}년 후 예상 금융자산 ({value_tag})",
        f"{final_row['재투자_자산_원'] / 1e8:.2f}억 원",
        f"초기 {init_capital_krw / 1e8:.2f}억 원 대비 +{(final_row['재투자_자산_원'] - init_capital_krw) / 1e8:.2f}억",
    )
    if enable_retire_switch:
        m2.metric(
            "은퇴 시 배당주 전환 후 월 실수령액",
            f"{final_row['전환_월배당_원'] / 1e4:,.0f}만 원",
            f"기존 유지({final_row['유지_월배당_원'] / 1e4:,.0f}만) 대비 +{switch_bonus_mo / 1e4:,.0f}만 원",
        )
    else:
        m2.metric(
            f"{years_to_retire}년 후 세후·건보료후 월 배당금",
            f"{final_row['유지_월배당_원'] / 1e4:,.0f}만 원",
            f"연간 {final_row['유지_연배당_원'] / 1e4:,.0f}만 원",
        )
    m3.metric(
        "은퇴 목표 생활비 충당률",
        f"{final_row['목표생활비_충당률']:.1f}%",
        f"목표 월 {target_monthly_man:,}만 원 (건보료 {retire_extra_tax_pct:.1f}% 차감후)",
    )
    target_freedom = freedom_year_switch if enable_retire_switch else freedom_year_hold
    m4.metric(
        "배당만으로 생활비 100% 달성 시점",
        f"{target_freedom}년" if target_freedom else f"{years_to_retire}년 이후",
        f"유지 시 {freedom_year_hold}년 / 전환 시 {freedom_year_switch}년" if (enable_retire_switch and freedom_year_hold and freedom_year_switch) else "경제적 자유 도달 시점",
    )

    c_ch1, c_ch2 = st.columns(2)
    x_years = [r["연도"] for r in sim_rows]

    with c_ch1:
        st.markdown(f"##### 📈 연도별 금융자산 복리 성장 추이 ({value_tag})")
        fig_cap = go.Figure()
        fig_cap.add_trace(go.Scatter(
            x=x_years,
            y=[round(r["재투자_자산_원"] / 1e8, 2) for r in sim_rows],
            mode="lines+markers",
            name=f"배당 {drip_ratio_pct}% 재투자 시 (억 원)",
            line=dict(color="#16a34a", width=3),
        ))
        fig_cap.update_layout(height=320, yaxis=dict(title="금융자산 (억 원)"), margin=dict(t=15, b=15, l=15, r=15))
        st.plotly_chart(fig_cap, use_container_width=True)

    with c_ch2:
        st.markdown("##### 💵 연도별 실수령 월 배당금 비교 (세금·건보료 차감후)")
        fig_mo = go.Figure()
        fig_mo.add_trace(go.Bar(
            x=x_years,
            y=[round(r["유지_월배당_원"] / 1e4, 1) for r in sim_rows],
            name="기존 포트폴리오 유지 시 (만 원)",
            marker_color="#93c5fd",
        ))
        if enable_retire_switch:
            fig_mo.add_trace(go.Scatter(
                x=x_years,
                y=[round(r["전환_월배당_원"] / 1e4, 1) for r in sim_rows],
                mode="lines+markers",
                name=f"배당주 {switch_portion_pct}% 전환 시 (만 원)",
                line=dict(color="#1d4ed8", width=3),
            ))
        fig_mo.add_trace(go.Scatter(
            x=x_years,
            y=[target_monthly_man for _ in sim_rows],
            mode="lines",
            name=f"은퇴 목표 월 생활비 ({target_monthly_man:,}만 원)",
            line=dict(color="#dc2626", width=2, dash="dot"),
        ))
        fig_mo.update_layout(height=320, yaxis=dict(title="월 실수령 현금흐름 (만 원)"), margin=dict(t=15, b=15, l=15, r=15))
        st.plotly_chart(fig_mo, use_container_width=True)

    st.markdown("#### 연도별 시뮬레이션 상세 표 (세후 · 건보료·종합과세 차감 후 실수령 기준)")
    disp_sim_df = pd.DataFrame(sim_rows)
    disp_sim_df["예상 금융자산"] = disp_sim_df["재투자_자산_원"].map(lambda x: f"{x / 1e8:.2f}억 원")
    disp_sim_df["유지 시 월 실수령"] = disp_sim_df["유지_월배당_원"].map(lambda x: f"{x:,}원")
    disp_sim_df["배당주 전환 시 월 실수령"] = disp_sim_df["전환_월배당_원"].map(lambda x: f"{x:,}원")
    disp_sim_df["전환 시 연 실수령"] = disp_sim_df["전환_연배당_원"].map(lambda x: f"{x:,}원")
    disp_sim_df["목표 생활비 충당률"] = disp_sim_df["목표생활비_충당률"].map(lambda x: f"{x:.1f}%")

    cols_to_show = ["경과", "연도", "예상 금융자산", "유지 시 월 실수령"]
    if enable_retire_switch:
        cols_to_show.extend(["배당주 전환 시 월 실수령", "전환 시 연 실수령"])
    cols_to_show.append("목표 생활비 충당률")

    st.dataframe(disp_sim_df[cols_to_show], use_container_width=True, hide_index=True)


# ================= 메인 UI =================
load_portfolio_state()
data = st.session_state["portfolio_data"]

st.markdown(
    """
    <style>
      .block-container { padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1200px; }
      div[data-testid="stMetric"] {
        background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px 14px;
      }
      .stTabs [data-baseweb="tab-list"] { gap: 6px; flex-wrap: wrap; }
      .stTabs [data-baseweb="tab"] { padding: 8px 14px; border-radius: 8px; font-weight: 600; }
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
            price_cache = {}
            updated_tickers = set()
            for s in data.get("stocks", []):
                tk = s.get("ticker", "")
                if tk:
                    if tk not in price_cache:
                        p, src = fetch_stock_price(tk, float(s["price"]))
                        price_cache[tk] = (p, src)
                    p, src = price_cache[tk]
                    if src == "실시간 조회":
                        s["price"] = p
                        updated_tickers.add(tk)
            div_ok, div_tot = sync_all_official_dividends(data)
            msg = persist_portfolio_state(data)
            st.success(f"환율 {new_fx:,.2f}원 ({fx_src}) / 시세 {len(updated_tickers)}종목 / 배당공시 {div_ok}/{div_tot}종목 갱신 완료 ({msg})")
            st.rerun()
with b2:
    if st.button("☁️ 클라우드 새로고침", use_container_width=True):
        if "portfolio_data" in st.session_state:
            del st.session_state["portfolio_data"]
        st.rerun()

fx_rate = float(data["meta"].get("fx_usd_krw", 1325.955))
calc = calculate_portfolio(data, fx_rate=fx_rate)

k1, k2, k3, k4 = st.columns(4)
k1.metric("전체 자산 합계", f"{calc['total_asset_krw']/1e8:.2f}억 원", f"{calc['total_asset_krw']:,}원")
k2.metric("주식 자산 합계", f"{calc['stock_total_krw']/1e8:.2f}억 원", f"미국 {calc['us_total_krw']/1e8:.2f}억 / 국내 {calc['kr_total_krw']/1e8:.2f}억")
k3.metric("부동산 / 현금(CMA)", f"{(calc['re_total_krw']+calc['cash_total_krw'])/1e8:.2f}억 원", f"부동산 {calc['re_total_krw']/1e8:.2f}억 + CMA {calc['cash_total_krw']/1e4:,.0f}만")
k4.metric("적용 환율 (USD/KRW)", f"{fx_rate:,.2f}원", f"기준일: {data['meta'].get('baseline_date', '')}")

with st.expander("🏆 시장 대비 수익률 비교 (기간별 자동 비교 & 평단가 기준 실제 수익률)", expanded=False):
    bench = compute_benchmark_and_portfolio_returns(data, fx_rate)

    def fmt_ret(val):
        return f"{val:+.2f}%" if val is not None else "-"

    def fmt_alpha(p_val, b_val):
        if p_val is None or b_val is None:
            return "-"
        diff = p_val - b_val
        return f"{diff:+.2f}%p"

    comp_rows = []
    for period_lbl, key in [("최근 1개월 (1M)", "1M"), ("최근 3개월 (3M)", "3M"), ("연초 이후 (YTD)", "YTD"), ("최근 1년 (1Y)", "1Y")]:
        p_r = bench["port_rets"].get(key)
        sp_r = bench["sp500_rets"].get(key)
        ks_r = bench["kospi_rets"].get(key)
        comp_rows.append({
            "비교 기간": period_lbl,
            "내 주식 포트폴리오": fmt_ret(p_r),
            "S&P 500 (^GSPC)": fmt_ret(sp_r),
            "vs S&P 500": fmt_alpha(p_r, sp_r),
            "KOSPI (^KS11)": fmt_ret(ks_r),
            "vs KOSPI": fmt_alpha(p_r, ks_r),
        })
    st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)

    if bench["cost_stock_rows"]:
        st.markdown(
            f"##### 💵 평단가 입력 종목 실제 투자원금 대비 누적 성과: **{bench['actual_total_pct']:+.2f}%** ({bench['actual_total_pnl']:+,}원)"
        )
        st.dataframe(pd.DataFrame(bench["cost_stock_rows"]), use_container_width=True, hide_index=True)

with st.expander("🧭 포트폴리오 실시간 강점 · 보완점 진단", expanded=False):
    strengths, weaknesses = analyze_portfolio_pros_cons(calc)
    c_pro, c_con = st.columns(2)
    with c_pro:
        st.markdown("##### ✅ 강점 (Strengths)")
        for item_txt in strengths:
            st.success(item_txt)
    with c_con:
        st.markdown("##### 🛠️ 보완점 (Areas to Watch)")
        for item_txt in weaknesses:
            st.warning(item_txt)

tab_dash, tab_div, tab_us_tax, tab_fx, tab_rebal, tab_retire, tab_stock, tab_re_cash, tab_acc, tab_month = st.tabs([
    "📈 리포트 & 차트",
    "💰 배당 일정 & 성장·캘린더",
    "🧾 해외주식 양도세 절세",
    "💱 환율 민감도 & 임계환율",
    "⚖️ 목표 비중 & 리밸런싱",
    "🔮 은퇴 현금흐름 시뮬레이터",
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

    st.subheader("종목·계좌별 평가 내역")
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
                width=0.45,
                text=text_trend_vals,
                textposition="outside",
            )
        ]
    )
    y_max_bar = max(y_trend_vals) * 1.2 if y_trend_vals else 35
    fig_bar.update_layout(
        height=330,
        bargap=0.35,
        xaxis=dict(type="category", title="기간 (1년 초과: 연도 / 1년 이내: 년/월)"),
        yaxis=dict(title="전체 자산 (억 원)", range=[0, y_max_bar], ticksuffix="억"),
        margin=dict(t=25, b=20, l=20, r=20),
    )
    st.plotly_chart(fig_bar, use_container_width=True)

with tab_div:
    col_d1, col_d2 = st.columns([3, 1.3])
    with col_d1:
        st.subheader("💰 배당 일정 D-Day · 정기/특별 구분 · 성장 & 실적 통합")
        st.caption("보유 종목의 배당락일 D-Day, 지급일, 성장 신호등, 연간 배당 지도(예상 패턴) 및 연도별 실제 수령 배당 실적을 한곳에서 확인합니다.")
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
        st.info("아직 수집된 공식 배당 기록이 없습니다. 우측 상단 **'📡 공식 배당 기록 자동 수집 실행'** 버튼을 누르면 보유 종목의 배당락일 D-Day·최근 배당일·정기/특별 배당 구분 및 월별 캘린더가 자동으로 채워집니다.")
    else:
        kst_today = datetime.now(timezone(timedelta(hours=9))).date()
        today_str = kst_today.strftime("%Y-%m-%d")

        agg_all = {}
        for s in data.get("stocks", []):
            tk = (s.get("ticker") or "").strip()
            if not tk:
                continue
            sh = float(s.get("shares", 0))
            pr = float(s.get("price", 0))
            curr = s.get("currency", "USD").upper()
            fx_m = fx_rate if curr == "USD" else 1.0
            acc_u = str(s.get("account", "")).upper()
            if any(k in acc_u for k in ["연금", "IRP", "RIA", "DC", "DB"]):
                net_m = 1.0
            elif "ISA" in acc_u:
                net_m = 0.901
            else:
                net_m = 0.846

            entry = agg_all.setdefault(tk, {
                "ticker": tk,
                "name": s.get("name", tk),
                "currency": curr,
                "shares": 0.0,
                "eval_krw": 0,
                "net_weight_shares": 0.0,
            })
            entry["shares"] += sh
            entry["eval_krw"] += round(sh * pr * fx_m)
            entry["net_weight_shares"] += sh * net_m

        unified_rows = []
        for tk, info in agg_all.items():
            t_info = div_tracking.get(tk)
            if not t_info:
                continue
            hist = classify_dividend_events(t_info.get("history", []))
            up_ex = str(t_info.get("upcoming_ex_date") or "").strip()
            up_pay = str(t_info.get("upcoming_pay_date") or "").strip()
            is_kr = info["currency"] == "KRW"

            if hist:
                past_evs = [e for e in hist if e["ex_div_date"] <= today_str]
                recent_ev = past_evs[-1] if past_evs else hist[-1]
                last_ex = recent_ev["ex_div_date"]
                last_pay = t_info.get("last_received_pay_date") or recent_ev.get("pay_date") or estimate_payment_date_from_ex(last_ex, is_kr)
                if last_pay == "-" or last_pay > today_str:
                    last_pay = estimate_payment_date_from_ex(last_ex, is_kr)
                last_dps = float(recent_ev["dps"])
                div_badge = "⭐ 특별" if recent_ev.get("div_type") == "특별" else "정기"
            else:
                last_ex = "-"
                last_pay = "-"
                last_dps = float(t_info.get("last_received_dps") or 0)
                div_badge = "정기"

            target_ex = up_ex if (up_ex and len(up_ex) >= 10) else (last_ex if len(last_ex) >= 10 else "")
            d_day_label = "공시 대기"
            sort_group = 2
            sort_days = 9999
            if target_ex:
                try:
                    ex_dt = datetime.strptime(target_ex[:10], "%Y-%m-%d").date()
                    diff = (ex_dt - kst_today).days
                    if diff == 0:
                        d_day_label = "🔥 D-Day (오늘)"
                        sort_group, sort_days = 0, 0
                    elif diff > 0:
                        d_day_label = f"⏳ D-{diff}"
                        sort_group, sort_days = 0, diff
                    else:
                        d_day_label = f"지급완료/경과 (D+{abs(diff)})"
                        sort_group, sort_days = 1, abs(diff)
                except Exception:
                    pass

            fx_m = fx_rate if info["currency"] == "USD" else 1.0
            est_net_krw = round(last_dps * info["net_weight_shares"] * fx_m)
            weight_pct = (info["eval_krw"] / calc["stock_total_krw"] * 100) if calc["stock_total_krw"] else 0.0

            unified_rows.append({
                "_sg": sort_group,
                "_sd": sort_days,
                "_ev": info["eval_krw"],
                "일정 상태": d_day_label,
                "종목명": f"{info['name']} ({tk})",
                "주식비중": f"{weight_pct:.1f}%",
                "구분": div_badge,
                "차기/최신 배당락일": up_ex if (up_ex and up_ex >= today_str) else last_ex,
                "예상/최근 지급일": up_pay if (up_pay and up_pay >= today_str) else last_pay,
                "직전 1주당 배당": format_dps_value(last_dps, info["currency"]),
                "보유수량": f"{info['shares']:g}주",
                "1회 예상 세후배당": f"{est_net_krw:,}원" if est_net_krw > 0 else "-",
            })

        if unified_rows:
            unified_rows.sort(key=lambda x: (x["_sg"], x["_sd"], -x["_ev"]))
            st.markdown("#### 1) 보유 종목 배당락일 D-Day · 지급일 · 1회 예상 세후 배당금 (전 종목 통합)")
            st.caption("다가오는 배당락일(D-Day 임박순)이 상단에 먼저 표시되며, 계좌별 세율(일반 15.4%, ISA 9.9%, 연금·RIA 비과세)을 자동 반영한 세후 수령액입니다.")
            df_uni = pd.DataFrame(unified_rows).drop(columns=["_sg", "_sd", "_ev"])
            st.dataframe(df_uni, use_container_width=True, hide_index=True)

        top5_histories = {}
        for s in top5_stocks:
            tk = s.get("ticker", "")
            t_info = div_tracking.get(tk)
            if t_info and t_info.get("history"):
                top5_histories[s.get("name", tk)] = {
                    "currency": s.get("currency", "USD").upper(),
                    "history": classify_dividend_events(t_info["history"]),
                }

        if top5_histories:
            st.divider()
            st.markdown("#### 2) 핵심 TOP 5 1주당 배당금 추이 (1년 이내: 월별 · 1년 초과: 연도별 총액) & 배당 성장 신호등")
            st.caption("각 종목별로 직전 해 대비 연간 1주당 배당 총액이 증가했으면 🔵(배당 성장), 감소했으면 🔴(배당 감소) 신호등으로 표시하며, 특별 배당이 포함된 회차는 ⭐로 표기합니다.")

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

            recent_ym_set = sorted(
                {
                    (int(ev["year"]), int(ev["month"]))
                    for info in top5_histories.values()
                    for ev in info["history"]
                    if (int(ev["year"]) * 12 + int(ev["month"])) >= cutoff_abs_month
                },
                reverse=True,
            )

            for (yr, mo) in recent_ym_set:
                row_dict = {"기간 구분": f"{yr % 100:02d}/{mo:02d} (월별)"}
                for name, info in top5_histories.items():
                    curr = info["currency"]
                    evs_m = [
                        ev for ev in info["history"]
                        if int(ev["year"]) == yr and int(ev["month"]) == mo
                    ]
                    m_sum = sum(float(ev["dps"]) for ev in evs_m)
                    has_spc_m = any(ev.get("div_type") == "특별" for ev in evs_m)
                    if m_sum > 0:
                        txt = format_dps_value(m_sum, curr)
                        row_dict[name] = f"{txt} (⭐특별)" if has_spc_m else txt
                    else:
                        row_dict[name] = "-"
                table_rows.append(row_dict)

            past_years = sorted(
                {
                    int(ev["year"])
                    for info in top5_histories.values()
                    for ev in info["history"]
                    if (int(ev["year"]) * 12 + int(ev["month"])) < cutoff_abs_month
                },
                reverse=True,
            )

            for yr in past_years:
                row_dict = {"기간 구분": f"{yr}년 (연간 총액)"}
                for name, info in top5_histories.items():
                    curr = info["currency"]
                    ym = yearly_dps_by_stock[name]
                    tot_dps = ym.get(yr, 0.0)
                    has_spc = any(int(ev["year"]) == yr and ev.get("div_type") == "특별" for ev in info["history"])
                    if tot_dps > 0:
                        val_str = format_dps_value(tot_dps, curr)
                        if has_spc:
                            val_str += " ⭐"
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

            df_div_trend = pd.DataFrame(table_rows)
            st.dataframe(df_div_trend, use_container_width=True, hide_index=True)

    render_dividend_tax_analysis(data, fx_rate)
    render_monthly_dividend_calendar(data, fx_rate)
    render_actual_dividend_ledger_chart(data)

with tab_us_tax:
    render_us_capital_gains_simulator(data, fx_rate)

with tab_fx:
    render_fx_sensitivity_analyzer(data, calc, fx_rate)

with tab_rebal:
    render_rebalancing_calculator(data, calc, fx_rate)

with tab_retire:
    render_retirement_simulator(data, calc, fx_rate)

with tab_stock:
    st.subheader("기존 보유 종목·계좌 수정")
    stocks = data.get("stocks", [])
    accounts_list = get_tracked_accounts(data)

    if stocks:
        stock_labels = [f"{s['name']} ({s['ticker']}) — [{s.get('account','')}] {float(s['shares']):g}주" for s in stocks]
        sel_idx = st.selectbox("수정할 종목·계좌 선택", range(len(stocks)), format_func=lambda i: stock_labels[i])
        target = stocks[sel_idx]

        with st.form("edit_stock_form"):
            c1, c2, c3 = st.columns(3)
            new_shares = c1.number_input("보유 수량", value=float(target["shares"]), min_value=0.0, step=1.0)
            unit_lbl = "현재 단가 (USD)" if target.get("currency", "USD") == "USD" else "현재 단가 (KRW)"
            new_price = c2.number_input(unit_lbl, value=float(target["price"]), min_value=0.0, step=0.01)
            cost_lbl = "평균 매수단가 (평단가, 선택 — 0이면 미입력)"
            new_avg_p = c3.number_input(cost_lbl, value=float(target.get("avg_price", 0) or 0), min_value=0.0, step=0.01)

            cur_acc = target.get("account", "")
            acc_idx = accounts_list.index(cur_acc) if cur_acc in accounts_list else 0
            sel_acc = st.selectbox("보유 계좌 선택", options=accounts_list, index=acc_idx)
            custom_acc_inline = st.text_input("또는 새 계좌 직접 입력 (입력 시 우선 적용)")

            col_save, col_live = st.columns(2)
            submitted = col_save.form_submit_button("💾 수정 내용 저장", use_container_width=True, type="primary")
            live_one = col_live.form_submit_button("🔄 실시간 주가 반영 후 저장", use_container_width=True)

            if submitted or live_one:
                final_price = new_price
                if live_one:
                    final_price, _ = fetch_stock_price(target["ticker"], new_price)
                final_acc = sel_acc
                if custom_acc_inline.strip() and is_valid_account_name(custom_acc_inline):
                    register_custom_account(data, custom_acc_inline.strip())
                    final_acc = custom_acc_inline.strip()
                target["shares"] = new_shares
                target["price"] = final_price
                target["avg_price"] = new_avg_p
                target["account"] = final_acc
                msg = persist_portfolio_state(data)
                st.success(f"{target['name']} [{final_acc}] 업데이트 완료! ({msg})")
                st.rerun()

    st.divider()
    st.subheader("신규 종목 또는 다른 계좌 추가 등록")
    with st.form("add_stock_form"):
        c1, c2, c3 = st.columns(3)
        mkt_sel = c1.selectbox("시장 구분", ["USD (미국)", "KRW (코스피)", "KRW (코스닥)"])
        raw_ticker = c2.text_input("티커 또는 한국 종목명 (예: AAPL, 삼성전자, 005930)")
        custom_name = c3.text_input("표시 종목명 (비워두면 자동 설정)")

        c4, c5, c6 = st.columns(3)
        add_shares = c4.number_input("보유 수량", min_value=0.0, value=1.0, step=1.0)
        add_avg_p = c5.number_input("평균 매수단가 (평단가, 선택 — 0이면 미입력)", min_value=0.0, value=0.0, step=0.01)
        add_price = c6.number_input("현재 단가 (0 입력 시 실시간 자동 조회)", min_value=0.0, value=0.0, step=0.01)

        add_acc = st.selectbox("보유 계좌 선택", options=accounts_list, index=0)
        add_submitted = st.form_submit_button("➕ 종목·계좌 등록", use_container_width=True)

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

            existing = next(
                (s for s in stocks if s.get("ticker", "").upper() == ticker.upper() and (s.get("account") or "").strip() == add_acc),
                None,
            )
            if existing:
                existing.update({"name": disp_name, "shares": add_shares, "price": final_p, "avg_price": add_avg_p})
            else:
                stocks.append({
                    "ticker": ticker,
                    "name": disp_name,
                    "market": market,
                    "shares": add_shares,
                    "price": final_p,
                    "avg_price": add_avg_p,
                    "currency": currency,
                    "account": add_acc,
                })
            msg = persist_portfolio_state(data)
            st.success(f"{disp_name} ({ticker}) [{add_acc}] 등록 완료! ({msg})")
            st.rerun()

    st.divider()
    st.subheader("전량 매도 / 종목 삭제 (현금 계좌 입금 연동)")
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

        if st.button("🗑️ 선택한 항목 삭제 실행", type="secondary"):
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
        matched = [f"{s['name']}({float(s['shares']):g}주)" for s in data.get("stocks", []) if (s.get("account") or "").strip() == acc]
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
            new_acc_target = st.text_input("변경할 새 계좌명")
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


