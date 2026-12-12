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
# 3. 기존 portfolio_data.json 스키마 완벽 호환 로드/저장
#    - meta (baseline_date, baseline_month, fx_usd_krw, notes)
#    - real_estate (name, value_krw, note)
#    - cash (name, value_krw, note)
#    - stocks (ticker, name, market, shares, price, currency, account)
#    - monthly_history (month: "YY/MM" 또는 "YYYY-MM", total_krw, dividend_krw)
#    - custom_accounts
#    - dividend_records (신규 추가: ticker, name, currency, year, quarter, ex_div_date, pay_date, dps)
# ==========================================
def get_default_data():
    return {
        "meta": {
            "baseline_date": datetime.now().strftime("%Y-%m-%d"),
            "baseline_month": datetime.now().strftime("%y/%m"),
            "fx_usd_krw": 1325.49,
            "notes": ""
        },
        "real_estate": [],
        "cash": [],
        "stocks": [],
        "monthly_history": [],
        "custom_accounts": [],
        "dividend_records": []
    }

def normalize_loaded_data(raw_data):
    default = get_default_data()
    if not isinstance(raw_data, dict):
        return default

    # meta 보완
    meta = raw_data.get("meta", {})
    if not isinstance(meta, dict):
        meta = {}
    for k, v in default["meta"].items():
        if k not in meta:
            meta[k] = v
    raw_data["meta"] = meta

    # 기존 리스트 필드 보존
    for key in ["real_estate", "cash", "stocks", "monthly_history", "custom_accounts", "dividend_records"]:
        if key not in raw_data or not isinstance(raw_data[key], list):
            raw_data[key] = []

    return raw_data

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
            data = normalize_loaded_data(json.loads(decoded))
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
        "message": f"Update portfolio ({datetime.now().strftime('%Y-%m-%d %H:%M')})",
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
# 4. 날짜 형식 변환 및 월별 Trend 자동 압축(Roll-up)
#    - 기존 "26/12" (YY/MM) 및 "2026-12" (YYYY-MM) 형식 모두 자동 인식
#    - 1년(12개월) 이내: 'YYYY-MM' (년과 월 함께 표기, 모든 월 유지)
#    - 1년 초과 과거 연도: 해당 연도의 마지막 월만 남기고 나머지 월 삭제, 'YYYY' (년만 표기)
# ==========================================
def parse_to_yyyy_mm(m_str):
    s = str(m_str).strip()
    if "/" in s:
        parts = s.split("/")
        if len(parts) == 2:
            yy = parts[0].strip()
            mm = parts[1].strip().zfill(2)
            yyyy = f"20{yy}" if len(yy) == 2 else yy
            return f"{yyyy}-{mm}"
    elif "-" in s:
        parts = s.split("-")
        if len(parts) >= 2:
            yyyy = parts[0].strip()
            mm = parts[1].strip().zfill(2)
            return f"{yyyy}-{mm}"
    elif len(s) == 4 and s.isdigit():
        return f"{s}-12"
    return None

