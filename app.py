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


# ================= 국내 증권사 & 계좌 유형 마스터 목록 =================
OWNERS = ["본인", "배우자"]

KR_BROKERS = [
    "유안타증권", "하나증권", "한국투자증권", "한국증권금융",
    "미래에셋증권", "삼성증권", "키움증권", "NH투자증권", "KB증권",
    "신한투자증권", "토스증권", "카카오페이증권", "대신증권", "메리츠증권",
    "한화투자증권", "DB금융투자", "IBK투자증권", "SK증권", "교보증권",
    "LS증권", "현대차증권", "유진투자증권", "iM증권(하이투자)", "BNK투자증권",
    "다올투자증권", "부국증권", "신영증권", "케이프투자증권", "상상인증권",
]

# ✅ 증권 계좌와 연금 계좌 분리
ACCOUNT_TYPES = ["일반", "ISA", "RIA", "우리사주"]
PENSION_CATEGORIES = ["공적연금", "개인연금", "퇴직연금"]

LOCAL_TARGET_DIR = r"C:\자산관리"
LOCAL_DATA_FILE = os.path.join(LOCAL_TARGET_DIR, "portfolio_data.json") if os.name == "nt" else "portfolio_data.json"

DEFAULT_PORTFOLIO = {
    "meta": {
        "baseline_date": "2026-12-11",
        "baseline_month": "26/12",
        "fx_usd_krw": 1325.955,
        "notes": "위례 롯데캐슬 6403동 12층 추정 시세 17.20억 원, CMA-RP 32,528,956원 반영",
    },
    "real_estate": [{"name": "위례 롯데캐슬 6403동 12층", "value_krw": 1720000000, "note": "추정 시세", "naver_complex_no": "107549", "area_m2": 84}],
    "cash": [{"name": "CMA-RP 계좌", "value_krw": 32528956, "note": "현금성 유동성 자산"}],
    "pensions": [],
    "stocks": [
        {"ticker": "SCHD", "name": "SCHD", "market": "US", "shares": 4450, "price": 34.35, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "SCHD", "name": "SCHD", "market": "US", "shares": 4450, "price": 34.35, "avg_price": 0.0, "currency": "USD", "owner": "배우자", "broker": "유안타증권", "account_type": "일반", "account": "배우자 | 유안타증권 (일반)"},
        {"ticker": "DGRO", "name": "DGRO", "market": "US", "shares": 1329, "price": 78.12, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "VOO", "name": "VOO", "market": "US", "shares": 110, "price": 646.73, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "IVV", "name": "IVV", "market": "US", "shares": 38, "price": 706.65, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "VIG", "name": "VIG", "market": "US", "shares": 40, "price": 238.74, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "O", "name": "리얼티인컴 (O)", "market": "US", "shares": 179, "price": 58.6, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "ABBV", "name": "애브비 (ABBV)", "market": "US", "shares": 47, "price": 293.04, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "XOM", "name": "엑슨모빌 (XOM)", "market": "US", "shares": 57, "price": 161.01, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "PG", "name": "P&G (PG)", "market": "US", "shares": 8, "price": 173.73, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "GLDM", "name": "GLDM", "market": "US", "shares": 120, "price": 73.01, "avg_price": 0.0, "currency": "USD", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 564, "price": 78885, "avg_price": 74542.0, "currency": "KRW", "owner": "본인", "broker": "유안타증권", "account_type": "ISA", "account": "본인 | 유안타증권 (ISA)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 1883, "price": 78885, "avg_price": 61299.0, "currency": "KRW", "owner": "본인", "broker": "유안타증권", "account_type": "일반", "account": "본인 | 유안타증권 (일반)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 427, "price": 78885, "avg_price": 117332.0, "currency": "KRW", "owner": "본인", "broker": "유안타증권", "account_type": "RIA", "account": "본인 | 유안타증권 (RIA)"},
        {"ticker": "069500.KS", "name": "KODEX 200", "market": "KR", "shares": 9, "price": 78885, "avg_price": 75578.0, "currency": "KRW", "owner": "본인", "broker": "하나증권", "account_type": "일반", "account": "본인 | 하나증권 (일반)"},
        {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 174, "price": 1165000, "avg_price": 297310.34, "currency": "KRW", "owner": "본인", "broker": "하나증권", "account_type": "일반", "account": "본인 | 하나증권 (일반)"},
        {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 9, "price": 1165000, "avg_price": 26463.33, "currency": "KRW", "owner": "본인", "broker": "한국투자증권", "account_type": "일반", "account": "본인 | 한국투자증권 (일반)"},
        {"ticker": "000660.KS", "name": "SK하이닉스", "market": "KR", "shares": 52, "price": 1165000, "avg_price": 0.0, "is_free_grant": True, "currency": "KRW", "owner": "본인", "broker": "한국증권금융", "account_type": "우리사주", "account": "본인 | 한국증권금융 (우리사주)"},
        {"ticker": "082740.KS", "name": "한화엔진", "market": "KR", "shares": 1, "price": 26750, "avg_price": 0.0, "currency": "KRW", "owner": "본인", "broker": "하나증권", "account_type": "일반", "account": "본인 | 하나증권 (일반)"},
        {"ticker": "003470.KS", "name": "유안타증권", "market": "KR", "shares": 2, "price": 4095, "avg_price": 0.0, "currency": "KRW", "owner": "본인", "broker": "하나증권", "account_type": "일반", "account": "본인 | 하나증권 (일반)"},
    ],
    "dividend_tracking": {},
    "monthly_history": {},
}

KR_STOCK_PRESETS = {
    "KODEX 200": ("069500.KS", "KODEX 200"), "KODEX200": ("069500.KS", "KODEX 200"), "069500": ("069500.KS", "KODEX 200"),
    "PLUS 고배당주": ("161510.KS", "PLUS 고배당주"), "PLUS고배당주": ("161510.KS", "PLUS 고배당주"), "161510": ("161510.KS", "PLUS 고배당주"),
    "SK하이닉스": ("000660.KS", "SK하이닉스"), "SK하이닉스우": ("000665.KS", "SK하이닉스우"), "000660": ("000660.KS", "SK하이닉스"),
    "삼성전자": ("005930.KS", "삼성전자"), "005930": ("005930.KS", "삼성전자"), "삼성전자우": ("005935.KS", "삼성전자우"), "005935": ("005935.KS", "삼성전자우"),
    "한화엔진": ("082740.KS", "한화엔진"), "082740": ("082740.KS", "한화엔진"), "유안타증권": ("003470.KS", "유안타증권"), "003470": ("003470.KS", "유안타증권"),
    "TIGER 미국S&P500": ("360750.KS", "TIGER 미국S&P500"), "360750": ("360750.KS", "TIGER 미국S&P500"),
    "TIGER 미국배당다우존스": ("458730.KS", "TIGER 미국배당다우존스"), "458730": ("458730.KS", "TIGER 미국배당다우존스"),
    "ACE KRX금현물": ("411060.KS", "ACE KRX금현물"), "411060": ("411060.KS", "ACE KRX금현물"),
    # 주요 상장형 TDF ETF
    "TIGER TDF2045": ("429010.KS", "TIGER TDF2045"),
    "KODEX TDF2030액티브": ("433500.KS", "KODEX TDF2030액티브"),
    "KODEX TDF2040액티브": ("433510.KS", "KODEX TDF2040액티브"),
    "KODEX TDF2050액티브": ("433520.KS", "KODEX TDF2050액티브"),
    "ACE TDF2030액티브": ("434720.KS", "ACE TDF2030액티브"),
    "ACE TDF2050액티브": ("434740.KS", "ACE TDF2050액티브"),
}


# ================= 계좌 파싱 & 정규화 유틸 =================
def make_account_label(owner: str, broker: str, acc_type: str) -> str:
    return f"{owner} | {broker} ({acc_type})"


