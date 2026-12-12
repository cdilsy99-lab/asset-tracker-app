import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import json
import base64
import requests
from datetime import datetime, date
from dateutil.relativedelta import relativedelta

# ==========================================
# 1. 페이지 설정 및 스타일
# ==========================================
st.set_page_config(
    page_title="나의 개인 자산 & 배당 관리 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .metric-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 16px;
        text-align: center;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 10px 20px;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 2. 비밀번호 인증
# ==========================================
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if st.session_state.authenticated:
        return True

    st.title("🔒 자산 관리 대시보드 로그인")
    pwd = st.text_input("비밀번호를 입력하세요", type="password")
    if st.button("로그인", type="primary"):
        secret_pwd = st.secrets.get("app_password", "")
        if pwd == str(secret_pwd):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("비밀번호가 일치하지 않습니다.")
    return False

if not check_password():
    st.stop()

# ==========================================
# 3. GitHub 클라우드 데이터 연동 (Private Repo)
# ==========================================
def get_default_data():
    return {
        "exchange_rate": 1400.0,
        "assets": [
            {"id": "1", "category": "미국주식", "name": "SCHD", "ticker": "SCHD", "currency": "USD", "quantity": 150, "avg_price": 76.5, "current_price": 84.2},
            {"id": "2", "category": "미국주식", "name": "JEPI", "ticker": "JEPI", "currency": "USD", "quantity": 100, "avg_price": 55.0, "current_price": 58.4},
            {"id": "3", "category": "국내주식", "name": "맥쿼리인프라", "ticker": "088980.KS", "currency": "KRW", "quantity": 500, "avg_price": 12100, "current_price": 12450},
            {"id": "4", "category": "예적금/현금", "name": "CMA 파킹통장", "ticker": "-", "currency": "KRW", "quantity": 1, "avg_price": 15000000, "current_price": 15000000},
        ],
        "dividend_records": [
            # 샘플 데이터 (실제 데이터 저장 시 자동 대체됨)
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2024, "quarter": "2024-Q4", "ex_div_date": "2024-12-11", "pay_date": "2024-12-16", "dps": 0.2645},
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2025, "quarter": "2025-Q1", "ex_div_date": "2025-03-26", "pay_date": "2025-03-31", "dps": 0.2488},
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2025, "quarter": "2025-Q2", "ex_div_date": "2025-06-25", "pay_date": "2025-06-30", "dps": 0.2602},
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2025, "quarter": "2025-Q3", "ex_div_date": "2025-09-24", "pay_date": "2025-09-29", "dps": 0.2680},
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2025, "quarter": "2025-Q4", "ex_div_date": "2025-12-10", "pay_date": "2025-12-15", "dps": 0.2810},
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2026, "quarter": "2026-Q1", "ex_div_date": "2026-03-25", "pay_date": "2026-03-30", "dps": 0.2650},
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2026, "quarter": "2026-Q2", "ex_div_date": "2026-06-24", "pay_date": "2026-06-29", "dps": 0.2790},
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2026, "quarter": "2026-Q3", "ex_div_date": "2026-09-23", "pay_date": "2026-09-28", "dps": 0.2895},
            {"ticker": "SCHD", "name": "SCHD", "currency": "USD", "year": 2026, "quarter": "2026-Q4", "ex_div_date": "2026-12-09", "pay_date": "2026-12-14", "dps": 0.3020},
            {"ticker": "JEPI", "name": "JEPI", "currency": "USD", "year": 2025, "quarter": "2025-Q3", "ex_div_date": "2025-09-02", "pay_date": "2025-09-05", "dps": 1.0500},
            {"ticker": "JEPI", "name": "JEPI", "currency": "USD", "year": 2025, "quarter": "2025-Q4", "ex_div_date": "2025-12-01", "pay_date": "2025-12-04", "dps": 1.1200},
            {"ticker": "JEPI", "name": "JEPI", "currency": "USD", "year": 2026, "quarter": "2026-Q1", "ex_div_date": "2026-03-02", "pay_date": "2026-03-05", "dps": 1.0800},
            {"ticker": "JEPI", "name": "JEPI", "currency": "USD", "year": 2026, "quarter": "2026-Q2", "ex_div_date": "2026-06-01", "pay_date": "2026-06-04", "dps": 1.1500},
            {"ticker": "JEPI", "name": "JEPI", "currency": "USD", "year": 2026, "quarter": "2026-Q3", "ex_div_date": "2026-09-01", "pay_date": "2026-09-04", "dps": 1.1900},
            {"ticker": "JEPI", "name": "JEPI", "currency": "USD", "year": 2026, "quarter": "2026-Q4", "ex_div_date": "2026-12-01", "pay_date": "2026-12-04", "dps": 1.2400},
            {"ticker": "088980.KS", "name": "맥쿼리인프라", "currency": "KRW", "year": 2025, "quarter": "2025-H1", "ex_div_date": "2025-06-27", "pay_date": "2025-08-29", "dps": 380},
            {"ticker": "088980.KS", "name": "맥쿼리인프라", "currency": "KRW", "year": 2025, "quarter": "2025-H2", "ex_div_date": "2025-12-29", "pay_date": "2026-02-27", "dps": 385},
            {"ticker": "088980.KS", "name": "맥쿼리인프라", "currency": "KRW", "year": 2026, "quarter": "2026-H1", "ex_div_date": "2026-06-29", "pay_date": "2026-08-31", "dps": 395},
            {"ticker": "088980.KS", "name": "맥쿼리인프라", "currency": "KRW", "year": 2026, "quarter": "2026-H2", "ex_div_date": "2026-12-29", "pay_date": "2027-02-26", "dps": 405},
        ],
        "asset_history": [
            {"ym": "2024-06", "total_krw": 24000000},
            {"ym": "2024-12", "total_krw": 28500000},
            {"ym": "2025-05", "total_krw": 31000000},
            {"ym": "2025-12", "total_krw": 35200000},
            {"ym": "2026-02", "total_krw": 36100000},
            {"ym": "2026-04", "total_krw": 37400000},
            {"ym": "2026-06", "total_krw": 38900000},
            {"ym": "2026-08", "total_krw": 40200000},
            {"ym": "2026-10", "total_krw": 41800000},
            {"ym": "2026-12", "total_krw": 43650000},
        ]
    }

