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
    "TIGER 미국배당다우존스": {"ticker": "4587