def parse_account_fields(s: dict) -> tuple:
    """기존 문자열 account 필드에서도 owner, broker, account_type을 자동 분리 (우리사주 -> 한국증권금융 우선 교정)"""
    raw = str(s.get("account") or "")
    owner = s.get("owner") or ("배우자" if any(k in raw for k in ("배우자", "와이프", "SPOUSE")) else "본인")

    acc_type = s.get("account_type")
    if not acc_type:
        acc_type = "일반"
        for t in ("우리사주", "ISA", "RIA", "연금저축", "IRP", "일반"):
            if t.upper() in raw.upper():
                acc_type = t
                break

    if acc_type == "우리사주" or "증권금융" in raw:
        return owner, "한국증권금융", acc_type

    broker = s.get("broker")
    if not broker:
        broker = "기타증권"
        for b in KR_BROKERS:
            if b in raw:
                broker = b
                break
        else:
            for b in KR_BROKERS:
                short = b.replace("증권", "").replace("투자", "")
                if short and short in raw:
                    broker = b
                    break

    return owner, broker, acc_type


def sanitize_portfolio(data: dict) -> dict:
    for s in data.get("stocks", []):
        o, b, t = parse_account_fields(s)
        s["owner"], s["broker"], s["account_type"] = o, b, t
        s["account"] = make_account_label(o, b, t)
        s.setdefault("avg_price", float(s.get("avg_cost", 0) or 0))
    if not isinstance(data.get("pensions"), list):
        data["pensions"] = []
    if not isinstance(data.get("dividend_tracking"), dict):
        data["dividend_tracking"] = {}
    if not isinstance(data.get("monthly_history"), dict):
        data["monthly_history"] = {}
    return data


# ================= 월별 자산 추이(스냅샷) 관리 =================
def update_monthly_snapshot(data: dict, calc: dict, fx_rate: float) -> bool:
    """2026-12부터 시작. 지난 달은 말일 기준으로 자동 고정하고, 현재 달만 하루하루 최신 값으로 갱신"""
    hist = data.setdefault("monthly_history", {})
    now_kst = datetime.now(timezone(timedelta(hours=9)))
    now_ym = now_kst.strftime("%Y-%m")
    today_str = now_kst.strftime("%Y-%m-%d %H:%M")

    changed = False

    # 1) 지난 달 데이터는 locked=True로 자동 고정 (다시 건드리지 않음)
    for ym, rec in hist.items():
        if ym < now_ym and not rec.get("locked", False):
            rec["locked"] = True
            changed = True

    # 2) 현재 달(예: 2026-12, 해가 바뀌면 2027-01)은 항상 최신 값으로 업데이트
    new_rec = {
        "total_krw": int(calc["total_asset_krw"]),
        "stock_krw": int(calc["stock_total_krw"]),
        "pension_krw": int(calc["pension_total_krw"]),
        "re_krw": int(calc["re_total_krw"]),
        "cash_krw": int(calc["cash_total_krw"]),
        "fx_rate": round(float(fx_rate), 2),
        "updated_at": today_str,
        "locked": False,
    }
    if hist.get(now_ym) != new_rec:
        hist[now_ym] = new_rec
        changed = True

    return changed