def compact_and_format_monthly_history(history_list, reference_date=None):
    """
    기존 monthly_history ([{"month": "26/12", "total_krw": ..., "dividend_krw": ...}]) 를
    손실 없이 보존하면서:
    1) 1년(12개월) 이내 데이터는 월별 유지 및 'YYYY-MM' (년+월) 표기
    2) 1년 초과 과거 연도는 해당 연도 마지막 월만 남기고 나머지 월 삭제 및 'YYYY' (연도만) 표기
    """
    if not history_list:
        return [], pd.DataFrame()

    if reference_date is None:
        reference_date = date.today()

    cutoff_date = reference_date.replace(day=1) - relativedelta(months=11)
    cutoff_ym = cutoff_date.strftime("%Y-%m")

    ym_map = {}
    for item in history_list:
        raw_m = item.get("month") or item.get("ym") or ""
        ym = parse_to_yyyy_mm(raw_m)
        if ym:
            ym_map[ym] = {
                "orig_month": str(raw_m),
                "ym": ym,
                "total_krw": float(item.get("total_krw", 0) or 0),
                "dividend_krw": item.get("dividend_krw", None)
            }

    sorted_yms = sorted(ym_map.keys())
    recent_records = []
    older_by_year = {}

    for ym in sorted_yms:
        rec = ym_map[ym]
        if ym >= cutoff_ym:
            recent_records.append({
                "orig_month": rec["orig_month"],
                "ym": ym,
                "total_krw": rec["total_krw"],
                "dividend_krw": rec["dividend_krw"],
                "label": ym,
                "period_type": "1년 이내 (월별)"
            })
        else:
            yr = ym[:4]
            # 연도 오름차순이므로 마지막에 대입되는 값이 해당 연도의 가장 마지막 월이 됨
            older_by_year[yr] = {
                "orig_month": rec["orig_month"],
                "ym": ym,
                "total_krw": rec["total_krw"],
                "dividend_krw": rec["dividend_krw"],
                "label": yr,
                "period_type": "1년 초과 (연도 압축)"
            }

    compacted_storage = []
    display_rows = []

    for yr in sorted(older_by_year.keys()):
        r = older_by_year[yr]
        compacted_storage.append({
            "month": r["orig_month"],
            "total_krw": round(r["total_krw"]),
            "dividend_krw": r["dividend_krw"]
        })
        display_rows.append(r)

    for r in recent_records:
        compacted_storage.append({
            "month": r["orig_month"],
            "total_krw": round(r["total_krw"]),
            "dividend_krw": r["dividend_krw"]
        })
        display_rows.append(r)

    return compacted_storage, pd.DataFrame(display_rows)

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
# 6. 사이드바: 환율 · 기준일 · 클라우드 저장
# ==========================================
with st.sidebar:
    st.header("⚙️ 설정 및 동기화")
    if "완료" in st.session_state.sync_status:
        st.success(f"🟢 {st.session_state.sync_status}")
    else:
        st.warning(f"🟡 {st.session_state.sync_status}")

    meta = data.get("meta", {})
    st.caption(f"기준일: {meta.get('baseline_date', '-')} ({meta.get('baseline_month', '-')})")

    new_fx = st.number_input(
        "적용 환율 (USD → KRW)",
        min_value=500.0,
        max_value=3000.0,
        value=float(meta.get("fx_usd_krw", 1325.49)),
        step=1.0,
        format="%.2f"
    )
    if new_fx != meta.get("fx_usd_krw"):
        data["meta"]["fx_usd_krw"] = new_fx

    new_note = st.text_area("포트폴리오 메모", value=meta.get("notes", ""), height=80)
    if new_note != meta.get("notes"):
        data["meta"]["notes"] = new_note

    st.divider()
    if st.button("☁️ 변경사항 GitHub에 저장", type="primary", use_container_width=True):
        # 저장 전 1년 초과 월별 히스토리 자동 압축 적용
        compacted_hist, _ = compact_and_format_monthly_history(data.get("monthly_history", []))
        data["monthly_history"] = compacted_hist
        data["meta"]["baseline_date"] = datetime.now().strftime("%Y-%m-%d")
        data["meta"]["baseline_month"] = datetime.now().strftime("%y/%m")
        new_sha = save_github_data(data, st.session_state.sha)
        st.session_state.sha = new_sha
        st.session_state.sync_status = "GitHub 클라우드 동기화 완료"
        st.toast("비공개 저장소에 안전하게 저장되었습니다!", icon="✅")
        st.rerun()

    if st.button("🔄 클라우드에서 다시 불러오기", use_container_width=True):
        d, s, msg = load_github_data()
        st.session_state.data = d
        st.session_state.sha = s
        st.session_state.sync_status = msg
        st.rerun()

# ==========================================
# 7. 전체 자산 합산 계산 (부동산 + 현금 + 주식)
# ==========================================
fx_rate = float(data["meta"].get("fx_usd_krw", 1325.49))

# 1) 부동산
re_df = pd.DataFrame(data.get("real_estate", []))
total_re_krw = float(re_df["value_krw"].sum()) if not re_df.empty else 0.0

# 2) 현금성 자산
cash_df = pd.DataFrame(data.get("cash", []))
total_cash_krw = float(cash_df["value_krw"].sum()) if not cash_df.empty else 0.0