def load_github_data():
    if "github" not in st.secrets:
        return get_default_data(), None, "로컬 데모 모드 (Secrets 미설정)"

    gh = st.secrets["github"]
    url = f"https://api.github.com/repos/{gh['repo']}/contents/{gh['path']}?ref={gh.get('branch', 'main')}"
    headers = {
        "Authorization": f"token {gh['token']}",
        "Accept": "application/vnd.github.v3+json"
    }
    try:
        res = requests.get(url, headers=headers, timeout=10)
        if res.status_code == 200:
            content = res.json()
            decoded = base64.b64decode(content["content"]).decode("utf-8")
            data = json.loads(decoded)
            # 기존 데이터 구조에 신규 필드가 없으면 안전하게 기본값 보완
            if "dividend_records" not in data:
                data["dividend_records"] = []
            if "asset_history" not in data:
                data["asset_history"] = []
            if "exchange_rate" not in data:
                data["exchange_rate"] = 1400.0
            if "assets" not in data:
                data["assets"] = []
            return data, content["sha"], "GitHub 클라우드 동기화 완료"
        elif res.status_code == 404:
            return get_default_data(), None, "신규 데이터 파일 생성 대기"
        else:
            return get_default_data(), None, f"GitHub 불러오기 실패 (코드: {res.status_code})"
    except Exception as e:
        return get_default_data(), None, f"연결 오류: {str(e)}"