def render_monthly_history_tab(data: dict, calc: dict, fx_rate: float) -> None:
    st.subheader("📅 월별 자산 변화 추이 (12월부터 자동 기록)")
    st.caption("지난 달은 **말일 기준으로 자동 고정**되며, **이번 달**만 갱신할 때마다 하루하루 변합니다. 해가 바뀌면 12월은 고정되고 1월부터 새로 기록됩니다.")

    hist = data.setdefault("monthly_history", {})
    now_ym = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m")

    # 12월(또는 현재 달) 기록이 아직 없으면 화면에 바로 현재 기준으로 초기화
    if now_ym not in hist:
        update_monthly_snapshot(data, calc, fx_rate)

    if st.button(f"📌 {now_ym} 자산 스냅샷 지금 갱신·저장", type="primary", use_container_width=True):
        update_monthly_snapshot(data, calc, fx_rate)
        msg = persist_portfolio_state(data)
        st.success(f"{now_ym} 스냅샷 저장 완료 ({msg})")
        st.rerun()

    yms = sorted(hist.keys())
    cur_rec = hist.get(now_ym, {})
    cur_total = int(cur_rec.get("total_krw", calc["total_asset_krw"]))

    # 전월 대비 증감 계산
    prev_yms = [m for m in yms if m < now_ym]
    if prev_yms:
        prev_ym = prev_yms[-1]
        prev_total = int(hist[prev_ym].get("total_krw", 0))
        diff = cur_total - prev_total
        diff_pct = (diff / prev_total * 100) if prev_total > 0 else 0.0
        delta_txt = f"{diff/1e4:+,.0f}만 원 ({diff_pct:+.2f}%) vs {prev_ym}"
    else:
        delta_txt = "첫 기록 월 (다음 달부터 증감 비교)"

    k1, k2, k3 = st.columns(3)
    k1.metric(f"이번 달 ({now_ym}) 진행 중 자산", f"{cur_total/1e8:.2f}억 원", delta_txt)
    k2.metric("기록된 총 개월 수", f"{len(yms)}개월", f"시작: {yms[0]}")
    k3.metric("말일 확정 완료", f"{sum(1 for m in yms if m < now_ym)}개월", "자동 잠금 보호됨")

    # 그래프용 데이터 (억 원 단위)
    tot_eok = [round(int(hist[m].get("total_krw", 0)) / 1e8, 2) for m in yms]
    re_eok = [round(int(hist[m].get("re_krw", 0)) / 1e8, 2) for m in yms]
    st_eok = [round(int(hist[m].get("stock_krw", 0)) / 1e8, 2) for m in yms]
    pn_eok = [round(int(hist[m].get("pension_krw", 0)) / 1e8, 2) for m in yms]
    cs_eok = [round(int(hist[m].get("cash_krw", 0)) / 1e8, 2) for m in yms]

    st.markdown("#### 1) 월별 총자산 변화 추이")
    fig_tot = go.Figure()
    bar_colors = ["#0ea5e9" if m == now_ym else "#64748b" for m in yms]
    fig_tot.add_trace(go.Bar(
        x=yms, y=tot_eok, name="총자산 (억 원)",
        marker_color=bar_colors,
        text=[f"{v:.2f}억" for v in tot_eok], textposition="outside",
    ))
    fig_tot.add_trace(go.Scatter(
        x=yms, y=tot_eok, mode="lines+markers", name="추세선",
        line=dict(color="#1d4ed8", width=3),
    ))
    fig_tot.update_layout(
        height=320, barmode="group",
        yaxis=dict(title="총자산 (억 원)", range=[0, max(tot_eok + [1]) * 1.18]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(t=35, b=20, l=20, r=20),
    )
    show_chart(fig_tot)

    st.markdown("#### 2) 월별 자산 구성 비중 (부동산 · 증권 · 연금 · CMA)")
    fig_stk = go.Figure()
    fig_stk.add_trace(go.Bar(x=yms, y=re_eok, name="부동산", marker_color="#2563eb"))
    fig_stk.add_trace(go.Bar(x=yms, y=st_eok, name="증권(주식)", marker_color="#16a34a"))
    fig_stk.add_trace(go.Bar(x=yms, y=pn_eok, name="연금", marker_color="#0d9488"))
    fig_stk.add_trace(go.Bar(x=yms, y=cs_eok, name="현금(CMA)", marker_color="#f59e0b"))
    fig_stk.update_layout(
        barmode="stack", height=300,
        yaxis=dict(title="금액 (억 원)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(t=30, b=20, l=20, r=20),
    )
    show_chart(fig_stk)

    # 월별 상세 표
    st.markdown("#### 3) 월별 스냅샷 상세 내역")
    rows = []
    for m in reversed(yms):
        r = hist[m]
        val = int(r.get("total_krw", 0))
        is_cur = (m == now_ym)
        status = "🔄 진행 중 (당월)" if is_cur else "🔒 말일 확정"
        rows.append({
            "연월": m,
            "상태": status,
            "총자산": f"{val/1e8:.2f}억 원",
            "증권(주식)": f"{int(r.get('stock_krw', 0))/1e8:.2f}억",
            "연금": f"{int(r.get('pension_krw', 0))/1e8:.2f}억",
            "부동산": f"{int(r.get('re_krw', 0))/1e8:.2f}억",
            "현금(CMA)": f"{int(r.get('cash_krw', 0))/1e4:,.0f}만",
            "최종 갱신": r.get("updated_at", "-"),
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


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


@st.cache_data(ttl=3600, show_spinner=False)
def search_ticker_auto(query: str) -> tuple:
    """종목명(한글/영문, 띄어쓰기 무관)을 넣으면 (티커, 정식종목명, 시장, 통화)를 자동 반환"""
    raw = (query or "").strip()
    if not raw:
        return "", "", "US", "USD"

    norm = re.sub(r"\s+", "", raw).upper()

    # 1) 프리셋 매칭 (띄어쓰기 무시)
    for k, (tk, nm) in KR_STOCK_PRESETS.items():
        if re.sub(r"\s+", "", k).upper() == norm:
            return tk, nm, "KR", "KRW"

    # 2) 이미 6자리 숫자 코드이거나 .KS/.KQ 티커인 경우
    if raw.upper().endswith((".KS", ".KQ")):
        return raw.upper(), raw, "KR", "KRW"
    if raw.isdigit() and len(raw) == 6:
        return f"{raw}.KS", raw, "KR", "KRW"

    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

    # 3) 한글이 포함되거나 국내 ETF 키워드면 네이버 금융 자동완성 API로 실시간 코드 검색
    is_kr_hint = bool(re.search(r"[가-힣]", raw)) or any(
        raw.upper().startswith(p) for p in ("KODEX", "TIGER", "PLUS", "ACE", "SOL", "RISE", "HANARO", "TIMEFOLIO", "KBSTAR", "ARIRANG")
    )
    if is_kr_hint:
        try:
            url = f"https://ac.stock.naver.com/ac?q={quote(raw)}&target=stock"
            with urlopen(Request(url, headers=headers), timeout=4) as resp:
                items = json.loads(resp.read().decode("utf-8")).get("items", [])
                for it in items:
                    code = str(it.get("code", "")).strip()
                    name = str(it.get("name", raw)).strip()
                    if len(code) == 6 and code.isdigit():
                        type_code = str(it.get("typeCode", "")).upper()
                        suffix = "KQ" if "KOSDAQ" in type_code else "KS"
                        return f"{code}.{suffix}", name, "KR", "KRW"
        except Exception:
            pass

    # 4) 미국 주식/ETF 또는 네이버 실패 시 Yahoo Finance 검색 API
    try:
        url = f"https://query1.finance.yahoo.com/v1/finance/search?q={quote(raw)}&quotesCount=3"
        with urlopen(Request(url, headers=headers), timeout=4) as resp:
            quotes = json.loads(resp.read().decode("utf-8")).get("quotes", [])
            if quotes:
                q0 = quotes[0]
                sym = str(q0.get("symbol", raw.upper())).strip().upper()
                nm = str(q0.get("shortname") or q0.get("longname") or sym).strip()
                is_kr_sym = sym.endswith((".KS", ".KQ"))
                return sym, nm, ("KR" if is_kr_sym else "US"), ("KRW" if is_kr_sym else "USD")
    except Exception:
        pass

    # 5) 모두 실패 시 입력값 그대로 반환
    return (raw, raw, "KR", "KRW") if is_kr_hint else (raw.upper(), raw.upper(), "US", "USD")


def resolve_kr_ticker(user_input: str, default_suffix: str = "KS") -> tuple:
    tk, nm, _, _ = search_ticker_auto(user_input)
    return tk, nm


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
        data = sanitize_portfolio(json.loads(base64.b64decode(p.get("content", "")).decode("utf-8")))
        return data, p.get("sha", ""), "GitHub 클라우드 동기화 완료"
    except Exception as e:
        return None, "", f"GitHub 불러오기 실패 ({e})"


def github_save_data(cfg: dict, data: dict, sha: str = "", max_retries: int = 3) -> tuple:
    api_url = f"https://api.github.com/repos/{cfg['repo']}/contents/{cfg['path']}"
    sanitize_portfolio(data)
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
            st.session_state.update({"portfolio_data": sanitize_portfolio(json.load(f)), "github_sha": "", "sync_status": f"로컬 로드 ({LOCAL_DATA_FILE})"})
        return
    st.session_state.update({"portfolio_data": sanitize_portfolio(json.loads(json.dumps(DEFAULT_PORTFOLIO))), "github_sha": "", "sync_status": "기본 포트폴리오 로드됨"})


def persist_portfolio_state(data: dict) -> str:
    sanitize_portfolio(data)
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
    tk = (ticker or "").strip().upper()
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

    is_kr = tk.endswith((".KS", ".KQ")) or (tk.isdigit() and len(tk) == 6)
    if is_kr:
        code = tk.split(".")[0]
        try:
            url = f"https://m.stock.naver.com/api/stock/{code}/basic"
            with urlopen(Request(url, headers=headers), timeout=4) as resp:
                p = json.loads(resp.read().decode("utf-8"))
                raw_price = str(p.get("closePrice") or "").replace(",", "").strip()
                if raw_price:
                    return float(raw_price), "네이버 금융 실시간"
        except Exception:
            pass

    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(tk)}?range=1d&interval=1m"
        with urlopen(Request(url, headers=headers), timeout=4) as resp:
            price = json.loads(resp.read().decode("utf-8"))["chart"]["result"][0]["meta"].get("regularMarketPrice")
            if price:
                return float(price), "Yahoo Finance 실시간"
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
        owner, broker, acc_type = parse_account_fields(item)
        acc = make_account_label(owner, broker, acc_type)
        e = acc_sum.setdefault(acc, {"명의": owner, "증권사": broker, "계좌유형": acc_type, "평가금액": 0, "종목수": 0, "보유종목": []})
        e["평가금액"] += krw_val
        e["종목수"] += 1
        e["보유종목"].append(f"{item.get('name', item.get('ticker', ''))}({sh:g}주)")
        stock_rows.append({"명의": owner, "증권사": broker, "계좌유형": acc_type, "종목명": item.get("name", ""), "티커": item.get("ticker", ""), "보유수량": sh, "매입단가": c_txt, "현재단가": p_txt, "수익률": ret_txt, "평가손익": pnl_txt, "원화환산액": krw_val})

    st_tot = us_krw + kr_krw
    for r in stock_rows:
        r["비중(%)"] = round(r["원화환산액"] / st_tot * 100, 1) if st_tot else 0.0
    acc_rows = sorted(acc_sum.values(), key=lambda x: x["평가금액"], reverse=True)
    for ar in acc_rows:
        ar["비중(%)"] = round(ar["평가금액"] / st_tot * 100, 1) if st_tot else 0.0
        ar["보유종목"] = ", ".join(ar["보유종목"])

    # ✅ 연금 합계 계산 (공적연금 / 개인연금 / 퇴직연금 — 종목형 + 금액형 모두 합산)
    pensions = data.get("pensions", [])
    pension_pub = 0
    pension_pri = 0
    pension_ret = 0
    pension_stock_rows = []

    for p in pensions:
        cat = p.get("category", "개인연금")
        if p.get("is_holding") or p.get("ticker"):
            sh = float(p.get("shares", 0) or 0)
            pr = float(p.get("price", 0) or 0)
            avg_p = float(p.get("avg_price", 0) or 0)
            is_usd = str(p.get("currency", "KRW")).upper() == "USD"
            fx_m = fx_rate if is_usd else 1.0
            krw_val = round(sh * pr * fx_m)
            pension_stock_rows.append({
                "명의": p.get("owner", "본인"),
                "연금유형": cat,
                "증권사": p.get("broker", "기타"),
                "종목명": p.get("name", ""),
                "티커": p.get("ticker", ""),
                "보유수량": sh,
                "현재단가": f"${pr:,.2f}" if is_usd else f"{pr:,.0f}원",
                "수익률": f"{(pr - avg_p) / avg_p * 100:+.1f}%" if avg_p > 0 else "-",
                "평가금액(원)": krw_val,
            })
        else:
            krw_val = int(p.get("value_krw", 0) or 0)

        if cat == "공적연금":
            pension_pub += krw_val
        elif cat == "퇴직연금":
            pension_ret += krw_val
        else:
            pension_pri += krw_val

    pension_tot = pension_pub + pension_pri + pension_ret
    re_tot = sum(int(x.get("value_krw", 0)) for x in data.get("real_estate", []))
    cash_tot = sum(int(x.get("value_krw", 0)) for x in data.get("cash", []))

    return {
        "fx_rate": fx_rate,
        "stock_rows": stock_rows,
        "account_rows": acc_rows,
        "pension_stock_rows": pension_stock_rows,
        "us_total_usd": us_usd,
        "us_total_krw": us_krw,
        "kr_total_krw": kr_krw,
        "stock_total_krw": st_tot,
        "pension_pub_krw": pension_pub,
        "pension_pri_krw": pension_pri,
        "pension_ret_krw": pension_ret,
        "pension_total_krw": pension_tot,
        "invest_total_krw": st_tot + pension_tot,  # ✅ 증권 + 연금 합산
        "re_total_krw": re_tot,
        "cash_total_krw": cash_tot,
        "total_asset_krw": re_tot + st_tot + pension_tot + cash_tot,  # ✅ 전체 총자산
    }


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
        o, b, t = parse_account_fields(s)
        acc = make_account_label(o, b, t)
        acc_g[acc] = (acc_g.get(acc, (0, t))[0] + g, t)
    tot_g, tot_n = 0, 0
    for acc, (g, t) in acc_g.items():
        tot_g += g
        tax = 0 if t in ("연금저축", "IRP", "RIA") else (round(max(0, g - isa_limit) * 0.099) if t == "ISA" else round(g * 0.154))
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
        rows.append({"종목명": names[tk], "티커": tk, "산출기간": f"{vy[0]}~{vy[-1]}년", "연평균 배당성장률": f"{cagr:+.2f}%", "평가금액(원)": ev_krw})
    if w_tot <= 0:
        return 7.0, []
    for r in rows:
        r["비중"] = f"{r['평가금액(원)'] / w_tot * 100:.1f}%"
        r["평가금액(원)"] = f"{r['평가금액(원)']:,}원"
    return max(0.0, min(15.0, round(w_sum / w_tot, 1))), rows


# ================= 각 탭 렌더링 함수 =================
def render_monthly_dividend_calendar(data: dict, fx_rate: float) -> None:
    st.divider()
    st.markdown("#### 3) 📅 연간 배당 현금흐름 지도 (최근 12개월 공시 기준 · 정기 vs ⭐ 특별)")
    dt_map, stocks = data.get("dividend_tracking", {}), data.get("stocks", [])
    if not dt_map or not stocks:
        st.info("상단의 **'📡 공식 배당 기록 자동 수집'** 버튼을 누르면 1월~12월 배당 캘린더가 생성됩니다.")
        return

    now = datetime.now()
    cutoff = now.year * 12 + now.month - 11
    m_reg, m_spc, m_stocks = {m: 0 for m in range(1, 13)}, {m: 0 for m in range(1, 13)}, {m: {} for m in range(1, 13)}

    for s in stocks:
        tk = (s.get("ticker") or "").strip()
        if tk not in dt_map:
            continue
        hist = classify_dividend_events(dt_map[tk].get("history", []))
        evs = [e for e in hist if int(e.get("year", 0)) * 12 + int(e.get("month", 0)) >= cutoff] or [e for e in hist if int(e.get("year", 0)) == now.year - 1]
        _, _, t = parse_account_fields(s)
        net_m = 1.0 if t in ("연금저축", "IRP", "RIA") else (0.901 if t == "ISA" else 0.846)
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
            else:
                m_reg[pm] += net_krw
                lbl = s.get("name", tk)
            m_stocks[pm][lbl] = m_stocks[pm].get(lbl, 0) + net_krw

    tot_reg, tot_spc = sum(m_reg.values()), sum(m_spc.values())
    tot_all = tot_reg + tot_spc
    if tot_all <= 0:
        st.info("최근 12개월 내 배당 지급 이력이 없습니다.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("연간 정기 배당금 (세후)", f"{tot_reg:,.0f} 원", f"월 평균 {round(tot_reg/12):,}원")
    c2.metric("연간 ⭐ 특별 배당금 (세후)", f"{tot_spc:,.0f} 원", f"비중 {tot_spc/tot_all*100:.1f}%" if tot_spc > 0 else "특별배당 없음")
    c3.metric("배당 유입 개월 수", f"연간 {sum(1 for m in range(1,13) if m_reg[m]+m_spc[m]>0)}개월")

    mlbl = [f"{m}월" for m in range(1, 13)]
    rm, sm = [round(m_reg[m] / 1e4, 1) for m in range(1, 13)], [round(m_spc[m] / 1e4, 1) for m in range(1, 13)]
    tlbl = [f"{rm[i]+sm[i]:,.1f}만" if rm[i] + sm[i] > 0 else "" for i in range(12)]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=mlbl, y=rm, name="정기 배당 (만 원)", marker_color="#0ea5e9", text=(tlbl if tot_spc <= 0 else None), textposition="outside", hovertemplate="%{x}<br>정기: %{y:,.1f}만 원<extra></extra>"))
    if tot_spc > 0:
        fig.add_trace(go.Bar(x=mlbl, y=sm, name="⭐ 특별 배당 (만 원)", marker_color="#f59e0b", text=tlbl, textposition="outside", hovertemplate="%{x}<br>특별: %{y:,.1f}만 원<extra></extra>"))
    fig.update_layout(barmode="stack", height=320, yaxis=dict(title="세후 예상 배당금 (만 원)", range=[0, max([rm[i]+sm[i] for i in range(12)]+[10])*1.2], ticksuffix="만"), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1), margin=dict(t=35, b=20, l=20, r=20))
    show_chart(fig)

    st.dataframe(pd.DataFrame([{
        "지급 월": f"{m}월", "정기(세후)": f"{m_reg[m]:,}원", "⭐특별(세후)": (f"{m_spc[m]:,}원" if m_spc[m] > 0 else "-"),
        "합계(세후)": f"{m_reg[m]+m_spc[m]:,}원", "종목 내역": ", ".join(f"{k}({v/1e4:,.1f}만)" for k, v in sorted(m_stocks[m].items(), key=lambda x: x[1], reverse=True)) or "-",
    } for m in range(1, 13)]), use_container_width=True, hide_index=True)


def render_dividend_tax_analysis(data: dict, fx_rate: float) -> None:
    st.divider()
    st.markdown("#### 2) 🧾 계좌별 세후 예상 배당금 & 개인별 종합과세(연 2,000만 원) 한도")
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
        owner, broker, acc_type = parse_account_fields(s)
        acc = make_account_label(owner, broker, acc_type)
        if acc_type in ("연금저축", "IRP", "RIA"):
            rate, subj = 0.0, False
        elif acc_type == "ISA":
            rate, subj = 0.099, False
        else:
            rate, subj = 0.154, True
        rows.append({"계좌": acc, "명의": owner, "과세구분": acc_type, "적용세율": rate, "종합과세합산": subj, "정기": reg, "특별": spc, "합계": reg + spc})

    df_c = pd.DataFrame(rows)
    if df_c["합계"].sum() <= 0:
        st.info("상단의 **'📡 공식 배당 기록 자동 수집'** 버튼을 먼저 눌러주세요.")
        return

    c1, c2, c3 = st.columns(3)
    isa_lim = 2_000_000 if "일반형" in c1.selectbox("ISA 비과세 한도", ["일반형 (200만 원)", "서민형 (400만 원)"]) else 4_000_000
    me_int = c2.number_input("본인 기타 이자소득 (만 원)", min_value=0, value=0, step=50) * 10_000
    sp_int = c3.number_input("배우자 기타 이자소득 (만 원)", min_value=0, value=0, step=50) * 10_000

    acc_df = df_c.groupby(["계좌", "명의", "과세구분", "적용세율", "종합과세합산"], as_index=False)[["정기", "특별", "합계"]].sum()
    acc_df["세금"] = acc_df.apply(lambda r: round(max(0, r["합계"] - isa_lim) * 0.099) if r["과세구분"] == "ISA" else round(r["합계"] * r["적용세율"]), axis=1)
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


def render_us_capital_gains_simulator(data: dict, fx_rate: float) -> None:
    st.subheader("🧾 해외주식 양도소득세(연 250만 원 비과세) & 손익통산 시뮬레이터")
    us_h = [s for s in data.get("stocks", []) if s.get("currency", "").upper() == "USD" and float(s.get("shares", 0)) > 0 and float(s.get("avg_price", 0)) > 0 and parse_account_fields(s)[2] == "일반"]
    if not us_h:
        st.info("매수 평단가가 입력된 일반 계좌 해외주식(USD) 종목이 없습니다. **'💹 증권 계좌·종목 관리'** 탭에서 평단가를 입력해 주세요.")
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
        rows.append({"계좌": s.get("account", "-"), "종목명": s.get("name"), "보유수량": f"{sh:,.0f}주", "평가손익(원)": f"{int(round(tot_g)):+,}원", "전량매도 예상세금": f"{int(round(tax_all)):,}원", "절세 가이드": guide})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def render_retirement_simulator(data: dict, calc: dict, fx_rate: float) -> None:
    st.subheader("🔮 은퇴 현금흐름 복리 시뮬레이터")
    st_krw, c_krw = int(calc["stock_total_krw"]), int(calc["cash_total_krw"])
    p_krw = int(calc["pension_total_krw"])
    c1, c2, c3 = st.columns(3)
    inc_cash = c1.checkbox("시작 원금에 CMA 포함", value=True)
    inc_pension = c1.checkbox("시작 원금에 연금 포함", value=False)
    excl_spc = c1.checkbox("일회성 특별 배당 제외", value=True)
    init_cap = st_krw + (c_krw if inc_cash else 0) + (p_krw if inc_pension else 0)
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
  .block-container { padding-top: 3.0rem; padding-bottom: 3rem; max-width: 1180px; }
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
                if "실시간" in p_cache[tk][1]:
                    s["price"] = p_cache[tk][0]
                    updated.add(tk)
        # ✅ 연금(IRP·퇴직연금·개인연금)에 등록된 ETF / TDF 실시간 시세 자동 갱신
        for p in data.get("pensions", []):
            tk = (p.get("ticker") or "").strip()
            if tk and tk != "MANUAL":
                if tk not in p_cache:
                    p_cache[tk] = fetch_stock_price(tk, float(p.get("price", 0) or 0))
                if "실시간" in p_cache[tk][1]:
                    p["price"] = p_cache[tk][0]
                    updated.add(tk)
        d_ok, d_tot = sync_all_official_dividends(data)
        # ✅ 시세 갱신 시 이번 달 자산 스냅샷 자동 업데이트 (지난 달은 자동 고정)
        calc_tmp = calculate_portfolio(data, new_fx)
        update_monthly_snapshot(data, calc_tmp, new_fx)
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

# ✅ 현재 달(2026-12) 자동 초기화 & 해가 바뀌면 지난 달 자동 고정
if update_monthly_snapshot(data, calc, fx_rate):
    st.session_state["portfolio_data"] = data

# ✅ 상단 KPI: 전체 자산(증권+연금+부동산+현금), 증권, 연금, 부동산/현금, 환율
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("전체 자산 합계", f"{calc['total_asset_krw']/1e8:.2f}억 원", f"{calc['total_asset_krw']:,}원")
k2.metric("증권 (주식·ETF)", f"{calc['stock_total_krw']/1e8:.2f}억 원", f"미 {calc['us_total_krw']/1e8:.2f}억 / 국 {calc['kr_total_krw']/1e8:.2f}억")
k3.metric("연금 (공적·개인·퇴직)", f"{calc['pension_total_krw']/1e8:.2f}억 원", f"증권+연금 {calc['invest_total_krw']/1e8:.2f}억")
k4.metric("부동산 / 현금(CMA)", f"{(calc['re_total_krw']+calc['cash_total_krw'])/1e8:.2f}억 원", f"부동산 {calc['re_total_krw']/1e8:.2f}억 + {calc['cash_total_krw']/1e4:,.0f}만")
k5.metric("적용 환율 (USD/KRW)", f"{fx_rate:,.2f}원", f"기준일: {data['meta'].get('baseline_date', '')}")

with st.expander("🏆 시장 대비 수익률 비교 (버튼 클릭 시 조회)", expanded=False):
    if st.button("📊 시장 대비 수익률 조회", key="btn_bench"):
        with st.spinner("S&P 500, KOSPI 및 보유 종목 비교 중..."):
            st.session_state["bench_cache"] = compute_benchmark_and_portfolio_returns(data, fx_rate)
    bench = st.session_state.get("bench_cache")
    if bench:
        fmt_r = lambda v: f"{v:+.2f}%" if v is not None else "-"
        fmt_a = lambda p, b: f"{p-b:+.2f}%p" if (p is not None and b is not None) else "-"
        st.dataframe(pd.DataFrame([{"비교 기간": lbl, "내 주식": fmt_r(bench["port_rets"].get(k)), "S&P 500": fmt_r(bench["sp500_rets"].get(k)), "vs S&P": fmt_a(bench["port_rets"].get(k), bench["sp500_rets"].get(k)), "KOSPI": fmt_r(bench["kospi_rets"].get(k)), "vs KOSPI": fmt_a(bench["port_rets"].get(k), bench["kospi_rets"].get(k))} for lbl, k in (("1개월", "1M"), ("3개월", "3M"), ("YTD", "YTD"), ("1년", "1Y"))]), use_container_width=True, hide_index=True)

# ================= 8개 핵심 탭 (월별 자산 추이 탭 포함) =================
tab_dash, tab_history, tab_div, tab_us_tax, tab_retire, tab_manage, tab_pension, tab_re_cash = st.tabs([
    "📈 리포트 & 차트",
    "📅 월별 자산 추이",
    "💰 배당 일정 & 캘린더",
    "🧾 해외주식 양도세 절세",
    "🔮 은퇴 시뮬레이터",
    "💹 증권 계좌·종목 관리",
    "🏦 연금 관리",
    "🏠 부동산·CMA 관리",
])

with tab_dash:
    cp1, cp2 = st.columns(2)
    with cp1:
        st.subheader("전체 자산 비중 (증권·연금·부동산·CMA)")
        ft = go.Figure(go.Pie(
            labels=["부동산", "증권(주식)", "연금", "현금성(CMA)"],
            values=[calc["re_total_krw"], calc["stock_total_krw"], calc["pension_total_krw"], calc["cash_total_krw"]],
            hole=0.45, textinfo="label+percent",
            marker=dict(colors=["#2563eb", "#16a34a", "#0d9488", "#f59e0b"]),
        ))
        ft.update_layout(height=280, margin=dict(t=10, b=10, l=10, r=10), showlegend=False)
        show_chart(ft)
    with cp2:
        st.subheader("미국 vs 국내 주식 비중")
        fs = go.Figure(go.Pie(labels=["미국 주식/ETF", "국내 주식/ETF"], values=[calc["us_total_krw"], calc["kr_total_krw"]], hole=0.45, textinfo="label+percent", marker=dict(colors=["#0284c7", "#7c3aed"])))
        fs.update_layout(height=280, margin=dict(t=10, b=10, l=10, r=10), showlegend=False)
        show_chart(fs)

    st.subheader("증권 계좌별 자산 요약 (명의 / 증권사 / 유형 분리)")
    if calc["account_rows"]:
        df_a = pd.DataFrame(calc["account_rows"])
        df_a["평가금액"] = df_a["평가금액"].map(lambda x: f"{x:,}원")
        st.dataframe(df_a, use_container_width=True, hide_index=True)

    st.subheader("연금 계좌 보유 종목 (IRP · 퇴직연금 · 개인연금)")
    if calc["pension_stock_rows"]:
        df_ps = pd.DataFrame(calc["pension_stock_rows"])
        df_ps["평가금액(원)"] = df_ps["평가금액(원)"].map(lambda x: f"{x:,}원")
        st.dataframe(df_ps, use_container_width=True, hide_index=True)

    manual_pensions = [p for p in data.get("pensions", []) if not (p.get("is_holding") or p.get("ticker"))]
    if manual_pensions:
        st.subheader("연금 총액 항목 (공적연금 · 공모펀드 등)")
        df_pm = pd.DataFrame([{
            "명의": p.get("owner", "본인"),
            "연금유형": p.get("category", "공적연금"),
            "관리 증권사/기관": p.get("broker", "증권사 미지정"),
            "상품명": p.get("name", ""),
            "평가액(원)": f"{int(p.get('value_krw', 0) or 0):,}원",
            "월 납입액": f"{int(p.get('monthly_krw', 0) or 0):,}원" if p.get("monthly_krw") else "-",
            "메모": p.get("note", ""),
        } for p in manual_pensions])
        st.dataframe(df_pm, use_container_width=True, hide_index=True)

    if not calc["pension_stock_rows"] and not manual_pensions:
        st.caption("등록된 연금 계좌가 없습니다. **'🏦 연금 관리'** 탭에서 공적연금·개인연금·퇴직연금을 추가해 보세요.")

    st.subheader("전 종목 상세 평가 내역 (증권)")
    if calc["stock_rows"]:
        df_s = pd.DataFrame(calc["stock_rows"])
        df_s["원화환산액"] = df_s["원화환산액"].map(lambda x: f"{x:,}원")
        st.dataframe(df_s, use_container_width=True, hide_index=True)

with tab_history:
    render_monthly_history_tab(data, calc, fx_rate)

with tab_div:
    cd1, cd2 = st.columns([3, 1.3])
    cd1.subheader("💰 배당 일정 D-Day · 정기/특별 구분 & 캘린더")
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
            if not tk:
                continue
            sh, curr = float(s.get("shares", 0)), s.get("currency", "USD").upper()
            _, _, t = parse_account_fields(s)
            nm = 1.0 if t in ("연금저축", "IRP", "RIA") else (0.901 if t == "ISA" else 0.846)
            e = agg.setdefault(tk, {"name": s.get("name", tk), "curr": curr, "sh": 0.0, "ev": 0, "nw": 0.0})
            e["sh"] += sh
            e["ev"] += round(sh * float(s.get("price", 0)) * (fx_rate if curr == "USD" else 1.0))
            e["nw"] += sh * nm
        uni = []
        for tk, info in agg.items():
            ti = dt_map.get(tk)
            if not ti:
                continue
            hist = classify_dividend_events(ti.get("history", []))
            up_ex, up_pay = str(ti.get("upcoming_ex_date") or "")[:10], str(ti.get("upcoming_pay_date") or "")[:10]
            rev = ([e for e in hist if e["ex_div_date"] <= t_str] or hist)[-1] if hist else None
            l_ex, l_dps = (rev["ex_div_date"], float(rev["dps"])) if rev else ("-", float(ti.get("last_received_dps") or 0))
            l_pay = (ti.get("last_received_pay_date") or (rev.get("pay_date") if rev else "-"))
            if l_pay == "-" or l_pay > t_str:
                l_pay = estimate_payment_date_from_ex(l_ex, info["curr"] == "KRW")

            tgt_ex = up_ex if len(up_ex) >= 10 else (l_ex if len(l_ex) >= 10 else "")
            d_lbl, sg, sd = "공시 대기", 2, 9999
            if tgt_ex:
                try:
                    diff = (datetime.strptime(tgt_ex[:10], "%Y-%m-%d").date() - kst).days
                    d_lbl, sg, sd = ("🔥 D-Day", 0, 0) if diff == 0 else ((f"⏳ D-{diff}", 0, diff) if diff > 0 else (f"경과 (D+{abs(diff)})", 1, abs(diff)))
                except Exception:
                    pass

            # ✅ 지급일 / 배당락일 이후 지급 예상일 구분 표시
            display_ex = up_ex if (len(up_ex) >= 10 and up_ex >= t_str) else l_ex
            if len(up_pay) >= 10 and up_pay >= t_str:
                display_pay = f"{up_pay} (확정예정)"
            elif len(up_ex) >= 10 and up_ex >= t_str:
                est_p = estimate_payment_date_from_ex(up_ex, info["curr"] == "KRW")
                display_pay = f"{est_p} (예상)" if est_p != "-" else l_pay
            else:
                display_pay = l_pay

            est_n = round(l_dps * info["nw"] * (fx_rate if info["curr"] == "USD" else 1.0))
            uni.append({
                "_sg": sg,
                "_sd": sd,
                "_ev": info["ev"],
                "일정 상태": d_lbl,
                "종목명": f"{info['name']} ({tk})",
                "비중": f"{info['ev']/(calc['stock_total_krw'] or 1)*100:.1f}%",
                "구분": ("⭐ 특별" if (rev and rev.get("div_type") == "특별") else "정기"),
                "배당락일": display_ex,
                "지급일 / 지급예상일": display_pay,
                "1주당 배당": format_dps_value(l_dps, info["curr"]),
                "예상 세후": f"{est_n:,}원" if est_n > 0 else "-",
            })
        if uni:
            uni.sort(key=lambda x: (x["_sg"], x["_sd"], -x["_ev"]))
            st.markdown("#### 1) 전 종목 배당락일 D-Day & 1회 예상 세후 배당금")
            st.dataframe(pd.DataFrame(uni).drop(columns=["_sg", "_sd", "_ev"]), use_container_width=True, hide_index=True)

    render_dividend_tax_analysis(data, fx_rate)
    render_monthly_dividend_calendar(data, fx_rate)

with tab_us_tax:
    render_us_capital_gains_simulator(data, fx_rate)

with tab_retire:
    render_retirement_simulator(data, calc, fx_rate)

# ================= 증권 계좌·종목 관리 탭 =================
with tab_manage:
    stocks = data.get("stocks", [])

    st.subheader("1️⃣ 명의 · 증권사 · 계좌 유형 선택")
    c_m1, c_m2, c_m3 = st.columns([1.0, 1.4, 1.4])
    sel_owner = c_m1.radio("명의 선택", OWNERS, horizontal=True, key="mg_owner")
    sel_broker = c_m2.selectbox("증권사 선택 (국내 전체)", KR_BROKERS, key="mg_broker")
    sel_acc_type = c_m3.selectbox("계좌 유형 선택 (증권 전용)", ACCOUNT_TYPES, key="mg_acctype")

    st.info(f"현재 선택된 계좌: **{sel_owner} | {sel_broker} ({sel_acc_type})**  *(연금은 **'🏦 연금 관리'** 탭에서 관리합니다)*")

    filtered_indices = [
        i for i, s in enumerate(stocks)
        if parse_account_fields(s) == (sel_owner, sel_broker, sel_acc_type)
    ]

    st.markdown(f"#### 2️⃣ 이 계좌에 보유 종목 추가하기 ({sel_broker} · {sel_acc_type})")
    with st.form("add_stock_clean_form", clear_on_submit=True):
        a1, a2, a3 = st.columns([1.5, 1.0, 1.0])
        raw_input = a1.text_input("종목 선택/입력 (예: SCHD, AAPL, 삼성전자, KODEX200)", placeholder="종목명만 넣으면 티커 자동 검색")
        add_shares = a2.number_input("보유 주식 수", min_value=0.0001, value=1.0, step=1.0)
        add_avg = a3.number_input("평단가 (선택, 0=미입력)", min_value=0.0, value=0.0, step=0.01)

        if st.form_submit_button(f"➕ [{sel_owner} | {sel_broker} ({sel_acc_type})]에 종목 추가", use_container_width=True, type="primary"):
            raw = raw_input.strip()
            if not raw:
                st.error("종목코드 또는 종목명을 입력해 주세요.")
            else:
                tk, nm, mkt, curr = search_ticker_auto(raw)
                price, src = fetch_stock_price(tk, 0.0)
                if price <= 0:
                    st.warning(f"'{tk}' 실시간 단가 조회에 실패하여 0원으로 등록되었습니다. 아래 수정란에서 단가를 입력하거나 티커를 확인해 주세요.")

                stocks.append({
                    "ticker": tk,
                    "name": nm,
                    "market": mkt,
                    "shares": float(add_shares),
                    "price": float(price),
                    "avg_price": float(add_avg),
                    "currency": curr,
                    "owner": sel_owner,
                    "broker": sel_broker,
                    "account_type": sel_acc_type,
                    "account": make_account_label(sel_owner, sel_broker, sel_acc_type),
                })
                msg = persist_portfolio_state(data)
                st.success(f"추가 완료: {nm} ({tk}) {add_shares:g}주 ({msg})")
                st.rerun()

    st.divider()
    st.markdown(f"#### 3️⃣ 이 계좌 보유 종목 목록 & 수정·삭제 ({len(filtered_indices)}개)")
    if not filtered_indices:
        st.caption("이 계좌에는 아직 등록된 종목이 없습니다. 위에서 종목과 주식 수를 입력해 추가해 보세요.")
    else:
        for idx in filtered_indices:
            s = stocks[idx]
            with st.expander(f"**{s['name']}** ({s['ticker']}) — **{float(s['shares']):g}주** | 현재가: {s['price']:,.2f} {s['currency']}", expanded=False):
                with st.form(f"edit_item_{idx}"):
                    ec1, ec2, ec3 = st.columns(3)
                    e_name = ec1.text_input("종목명", value=str(s["name"]), key=f"en_{idx}")
                    e_tk = ec2.text_input("티커", value=str(s["ticker"]), key=f"et_{idx}")
                    e_sh = ec3.number_input("주식 수", min_value=0.0, value=float(s["shares"]), step=1.0, key=f"es_{idx}")

                    ec4, ec5 = st.columns(2)
                    e_pr = ec4.number_input(f"현재 단가 ({s['currency']})", min_value=0.0, value=float(s["price"]), step=0.01, key=f"ep_{idx}")
                    e_av = ec5.number_input("평단가", min_value=0.0, value=float(s.get("avg_price", 0) or 0), step=0.01, key=f"ea_{idx}")

                    bc1, bc2, bc3 = st.columns(3)
                    save_btn = bc1.form_submit_button("💾 수정 저장", use_container_width=True, type="primary")
                    live_btn = bc2.form_submit_button("🔄 시세 반영 저장", use_container_width=True)
                    del_btn = bc3.form_submit_button("🗑️ 종목 삭제", use_container_width=True)

                    if save_btn or live_btn:
                        final_tk = e_tk.strip().upper() or s["ticker"]
                        is_kr_tk = final_tk.endswith((".KS", ".KQ"))
                        final_curr = "KRW" if is_kr_tk else "USD"
                        final_mkt = "KR" if is_kr_tk else "US"
                        final_p = fetch_stock_price(final_tk, e_pr)[0] if live_btn else e_pr
                        s.update({
                            "name": e_name.strip() or s["name"],
                            "ticker": final_tk,
                            "market": final_mkt,
                            "currency": final_curr,
                            "shares": e_sh,
                            "price": final_p,
                            "avg_price": e_av,
                        })
                        st.success(persist_portfolio_state(data))
                        st.rerun()

                    if del_btn:
                        data["stocks"] = [x for x in data["stocks"] if x is not s]
                        st.success(f"{s.get('name', s.get('ticker'))} 삭제 완료 ({persist_portfolio_state(data)})")
                        st.rerun()

# ================= 고도화된 연금 관리 탭 (증권사 선택 & 증권사별 목록 구분) =================
with tab_pension:
    st.subheader("🏦 연금 자산 관리 (개인연금 · IRP · 퇴직연금 · 공적연금)")
    st.caption("종목명만 입력해도 티커(`.KS`/`.KQ`)를 자동으로 검색해 연결하며, 모든 연금·TDF 항목을 **증권사별로 구분**해 관리할 수 있습니다.")

    pensions = data.setdefault("pensions", [])

    # 기존 데이터에 broker 필드가 없는 경우 기본값 보정 (표시용)
    def get_pension_broker(item: dict) -> str:
        b = str(item.get("broker") or "").strip()
        if b:
            return b
        return "국민연금/기타기관" if item.get("category") == "공적연금" else "증권사 미지정"

    pm1, pm2, pm3, pm4 = st.columns(4)
    pm1.metric("연금 합계", f"{calc['pension_total_krw']:,.0f}원")
    pm2.metric("공적연금", f"{calc['pension_pub_krw']:,.0f}원")
    pm3.metric("개인연금", f"{calc['pension_pri_krw']:,.0f}원")
    pm4.metric("퇴직연금(IRP·DC)", f"{calc['pension_ret_krw']:,.0f}원")

    st.divider()
    mode = st.radio(
        "추가할 연금 기록 방식 선택",
        ["📈 종목별 기록 (IRP · 퇴직연금 · 연금저축 · TDF)", "🏛️ 총액 기록 (공적연금 · 국민연금 · 공모펀드형 TDF)"],
        horizontal=True,
    )

    if mode.startswith("📈"):
        with st.form("add_pension_stock_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            p_owner = c1.radio("명의", OWNERS, horizontal=True, key="ps_owner")
            p_cat = c2.selectbox("연금 유형", ["퇴직연금", "개인연금"], key="ps_cat")
            p_broker = c3.selectbox("증권사 / 금융기관", KR_BROKERS, key="ps_broker")

            c4, c5, c6 = st.columns([1.6, 1.0, 1.0])
            raw_tk = c4.text_input(
                "종목 / ETF / TDF 입력",
                placeholder="예: KODEX200, PLUS 고배당주, TIGER 미국S&P500, KODEX TDF2050액티브",
                key="ps_tk",
            )
            p_shares = c5.number_input("보유 수량(주/좌)", min_value=0.0001, value=1.0, step=1.0, key="ps_sh")
            p_avg = c6.number_input("평단가 (선택, 0=미입력)", min_value=0.0, value=0.0, step=0.01, key="ps_avg")

            if st.form_submit_button("➕ 연금 계좌에 종목 추가", type="primary", use_container_width=True):
                raw = raw_tk.strip()
                if not raw:
                    st.error("종목명 또는 티커를 입력해 주세요.")
                else:
                    tk, nm, mkt, curr = search_ticker_auto(raw)
                    price, src = fetch_stock_price(tk, 0.0)
                    if price <= 0:
                        st.warning(f"'{tk}' 자동 시세 조회가 되지 않아(공모펀드형 TDF 등) 0원으로 등록되었습니다. 아래 수정란에서 기준가를 입력해 주세요.")

                    pensions.append({
                        "is_holding": True,
                        "owner": p_owner,
                        "category": p_cat,
                        "broker": p_broker,
                        "ticker": tk,
                        "name": nm,
                        "market": mkt,
                        "currency": curr,
                        "shares": float(p_shares),
                        "price": float(price),
                        "avg_price": float(p_avg),
                    })
                    st.success(f"추가 완료: [{p_broker} {p_cat}] {nm} ({tk}) {p_shares:g}주 ({persist_portfolio_state(data)})")
                    st.rerun()
    else:
        with st.form("add_pension_manual_form", clear_on_submit=True):
            pc1, pc2, pc3, pc4 = st.columns([0.9, 1.0, 1.2, 1.4])
            p_owner = pc1.selectbox("명의", OWNERS, key="pm_owner")
            p_cat = pc2.selectbox("연금 유형", PENSION_CATEGORIES, key="pm_cat")
            p_broker = pc3.selectbox("관리 증권사 / 기관", KR_BROKERS + ["국민연금공단", "기타기관"], key="pm_broker")
            p_name = pc4.text_input("상품명", placeholder="예: 미래에셋 전략배분 TDF2045, 국민연금 예상적립금", key="pm_name")

            pc5, pc6, pc7 = st.columns(3)
            p_val = pc5.number_input("현재 평가액 / 적립액 (원)", min_value=0, value=0, step=100000, key="pm_val")
            p_monthly = pc6.number_input("월 납입액 (원, 선택)", min_value=0, value=0, step=10000, key="pm_mon")
            p_note = pc7.text_input("메모 (선택)", placeholder="예: 예상수령 65세", key="pm_note")

            if st.form_submit_button("➕ 연금 항목 추가", type="primary", use_container_width=True):
                if not p_name.strip():
                    st.warning("상품명을 입력해 주세요.")
                else:
                    pensions.append({
                        "is_holding": False,
                        "owner": p_owner,
                        "category": p_cat,
                        "broker": p_broker,
                        "name": p_name.strip(),
                        "value_krw": int(p_val),
                        "monthly_krw": int(p_monthly),
                        "note": p_note.strip(),
                    })
                    st.success(f"추가 완료: [{p_broker} {p_cat}] {p_name.strip()} ({persist_portfolio_state(data)})")
                    st.rerun()

    st.divider()
    st.markdown(f"#### 2️⃣ 등록된 연금 목록 (증권사별 구분 · 총 {len(pensions)}개)")

    if not pensions:
        st.caption("아직 등록된 연금 항목이 없습니다.")
    else:
        # 증권사별로 그룹핑
        broker_groups = {}
        for pidx, p in enumerate(pensions):
            b_name = get_pension_broker(p)
            broker_groups.setdefault(b_name, []).append((pidx, p))

        # 증권사 필터 선택
        broker_options = ["전체 보기"] + sorted(broker_groups.keys())
        sel_filter = st.selectbox("증권사별 필터", broker_options, key="pension_broker_filter")

        show_brokers = sorted(broker_groups.keys()) if sel_filter == "전체 보기" else [sel_filter]
        broker_choices = KR_BROKERS + ["국민연금공단", "기타기관", "증권사 미지정"]

        for b_name in show_brokers:
            items = broker_groups[b_name]
            # 증권사 소계 계산
            sub_total = 0
            for _, p in items:
                if p.get("is_holding") or p.get("ticker"):
                    sub_total += round(
                        float(p.get("shares", 0))
                        * float(p.get("price", 0))
                        * (fx_rate if str(p.get("currency", "KRW")).upper() == "USD" else 1.0)
                    )
                else:
                    sub_total += int(p.get("value_krw", 0) or 0)

            st.markdown(f"##### 🏢 {b_name} &nbsp;·&nbsp; **{sub_total:,}원** ({len(items)}건)")

            for pidx, p in items:
                is_h = bool(p.get("is_holding") or p.get("ticker"))
                cur_broker = get_pension_broker(p)
                b_idx = broker_choices.index(cur_broker) if cur_broker in broker_choices else 0

                if is_h:
                    ev_krw = round(
                        float(p.get("shares", 0))
                        * float(p.get("price", 0))
                        * (fx_rate if str(p.get("currency", "KRW")).upper() == "USD" else 1.0)
                    )
                    title = (
                        f"**[{p.get('owner','본인')} | {p.get('category','')}]** "
                        f"{p.get('name','')} ({p.get('ticker','')}) — "
                        f"**{float(p.get('shares',0)):g}주** | 평가 **{ev_krw:,}원**"
                    )
                else:
                    title = (
                        f"**[{p.get('owner','본인')} | {p.get('category','')}]** "
                        f"{p.get('name','')} — **{int(p.get('value_krw',0) or 0):,}원**"
                    )

                with st.expander(title, expanded=False):
                    with st.form(f"edit_pension_{pidx}"):
                        if is_h:
                            ec0, ec1, ec2 = st.columns(3)
                            e_broker = ec0.selectbox("관리 증권사", broker_choices, index=b_idx, key=f"ep_bk_{pidx}")
                            e_cat = ec1.selectbox(
                                "연금 유형",
                                PENSION_CATEGORIES,
                                index=PENSION_CATEGORIES.index(p.get("category", "퇴직연금")) if p.get("category") in PENSION_CATEGORIES else 2,
                                key=f"ep_ct_{pidx}",
                            )
                            e_owner = ec2.selectbox("명의", OWNERS, index=OWNERS.index(p.get("owner", "본인")) if p.get("owner") in OWNERS else 0, key=f"ep_ow_{pidx}")

                            ec3, ec4, ec5 = st.columns(3)
                            e_name = ec3.text_input("종목명", value=str(p.get("name", "")), key=f"ep_nm_{pidx}")
                            e_tk = ec4.text_input("티커", value=str(p.get("ticker", "")), key=f"ep_tk_{pidx}")
                            e_sh = ec5.number_input("보유 수량", min_value=0.0, value=float(p.get("shares", 0)), step=1.0, key=f"ep_sh_{pidx}")

                            ec6, ec7 = st.columns(2)
                            e_pr = ec6.number_input(f"현재 단가 ({p.get('currency','KRW')})", min_value=0.0, value=float(p.get("price", 0)), step=0.01, key=f"ep_pr_{pidx}")
                            e_av = ec7.number_input("평단가", min_value=0.0, value=float(p.get("avg_price", 0) or 0), step=0.01, key=f"ep_av_{pidx}")

                            bc1, bc2, bc3 = st.columns(3)
                            p_save = bc1.form_submit_button("💾 수정 저장", use_container_width=True, type="primary")
                            p_live = bc2.form_submit_button("🔄 시세 반영 저장", use_container_width=True)
                            p_del = bc3.form_submit_button("🗑️ 삭제", use_container_width=True)

                            if p_save or p_live:
                                ftk = e_tk.strip().upper() or p.get("ticker", "")
                                is_kr_tk = ftk.endswith((".KS", ".KQ"))
                                fp = fetch_stock_price(ftk, e_pr)[0] if p_live else e_pr
                                p.update({
                                    "broker": e_broker,
                                    "category": e_cat,
                                    "owner": e_owner,
                                    "name": e_name.strip() or p.get("name", ""),
                                    "ticker": ftk,
                                    "market": "KR" if is_kr_tk else "US",
                                    "currency": "KRW" if is_kr_tk else "USD",
                                    "shares": e_sh,
                                    "price": fp,
                                    "avg_price": e_av,
                                })
                                st.success(persist_portfolio_state(data))
                                st.rerun()
                        else:
                            ec0, ec1, ec2 = st.columns(3)
                            e_broker = ec0.selectbox("관리 증권사 / 기관", broker_choices, index=b_idx, key=f"ep_mbk_{pidx}")
                            e_cat = ec1.selectbox(
                                "연금 유형",
                                PENSION_CATEGORIES,
                                index=PENSION_CATEGORIES.index(p.get("category", "공적연금")) if p.get("category") in PENSION_CATEGORIES else 0,
                                key=f"ep_mct_{pidx}",
                            )
                            e_owner = ec2.selectbox("명의", OWNERS, index=OWNERS.index(p.get("owner", "본인")) if p.get("owner") in OWNERS else 0, key=f"ep_mow_{pidx}")

                            ec3, ec4, ec5 = st.columns(3)
                            e_name = ec3.text_input("상품명", value=str(p.get("name", "")), key=f"ep_mn_{pidx}")
                            e_val = ec4.number_input("평가액 (원)", min_value=0, value=int(p.get("value_krw", 0) or 0), step=100000, key=f"ep_mv_{pidx}")
                            e_mon = ec5.number_input("월 납입액 (원)", min_value=0, value=int(p.get("monthly_krw", 0) or 0), step=10000, key=f"ep_mm_{pidx}")

                            bc1, bc2 = st.columns(2)
                            p_save = bc1.form_submit_button("💾 수정 저장", use_container_width=True, type="primary")
                            p_del = bc2.form_submit_button("🗑️ 삭제", use_container_width=True)

                            if p_save:
                                p.update({
                                    "broker": e_broker,
                                    "category": e_cat,
                                    "owner": e_owner,
                                    "name": e_name.strip() or p.get("name", ""),
                                    "value_krw": int(e_val),
                                    "monthly_krw": int(e_mon),
                                })
                                st.success(persist_portfolio_state(data))
                                st.rerun()

                        if p_del:
                            data["pensions"] = [x for x in data["pensions"] if x is not p]
                            st.success(f"{p.get('name', '연금')} 삭제 완료 ({persist_portfolio_state(data)})")
                            st.rerun()

with tab_re_cash:
    st.subheader("🏠 부동산 시세 관리")
    re_list = data.setdefault("real_estate", [])
    sel_re = st.selectbox("부동산 선택", [r["name"] for r in re_list] + ["+ 새 부동산 추가"])
    ex_re = None if sel_re == "+ 새 부동산 추가" else next(r for r in re_list if r["name"] == sel_re)
    with st.form("re_f"):
        rn = st.text_input("명칭", value="" if not ex_re else ex_re["name"])
        rv = st.text_input("시세 ('17.2' = 17.2억)", value=f"{ex_re['value_krw']/1e8:.2f}" if ex_re else "17.2")
        if st.form_submit_button("💾 부동산 저장", type="primary"):
            vk = parse_krw_amount(rv, small_num_is_eok=True)
            if ex_re:
                ex_re.update({"name": rn.strip() or ex_re["name"], "value_krw": vk})
            else:
                re_list.append({"name": rn.strip(), "value_krw": vk, "note": "추정 시세"})
            st.success(persist_portfolio_state(data))
            st.rerun()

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
            if ex_c:
                ex_c.update({"name": cn.strip() or ex_c["name"], "value_krw": ck})
            else:
                c_list.append({"name": cn.strip(), "value_krw": ck, "note": "현금성 자산"})
            st.success(persist_portfolio_state(data))
            st.rerun()

    st.divider()
    st.download_button("📥 portfolio_data.json 백업 다운로드", json.dumps(data, ensure_ascii=False, indent=2), "portfolio_data.json", "application/json", use_container_width=True)