# 3) 주식 (US / KR)
stocks_df = pd.DataFrame(data.get("stocks", []))
if not stocks_df.empty:
    stocks_df["fx"] = np.where(stocks_df["currency"] == "USD", fx_rate, 1.0)
    stocks_df["eval_orig"] = stocks_df["shares"] * stocks_df["price"]
    stocks_df["eval_krw"] = stocks_df["eval_orig"] * stocks_df["fx"]
    total_stock_krw = float(stocks_df["eval_krw"].sum())
    us_stock_krw = float(stocks_df[stocks_df["market"] == "US"]["eval_krw"].sum())
    kr_stock_krw = float(stocks_df[stocks_df["market"] == "KR"]["eval_krw"].sum())
else:
    total_stock_krw = us_stock_krw = kr_stock_krw = 0.0

total_asset_krw = total_re_krw + total_cash_krw + total_stock_krw
financial_asset_krw = total_cash_krw + total_stock_krw

# 배당 데이터 계산
div_df = pd.DataFrame(data.get("dividend_records", []))
latest_annual_div_krw = 0.0
if not div_df.empty and not stocks_df.empty:
    latest_year = div_df["year"].max()
    latest_div = div_df[div_df["year"] == latest_year].copy()
    shares_map = stocks_df.groupby("ticker")["shares"].sum().to_dict()
    latest_div["shares"] = latest_div["ticker"].map(shares_map).fillna(0)
    latest_div["fx"] = np.where(latest_div["currency"] == "USD", fx_rate, 1.0)
    latest_div["total_div_krw"] = latest_div["dps"] * latest_div["shares"] * latest_div["fx"]
    latest_annual_div_krw = float(latest_div["total_div_krw"].sum())

# ==========================================
# 8. 상단 핵심 요약 지표 (KPI)
# ==========================================
st.title("📊 나의 자산 & 배당 성장 대시보드")
if data["meta"].get("notes"):
    st.caption(f"📝 {data['meta']['notes']}")

k1, k2, k3, k4 = st.columns(4)
k1.metric("총 순자산 (부동산 포함)", f"{total_asset_krw:,.0f} 원")
k2.metric("금융 자산 (주식+현금)", f"{financial_asset_krw:,.0f} 원")
k3.metric("주식 평가액 합계", f"{total_stock_krw:,.0f} 원")
k4.metric("최근 연도 총 배당금", f"{latest_annual_div_krw:,.0f} 원")

# ==========================================
# 9. 메인 4개 탭 구성
# ==========================================
tab1, tab2, tab3, tab4 = st.tabs([
    "📈 전체 자산 & 월별 Trend",
    "💰 종목별 배당 일정 & 성장 분석",
    "➕ 배당락일·배당금 입력/관리",
    "🏦 보유 자산(주식·부동산·현금) 관리"
])