def save_github_data(data, sha):
    if "github" not in st.secrets:
        st.warning("GitHub Secrets가 설정되지 않아 클라우드에 저장되지 않았습니다.")
        return sha

    gh = st.secrets["github"]
    url = f"https://api.github.com/repos/{gh['repo']}/contents/{gh['path']}"
    headers = {
        "Authorization": f"token {gh['token']}",
        "Accept": "application/vnd.github.v3+json"
    }
    json_str = json.dumps(data, ensure_ascii=False, indent=2)
    b64_content = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")

    payload = {
        "message": f"Update portfolio & dividend data ({datetime.now().strftime('%Y-%m-%d %H:%M')})",
        "content": b64_content,
        "branch": gh.get("branch", "main")
    }
    if sha:
        payload["sha"] = sha

    res = requests.put(url, headers=headers, json=payload, timeout=10)
    if res.status_code in [200, 201]:
        return res.json()["content"]["sha"]
    else:
        st.error(f"GitHub 저장 실패: {res.status_code} - {res.text}")
        return sha

# ==========================================
# 4. 자산 Trend 자동 압축(Roll-up) 및 라벨 포맷터
#    - 1년(12개월) 이내: 'YYYY-MM' (년과 월 함께 표기, 모든 월 유지)
#    - 1년 초과 과거 연도: 해당 연도의 마지막 월만 남기고 나머지 월 삭제, 'YYYY' (년만 표기)
# ==========================================
def compact_and_format_asset_history(history_list, reference_date=None):
    """
    1) history_list 내 동일 ym(YYYY-MM)은 최신 값으로 병합
    2) 기준일(reference_date)로부터 12개월 이전(1년 초과)에 속하는 과거 연도는
       각 연도별 가장 마지막 월(예: 12월) 데이터만 남기고 나머지 월 삭제
    3) 1년 이내 데이터는 'YYYY-MM', 1년 초과 데이터는 'YYYY' 라벨 생성
    """
    if not history_list:
        return [], pd.DataFrame()

    if reference_date is None:
        reference_date = date.today()

    # 1년(12개월) 경계 기준점 계산 (현재 월 포함 최근 12개월: cutoff_ym 이상)
    cutoff_date = reference_date.replace(day=1) - relativedelta(months=11)
    cutoff_ym = cutoff_date.strftime("%Y-%m")

    # 중복 ym 정리 및 정렬
    ym_map = {}
    for item in history_list:
        ym = str(item.get("ym", "")).strip()[:7]
        if len(ym) == 7 and "-" in ym:
            ym_map[ym] = float(item.get("total_krw", 0))

    sorted_yms = sorted(ym_map.keys())

    recent_records = []   # 1년 이내 (월별 유지)
    older_by_year = {}    # 1년 초과 (연도별 마지막 월만 유지)

    for ym in sorted_yms:
        val = ym_map[ym]
        if ym >= cutoff_ym:
            recent_records.append({"ym": ym, "total_krw": val, "label": ym, "period_type": "최근 1년 이내 (월별)"})
        else:
            yr = ym[:4]
            # sorted_yms 순서대로 순회하므로 마지막에 덮어쓰는 값이 해당 연도의 마지막 월이 됨
            older_by_year[yr] = {"ym": ym, "total_krw": val, "label": yr, "period_type": "1년 초과 (연말 기준)"}

    compacted_raw = []
    display_rows = []

    for yr in sorted(older_by_year.keys()):
        rec = older_by_year[yr]
        compacted_raw.append({"ym": rec["ym"], "total_krw": rec["total_krw"]})
        display_rows.append(rec)

    for rec in recent_records:
        compacted_raw.append({"ym": rec["ym"], "total_krw": rec["total_krw"]})
        display_rows.append(rec)

    df_display = pd.DataFrame(display_rows)
    return compacted_raw, df_display

# ==========================================
# 5. 세션 상태 초기화
# ==========================================
if "data" not in st.session_state:
    data, sha, status_msg = load_github_data()
    st.session_state.data = data
    st.session_state.sha = sha
    st.session_state.sync_status = status_msg

data = st.session_state.data

