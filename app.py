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