# ------------------------------------------
# TAB 1: 전체 자산 구성 & 누적 Trend
# ------------------------------------------
with tab1:
    c_left, c_right = st.columns([1, 1.5])

    with c_left:
        st.subheader("자산군별 포트폴리오 비중")
        cat_rows = []
        if total_re_krw > 0:
            cat_rows.append({"자산군": "부동산", "평가액": total_re_krw})
        if us_stock_krw > 0:
            cat_rows.append({"자산군": "미국주식", "평가액": us_stock_krw})
        if kr_stock_krw > 0:
            cat_rows.append({"자산군": "국내주식", "평가액": kr_stock_krw})
        if total_cash_krw > 0:
            cat_rows.append({"자산군": "현금성(CMA)", "평가액": total_cash_krw})

        if cat_rows:
            cat_df = pd.DataFrame(cat_rows)
            fig_pie = px.pie(
                cat_df,
                values="평가액",
                names="자산군",
                hole=0.45,
                color_discrete_sequence=px.colors.qualitative.Set2
            )
            fig_pie.update_traces(textposition="inside", textinfo="percent+label")
            fig_pie.update_layout(margin=dict(t=20, b=20, l=10, r=10), showlegend=False, height=340)
            st.plotly_chart(fig_pie, use_container_width=True)
        else:
            st.info("자산 데이터가 없습니다.")

    with c_right:
        st.subheader("전체 자산 누적 Trend")
        st.caption("• 1년 이내: **년-월(YYYY-MM)** 월별 표시  |  • 1년 초과 과거 연도: **마지막 월**만 남기고 **연도(YYYY)**로 자동 압축 누적")

        s1, s2 = st.columns([2, 1])
        with s1:
            input_ym = st.text_input(
                "기록할 년-월 (YYYY-MM 또는 YY/MM)",
                value=datetime.now().strftime("%Y-%m"),
                key="trend_ym_input"
            )
        with s2:
            st.write("")
            st.write("")
            if st.button("📌 현재 총자산 Trend 누적", use_container_width=True):
                parsed_ym = parse_to_yyyy_mm(input_ym)
                if parsed_ym:
                    # 기존 표기 방식(YY/MM)과 호환되도록 저장
                    short_m = f"{parsed_ym[2:4]}/{parsed_ym[5:7]}"
                    hist = data.get("monthly_history", [])
                    hist = [h for h in hist if parse_to_yyyy_mm(h.get("month", "")) != parsed_ym]
                    hist.append({
                        "month": short_m,
                        "total_krw": round(total_asset_krw),
                        "dividend_krw": round(latest_annual_div_krw) if latest_annual_div_krw > 0 else None
                    })
                    compacted, _ = compact_and_format_monthly_history(hist)
                    data["monthly_history"] = compacted
                    st.success(f"{parsed_ym} 기준 총자산({total_asset_krw:,.0f}원)이 누적되었습니다. 좌측 'GitHub에 저장'을 눌러 확정하세요.")
                else:
                    st.error("날짜 형식을 2026-12 또는 26/12 형태로 입력해 주세요.")

        compacted_hist, df_trend = compact_and_format_monthly_history(data.get("monthly_history", []))
        data["monthly_history"] = compacted_hist

        if not df_trend.empty:
            fig_trend = go.Figure()
            fig_trend.add_trace(go.Scatter(
                x=df_trend["label"],
                y=df_trend["total_krw"],
                mode="lines+markers+text",
                text=[f"{v/100000000:.2f}억" if v >= 100000000 else f"{v/10000:,.0f}만" for v in df_trend["total_krw"]],
                textposition="top center",
                line=dict(color="#2563eb", width=3),
                marker=dict(size=9, color="#1d4ed8"),
                hovertemplate="<b>기간: %{x}</b><br>총자산: %{y:,.0f}원<extra></extra>"
            ))
            y_min = df_trend["total_krw"].min() * 0.92
            y_max = df_trend["total_krw"].max() * 1.08
            fig_trend.update_layout(
                xaxis=dict(type="category", title="기간 (1년 초과: 연도 / 1년 이내: 년-월)"),
                yaxis=dict(title="총 자산 (원)", tickformat=",", range=[y_min, y_max]),
                margin=dict(t=30, b=30, l=20, r=20),
                height=340
            )
            st.plotly_chart(fig_trend, use_container_width=True)
        else:
            st.info("기록된 자산 Trend가 없습니다.")

    st.divider()
    st.subheader("📋 보유 주식 상세 현황")
    if not stocks_df.empty:
        disp_stocks = stocks_df[["market", "name", "ticker", "shares", "price", "currency", "eval_krw", "account"]].copy()
        disp_stocks = disp_stocks.sort_values(by="eval_krw", ascending=False).rename(columns={
            "market": "시장",
            "name": "종목명",
            "ticker": "티커",
            "shares": "보유수량",
            "price": "현재가",
            "currency": "통화",
            "eval_krw": "원화 평가액",
            "account": "보유계좌"
        })
        st.dataframe(
            disp_stocks.style.format({
                "보유수량": "{:,.2f}",
                "현재가": "{:,.2f}",
                "원화 평가액": "{:,.0f} 원"
            }),
            use_container_width=True,
            hide_index=True
        )