# ==========================================
# 6. 사이드바: 환율 & 클라우드 동기화 제어
# ==========================================
with st.sidebar:
    st.header("⚙️ 설정 및 동기화")
    if "완료" in st.session_state.sync_status:
        st.success(f"🟢 {st.session_state.sync_status}")
    else:
        st.warning(f"🟡 {st.session_state.sync_status}")

    new_fx = st.number_input(
        "적용 환율 (USD → KRW)",
        min_value=500.0,
        max_value=3000.0,
        value=float(data.get("exchange_rate", 1400.0)),
        step=5.0
    )
    if new_fx != data.get("exchange_rate"):
        data["exchange_rate"] = new_fx

    st.divider()
    if st.button("☁️ 변경사항 GitHub에 저장", type="primary", use_container_width=True):
        # 저장 전 자산 히스토리 1년 초과 연도 자동 압축 적용
        compacted_hist, _ = compact_and_format_asset_history(data.get("asset_history", []))
        data["asset_history"] = compacted_hist
        new_sha = save_github_data(data, st.session_state.sha)
        st.session_state.sha = new_sha
        st.session_state.sync_status = "GitHub 클라우드 동기화 완료"
        st.toast("클라우드에 안전하게 저장되었습니다!", icon="✅")
        st.rerun()

    if st.button("🔄 클라우드에서 다시 불러오기", use_container_width=True):
        d, s, msg = load_github_data()
        st.session_state.data = d
        st.session_state.sha = s
        st.session_state.sync_status = msg
        st.rerun()

# ==========================================
# 7. 핵심 지표 계산
# ==========================================
fx_rate = float(data.get("exchange_rate", 1400.0))
assets_df = pd.DataFrame(data.get("assets", []))

if not assets_df.empty:
    assets_df["fx"] = np.where(assets_df["currency"] == "USD", fx_rate, 1.0)
    assets_df["eval_krw"] = assets_df["quantity"] * assets_df["current_price"] * assets_df["fx"]
    assets_df["cost_krw"] = assets_df["quantity"] * assets_df["avg_price"] * assets_df["fx"]
    assets_df["profit_krw"] = assets_df["eval_krw"] - assets_df["cost_krw"]
    assets_df["return_pct"] = np.where(assets_df["cost_krw"] > 0, (assets_df["profit_krw"] / assets_df["cost_krw"]) * 100, 0.0)
    total_asset_krw = assets_df["eval_krw"].sum()
    total_cost_krw = assets_df["cost_krw"].sum()
    total_profit_krw = total_asset_krw - total_cost_krw
    total_return_pct = (total_profit_krw / total_cost_krw * 100) if total_cost_krw > 0 else 0.0
else:
    total_asset_krw = total_cost_krw = total_profit_krw = total_return_pct = 0.0

# 최근 연도 예상/누적 배당금 계산
div_records = data.get("dividend_records", [])
div_df = pd.DataFrame(div_records)

latest_annual_div_krw = 0.0
if not div_df.empty and not assets_df.empty:
    latest_year = div_df["year"].max()
    latest_div = div_df[div_df["year"] == latest_year].copy()
    qty_map = assets_df.set_index("ticker")["quantity"].to_dict()
    latest_div["qty"] = latest_div["ticker"].map(qty_map).fillna(0)
    latest_div["fx"] = np.where(latest_div["currency"] == "USD", fx_rate, 1.0)
    latest_div["total_div_krw"] = latest_div["dps"] * latest_div["qty"] * latest_div["fx"]
    latest_annual_div_krw = latest_div["total_div_krw"].sum()

# ==========================================
# 8. 상단 KPI 요약 카드
# ==========================================
st.title("📊 나의 자산 & 배당 성장 대시보드")
col1, col2, col3, col4 = st.columns(4)
col1.metric("총 평가 자산", f"{total_asset_krw:,.0f} 원")
col2.metric("총 평가 손익", f"{total_profit_krw:+,.0f} 원", f"{total_return_pct:+.2f}%")
col3.metric("최근 연도 총 배당금", f"{latest_annual_div_krw:,.0f} 원")
div_yield_pct = (latest_annual_div_krw / total_asset_krw * 100) if total_asset_krw > 0 else 0.0
col4.metric("포트폴리오 배당수익률", f"{div_yield_pct:.2f}%")