# ------------------------------------------
# TAB 2: 종목별 배당 일정 & 성장 분석 (표 1개 + 그래프 1개 택일)
# ------------------------------------------
with tab2:
    st.subheader("1️⃣ 종목별 최신 배당락일 · 배당일 · 1주당 배당금 현황")

    if div_df.empty:
        st.info("아직 등록된 배당 내역이 없습니다. 바로 옆 **'➕ 배당락일·배당금 입력/관리'** 탭에서 보유 종목(SCHD, DGRO, O 등)의 배당락일·배당일·1주당 배당금을 입력해 주세요!")
    else:
        div_sorted = div_df.sort_values(by=["ticker", "ex_div_date", "quarter"]).copy()
        div_sorted["prev_dps"] = div_sorted.groupby("ticker")["dps"].shift(1)
        div_sorted["qoq_pct"] = np.where(
            div_sorted["prev_dps"].notna() & (div_sorted["prev_dps"] > 0),
            ((div_sorted["dps"] - div_sorted["prev_dps"]) / div_sorted["prev_dps"]) * 100,
            np.nan
        )

        shares_map = stocks_df.groupby("ticker")["shares"].sum().to_dict() if not stocks_df.empty else {}
        div_sorted["보유수량"] = div_sorted["ticker"].map(shares_map).fillna(0)
        div_sorted["회차수령액"] = div_sorted["dps"] * div_sorted["보유수량"]

        latest_per_ticker = div_sorted.groupby("ticker", as_index=False).last()
        summary_table = latest_per_ticker[[
            "name", "ticker", "quarter", "ex_div_date", "pay_date", "currency", "dps", "qoq_pct", "보유수량", "회차수령액"
        ]].rename(columns={
            "name": "종목명",
            "ticker": "티커",
            "quarter": "기준분기",
            "ex_div_date": "배당락일",
            "pay_date": "배당일",
            "currency": "통화",
            "dps": "1주당 배당금",
            "qoq_pct": "직전 분기 대비(%)",
            "회차수령액": "회차 배당금(세전)"
        })

        def color_growth(val):
            if pd.isna(val):
                return "color: #64748b;"
            elif val > 0:
                return "color: #dc2626; font-weight: bold;"
            elif val < 0:
                return "color: #2563eb; font-weight: bold;"
            return "color: #334155;"

        st.dataframe(
            summary_table.style
            .format({
                "1주당 배당금": "{:,.4f}",
                "직전 분기 대비(%)": lambda x: f"{x:+.2f}%" if pd.notna(x) else "기준회차",
                "보유수량": "{:,.0f}",
                "회차 배당금(세전)": "{:,.2f}"
            })
            .map(color_growth, subset=["직전 분기 대비(%)"]),
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        # [택일 1: 표] 분기 대비 1주당 배당금 증감률(%) 비교표
        st.subheader("2️⃣ 분기 대비 1주당 배당금(DPS) 증감 추이 비교표")
        st.caption("종목별 1주당 배당금 액수와 직전 분기 대비 증감률(%)을 한눈에 대조하여 배당 성장 여부를 확인합니다.")

        selected_names = st.multiselect(
            "비교할 종목 선택",
            options=div_sorted["name"].unique().tolist(),
            default=div_sorted["name"].unique().tolist()
        )
        filtered_div = div_sorted[div_sorted["name"].isin(selected_names)].copy()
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

        # [택일 2: 그래프] 연간 배당금 총액 상승/하락 비교 그래프
        st.subheader("3️⃣ 연간 배당금 총액 상승/하락 비교 그래프 (원화 환산 기준)")
        st.caption("연도별 종목별 연간 배당금 합계와 전년 대비(YoY) 증감률을 누적 막대 그래프로 비교합니다.")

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
# TAB 3: 배당락일·배당일·1주당 배당금 입력 및 편집
# ------------------------------------------
with tab3:
    st.subheader("➕ 종목별 배당락일 · 배당일 · 1주당 배당금 등록")

    with st.form("add_div_form", clear_on_submit=True):
        f1, f2, f3 = st.columns(3)
        with f1:
            stock_options = {f"{s['name']} ({s['ticker']})": s for s in data.get("stocks", [])}
            sel_label = st.selectbox("보유 종목 선택", options=list(stock_options.keys()) if stock_options else ["직접 입력"])
            custom_name = st.text_input("종목명 (직접 입력 시)", value="")
            custom_ticker = st.text_input("티커 (직접 입력 시)", value="")
        with f2:
            div_year = st.number_input("귀속 연도", min_value=2020, max_value=2035, value=datetime.now().year, step=1)
            div_quarter = st.text_input("분기/회차 표기 (예: 2026-Q4)", value=f"{datetime.now().year}-Q{(datetime.now().month-1)//3 + 1}")
            default_curr = stock_options[sel_label]["currency"] if sel_label in stock_options else "USD"
            div_currency = st.selectbox("통화", ["USD", "KRW"], index=0 if default_curr == "USD" else 1)
        with f3:
            ex_date = st.date_input("배당락일 (Ex-Dividend Date)", value=date.today())
            pay_date = st.date_input("배당일 (Payment Date)", value=date.today())
            dps_val = st.number_input("1주당 배당금 (DPS)", min_value=0.0, format="%.4f", step=0.01)

        if st.form_submit_button("배당 내역 추가하기", type="primary"):
            if sel_label in stock_options and not custom_name:
                target = stock_options[sel_label]
                t_name, t_ticker, t_curr = target["name"], target["ticker"], target["currency"]
            else:
                t_name = custom_name.strip() or "기타종목"
                t_ticker = custom_ticker.strip() or t_name
                t_curr = div_currency

            if dps_val > 0:
                data["dividend_records"].append({
                    "ticker": t_ticker,
                    "name": t_name,
                    "currency": t_curr,
                    "year": int(div_year),
                    "quarter": div_quarter.strip(),
                    "ex_div_date": ex_date.strftime("%Y-%m-%d"),
                    "pay_date": pay_date.strftime("%Y-%m-%d"),
                    "dps": float(dps_val)
                })
                st.success(f"[{t_name}] {div_quarter} 배당 내역이 추가되었습니다. 좌측 'GitHub에 저장'을 눌러 확정하세요.")
                st.rerun()
            else:
                st.error("1주당 배당금은 0보다 커야 합니다.")

    st.divider()
    st.subheader("📋 등록된 배당 내역 수정 / 삭제")
    if data.get("dividend_records"):
        edit_div_df = pd.DataFrame(data["dividend_records"])
        edited_div = st.data_editor(edit_div_df, num_rows="dynamic", use_container_width=True, key="div_table_editor")
        if st.button("배당 내역 수정사항 반영"):
            data["dividend_records"] = edited_div.dropna(subset=["ticker", "dps"]).to_dict("records")
            st.success("배당 내역이 반영되었습니다. 좌측 'GitHub에 저장' 버튼을 눌러 저장하세요.")

# ------------------------------------------
# TAB 4: 보유 자산(주식·부동산·현금) 관리
# ------------------------------------------
with tab4:
    st.subheader("📈 보유 주식 목록 수정 / 추가")
    if data.get("stocks"):
        edit_stocks_df = pd.DataFrame(data["stocks"])
    else:
        edit_stocks_df = pd.DataFrame(columns=["ticker", "name", "market", "shares", "price", "currency", "account"])

    edited_stocks = st.data_editor(edit_stocks_df, num_rows="dynamic", use_container_width=True, key="stocks_editor")
    if st.button("주식 목록 반영", type="primary"):
        cleaned_s = edited_stocks.dropna(subset=["name", "ticker"]).fillna({"market": "US", "shares": 0, "price": 0, "currency": "USD", "account": "-"})
        data["stocks"] = cleaned_s.to_dict("records")
        st.success("주식 목록이 업데이트되었습니다. 좌측 'GitHub에 저장'을 눌러 저장하세요.")

    st.divider()
    c_re, c_ca = st.columns(2)
    with c_re:
        st.subheader("🏠 부동산 자산 수정")
        edit_re_df = pd.DataFrame(data.get("real_estate", [])) if data.get("real_estate") else pd.DataFrame(columns=["name", "value_krw", "note"])
        edited_re = st.data_editor(edit_re_df, num_rows="dynamic", use_container_width=True, key="re_editor")
        if st.button("부동산 내역 반영"):
            data["real_estate"] = edited_re.dropna(subset=["name"]).fillna({"value_krw": 0, "note": ""}).to_dict("records")
            st.success("부동산 내역이 반영되었습니다.")

    with c_ca:
        st.subheader("💵 현금성 자산(CMA 등) 수정")
        edit_ca_df = pd.DataFrame(data.get("cash", [])) if data.get("cash") else pd.DataFrame(columns=["name", "value_krw", "note"])
        edited_ca = st.data_editor(edit_ca_df, num_rows="dynamic", use_container_width=True, key="ca_editor")
        if st.button("현금성 자산 반영"):
            data["cash"] = edited_ca.dropna(subset=["name"]).fillna({"value_krw": 0, "note": ""}).to_dict("records")
            st.success("현금성 자산이 반영되었습니다.")