# ==========================================
# 9. 메인 탭 구성
# ==========================================
tab1, tab2, tab3, tab4 = st.tabs([
    "📈 전체 자산 & 월별 Trend",
    "💰 종목별 배당 일정 & 성장 분석",
    "➕ 배당락일·배당금 입력/관리",
    "🏦 보유 자산 종목 관리"
])

# ------------------------------------------
# TAB 1: 전체 자산 구성 & 누적 Trend (1년 초과 연도 자동 압축)
# ------------------------------------------
with tab1:
    c_left, c_right = st.columns([1, 1.6])

    with c_left:
        st.subheader("자산군별 포트폴리오 비중")
        if not assets_df.empty:
            cat_df = assets_df.groupby("category", as_index=False)["eval_krw"].sum()
            fig_pie = px.pie(
                cat_df,
                values="eval_krw",
                names="category",
                hole=0.45,
                color_discrete_sequence=px.colors.qualitative.Set2
            )
            fig_pie.update_traces(textposition="inside", textinfo="percent+label")
            fig_pie.update_layout(margin=dict(t=20, b=20, l=10, r=10), showlegend=False)
            st.plotly_chart(fig_pie, use_container_width=True)
        else:
            st.info("등록된 자산이 없습니다. '보유 자산 종목 관리' 탭에서 추가해 주세요.")

    with c_right:
        st.subheader("전체 자산 누적 Trend")
        st.caption("• 1년 이내: **년-월(YYYY-MM)** 단위로 월별 변화 표시  |  • 1년 초과 과거 연도: **해당 연도 마지막 월**만 남기고 **연도(YYYY)**로 자동 압축 누적")

        # 현재 월 스냅샷 즉시 기록 버튼
        snap_col1, snap_col2 = st.columns([2, 1])
        with snap_col1:
            target_ym = st.text_input("기록할 기준 년-월 (YYYY-MM)", value=datetime.now().strftime("%Y-%m"), key="snap_ym")
        with snap_col2:
            st.write("")
            st.write("")
            if st.button("📌 현재 총자산 Trend에 기록", use_container_width=True):
                if len(target_ym) == 7 and "-" in target_ym:
                    hist = data.get("asset_history", [])
                    # 기존 동일 ym 제거 후 갱신
                    hist = [h for h in hist if h.get("ym") != target_ym]
                    hist.append({"ym": target_ym, "total_krw": round(total_asset_krw)})
                    compacted, _ = compact_and_format_asset_history(hist)
                    data["asset_history"] = compacted
                    st.success(f"{target_ym} 기준 총자산({total_asset_krw:,.0f}원)이 누적 Trend에 반영되었습니다. 좌측 'GitHub에 저장'을 눌러 확정하세요.")
                else:
                    st.error("형식을 YYYY-MM (예: 2026-12) 형태로 입력해 주세요.")

        compacted_hist, df_trend = compact_and_format_asset_history(data.get("asset_history", []))
        # 세션 데이터도 자동 압축된 상태로 유지
        data["asset_history"] = compacted_hist

        if not df_trend.empty:
            fig_trend = go.Figure()
            fig_trend.add_trace(go.Scatter(
                x=df_trend["label"],
                y=df_trend["total_krw"],
                mode="lines+markers+text",
                text=[f"{v/10000:,.0f}만" for v in df_trend["total_krw"]],
                textposition="top center",
                line=dict(color="#2563eb", width=3),
                marker=dict(size=9, color="#1d4ed8"),
                hovertemplate="<b>기간: %{x}</b><br>총자산: %{y:,.0f}원<extra></extra>"
            ))
            fig_trend.update_layout(
                xaxis=dict(type="category", title="기간 (1년 초과: 연도 / 1년 이내: 년-월)"),
                yaxis=dict(title="총 자산 (원)", tickformat=","),
                margin=dict(t=30, b=30, l=20, r=20),
                height=360
            )
            st.plotly_chart(fig_trend, use_container_width=True)
        else:
            st.info("기록된 자산 Trend 데이터가 없습니다. 상단 '현재 총자산 Trend에 기록' 버튼을 눌러 첫 기록을 남겨보세요.")

# ------------------------------------------
# TAB 2: 종목별 배당 일정 & 성장 분석 (택일 최적화)
# ------------------------------------------
with tab2:
    st.subheader("1️⃣ 종목별 최신 배당락일 · 배당일 · 1주당 배당금 현황")

    if div_df.empty:
        st.info("등록된 배당 내역이 없습니다. '배당락일·배당금 입력/관리' 탭에서 종목별 배당 내역을 추가해 주세요.")
    else:
        # 정렬 및 이전 분기(직전 지급 회차) 대비 증감률(%) 계산
        div_sorted = div_df.sort_values(by=["ticker", "ex_div_date", "quarter"]).copy()
        div_sorted["prev_dps"] = div_sorted.groupby("ticker")["dps"].shift(1)
        div_sorted["qoq_pct"] = np.where(
            div_sorted["prev_dps"].notna() & (div_sorted["prev_dps"] > 0),
            ((div_sorted["dps"] - div_sorted["prev_dps"]) / div_sorted["prev_dps"]) * 100,
            np.nan
        )

        # 보유 수량 매핑
        qty_map = assets_df.set_index("ticker")["quantity"].to_dict() if not assets_df.empty else {}
        div_sorted["보유수량"] = div_sorted["ticker"].map(qty_map).fillna(0)
        div_sorted["예상수령액(현지통화)"] = div_sorted["dps"] * div_sorted["보유수량"]

        # 최신 회차 요약 표
        latest_per_ticker = div_sorted.groupby("ticker", as_index=False).last()
        summary_table = latest_per_ticker[[
            "name", "ticker", "quarter", "ex_div_date", "pay_date", "currency", "dps", "qoq_pct", "보유수량", "예상수령액(현지통화)"
        ]].rename(columns={
            "name": "종목명",
            "ticker": "티커",
            "quarter": "최근 기준분기",
            "ex_div_date": "배당락일",
            "pay_date": "배당일",
            "currency": "통화",
            "dps": "1주당 배당금",
            "qoq_pct": "직전 분기 대비(%)",
            "예상수령액(현지통화)": "회차 배당금 합계"
        })

        def color_growth(val):
            if pd.isna(val):
                return "color: #64748b;"
            elif val > 0:
                return "color: #dc2626; font-weight: bold;"  # 한국식 상승 빨강
            elif val < 0:
                return "color: #2563eb; font-weight: bold;"  # 하락 파랑
            return "color: #334155;"

        st.dataframe(
            summary_table.style
            .format({
                "1주당 배당금": "{:,.4f}",
                "직전 분기 대비(%)": lambda x: f"{x:+.2f}%" if pd.notna(x) else "신규(기준)",
                "보유수량": "{:,.0f}",
                "회차 배당금 합계": "{:,.2f}"
            })
            .map(color_growth, subset=["직전 분기 대비(%)"]),
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        # -------------------------------------------------------
        # [선택 1: 표(Table)] 분기 대비 1주당 배당금(DPS) 증감률(%) 비교표
        # 이유: 종목별로 분기별 배당금 액수와 직전 분기 대비(+/- %)를 한눈에 정밀 대조하기에 피벗 비교표가 가장 명확함
        # -------------------------------------------------------
        st.subheader("2️⃣ 분기 대비 1주당 배당금(DPS) 증감 추이 비교표")
        st.caption("각 종목의 1주당 배당금이 매 분기 꾸준히 성장하는지 하락하는지 직전 분기 대비 증감률(%)과 함께 비교합니다.")

        selected_tickers = st.multiselect(
            "비교할 종목 선택",
            options=div_sorted["name"].unique().tolist(),
            default=div_sorted["name"].unique().tolist()
        )

        filtered_div = div_sorted[div_sorted["name"].isin(selected_tickers)].copy()
        if not filtered_div.empty:
            filtered_div["표기값"] = filtered_div.apply(
                lambda r: f"{r['dps']:,.4f} {r['currency']} ({r['qoq_pct']:+.1f}%)"
                if pd.notna(r["qoq_pct"])
                else f"{r['dps']:,.4f} {r['currency']} (기준)",
                axis=1
            )
            pivot_qoq = filtered_div.pivot(index="quarter", columns="name", values="표기값").sort_index(ascending=False)
            st.dataframe(pivot_qoq, use_container_width=True)

        st.divider()

        # -------------------------------------------------------
        # [선택 2: 그래프(Chart)] 연간 배당금(Annual Dividend) 상승/하락 비교 그래프
        # 이유: 연도별 총 수령 배당금 규모와 전년 대비(YoY) 성장 폭을 직관적으로 체감하기에 누적 막대 그래프가 가장 효과적임
        # -------------------------------------------------------
        st.subheader("3️⃣ 연간 배당금 총액 상승/하락 비교 그래프 (원화 환산 기준)")
        st.caption("보유 수량과 적용 환율을 반영한 연도별 종목별 연간 배당금 합계 및 전년 대비(YoY) 증감 추이입니다.")

        annual_df = div_sorted.copy()
        annual_df["fx"] = np.where(annual_df["currency"] == "USD", fx_rate, 1.0)
        annual_df["annual_krw"] = annual_df["dps"] * annual_df["보유수량"] * annual_df["fx"]

        yr_ticker_df = annual_df.groupby(["year", "name"], as_index=False)["annual_krw"].sum()
        yr_total_df = yr_ticker_df.groupby("year", as_index=False)["annual_krw"].sum().sort_values("year")
        yr_total_df["yoy_pct"] = yr_total_df["annual_krw"].pct_change() * 100

        fig_yr = px.bar(
            yr_ticker_df,
            x="year",
            y="annual_krw",
            color="name",
            barmode="stack",
            labels={"year": "연도", "annual_krw": "연간 배당금 (원)", "name": "종목명"},
            color_discrete_sequence=px.colors.qualitative.Pastel
        )

        # 막대 상단에 연도별 총합 및 전년 대비 증감률(%) 주석 추가
        for _, row in yr_total_df.iterrows():
            yoy_str = f" ({row['yoy_pct']:+.1f}%)" if pd.notna(row["yoy_pct"]) else ""
            fig_yr.add_annotation(
                x=row["year"],
                y=row["annual_krw"],
                text=f"<b>{row['annual_krw']:,.0f}원{yoy_str}</b>",
                showarrow=False,
                yshift=14,
                font=dict(size=12, color="#1e293b")
            )

        fig_yr.update_layout(
            xaxis=dict(type="category"),
            yaxis=dict(tickformat=",", range=[0, yr_total_df["annual_krw"].max() * 1.2 if not yr_total_df.empty else 100]),
            margin=dict(t=40, b=30, l=20, r=20),
            height=400
        )
        st.plotly_chart(fig_yr, use_container_width=True)

# ------------------------------------------
# TAB 3: 배당락일·배당일·1주당 배당금 입력 및 수정
# ------------------------------------------
with tab3:
    st.subheader("➕ 신규 배당 내역 추가 (배당락일 · 배당일 · 1주당 배당금)")

    with st.form("add_div_form", clear_on_submit=True):
        f1, f2, f3 = st.columns(3)
        with f1:
            asset_options = {f"{a['name']} ({a['ticker']})": a for a in data.get("assets", [])}
            selected_label = st.selectbox("종목 선택", options=list(asset_options.keys()) if asset_options else ["직접 입력"])
            custom_name = st.text_input("종목명 (직접 입력 시)", value="")
            custom_ticker = st.text_input("티커 (예: SCHD, 088980.KS)", value="")
        with f2:
            div_year = st.number_input("귀속 연도", min_value=2020, max_value=2035, value=datetime.now().year, step=1)
            div_quarter = st.text_input("분기/회차 표기 (예: 2026-Q4 또는 2026-12)", value=f"{datetime.now().year}-Q{(datetime.now().month-1)//3 + 1}")
            div_currency = st.selectbox("배당 통화", ["USD", "KRW"])
        with f3:
            ex_date = st.date_input("배당락일 (Ex-Dividend Date)", value=date.today())
            pay_date = st.date_input("배당지급일 (Payment Date)", value=date.today())
            dps_val = st.number_input("1주당 배당금 (DPS)", min_value=0.0, format="%.4f", step=0.01)

        submitted = st.form_submit_button("배당 내역 목록에 추가", type="primary")
        if submitted:
            if selected_label in asset_options and not custom_name:
                target_asset = asset_options[selected_label]
                t_name = target_asset["name"]
                t_ticker = target_asset["ticker"]
            else:
                t_name = custom_name.strip() or "기타종목"
                t_ticker = custom_ticker.strip() or t_name

            if dps_val > 0:
                data["dividend_records"].append({
                    "ticker": t_ticker,
                    "name": t_name,
                    "currency": div_currency,
                    "year": int(div_year),
                    "quarter": div_quarter.strip(),
                    "ex_div_date": ex_date.strftime("%Y-%m-%d"),
                    "pay_date": pay_date.strftime("%Y-%m-%d"),
                    "dps": float(dps_val)
                })
                st.success(f"[{t_name}] {div_quarter} 배당 내역이 추가되었습니다. 좌측 사이드바의 'GitHub에 저장'을 눌러 클라우드에 반영하세요.")
                st.rerun()
            else:
                st.error("1주당 배당금은 0보다 커야 합니다.")

    st.divider()
    st.subheader("📋 등록된 배당 내역 전체 편집 / 삭제")
    if data.get("dividend_records"):
        edit_div_df = pd.DataFrame(data["dividend_records"])
        edited_div = st.data_editor(
            edit_div_df,
            num_rows="dynamic",
            use_container_width=True,
            key="div_editor"
        )
        if st.button("배당 내역 수정사항 반영"):
            data["dividend_records"] = edited_div.dropna(subset=["ticker", "dps"]).to_dict("records")
            st.success("배당 내역이 업데이트되었습니다. 좌측 'GitHub에 저장' 버튼을 눌러 확정하세요.")

# ------------------------------------------
# TAB 4: 보유 자산 종목 관리
# ------------------------------------------
with tab4:
    st.subheader("🏦 보유 자산 목록 수정 및 추가")
    st.caption("표를 직접 수정하거나 맨 아래 빈 행을 눌러 새 종목을 추가한 뒤 '자산 목록 반영' 및 좌측 'GitHub에 저장'을 눌러주세요.")

    if data.get("assets"):
        edit_asset_df = pd.DataFrame(data["assets"])
    else:
        edit_asset_df = pd.DataFrame(columns=["id", "category", "name", "ticker", "currency", "quantity", "avg_price", "current_price"])

    edited_assets = st.data_editor(
        edit_asset_df,
        num_rows="dynamic",
        use_container_width=True,
        key="asset_editor"
    )
    if st.button("자산 목록 반영", type="primary"):
        cleaned = edited_assets.dropna(subset=["name"]).fillna({"ticker": "-", "currency": "KRW", "quantity": 0, "avg_price": 0, "current_price": 0})
        records = cleaned.to_dict("records")
        for idx, r in enumerate(records):
            if not r.get("id"):
                r["id"] = str(idx + 1)
        data["assets"] = records
        st.success("보유 자산 목록이 업데이트되었습니다. 좌측 'GitHub에 저장'을 눌러 클라우드에 저장하세요.")
