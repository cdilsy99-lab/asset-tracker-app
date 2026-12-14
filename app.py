# ==============================================================================
# [UPGRADE PACK] 1. 배당락일 D-Day 알림 센터 & 2. 해외주식 양도소득세(250만 원 비과세) 시뮬레이터
# ==============================================================================
def render_tax_and_dividend_alert_module():
    import pandas as pd
    from datetime import datetime, timezone, timedelta

    st.markdown("---")
    st.subheader("🛡️ 절세 & 배당 일정 인텔리전스 (Upgrade)")

    data = st.session_state.get("portfolio_data") or load_data()
    fx_rate = float(data.get("meta", {}).get("fx_usd_krw", 1350.0))
    stocks = data.get("stocks", [])
    tracking = data.get("dividend_tracking", {})
    kst_today = datetime.now(timezone(timedelta(hours=9))).date()

    up_tab1, up_tab2 = st.tabs([
        "⏰ 배당락일 D-Day 알림 센터",
        "🧾 해외주식 양도세(250만 원 비과세) & 손익통산 시뮬레이터",
    ])

    # --------------------------------------------------------------------------
    # TAB 1: 배당락일 D-Day 알림 센터
    # --------------------------------------------------------------------------
    with up_tab1:
        st.caption("공시된 차기 배당락일(Ex-Dividend Date)을 추적합니다. 배당을 받으려면 배당락일 최소 1영업일 전(미국 기준)까지 매수를 완료해야 합니다.")
        alert_rows = []
        agg_by_ticker = {}
        for s in stocks:
            tk = (s.get("ticker") or "").strip()
            if not tk:
                continue
            agg_by_ticker.setdefault(tk, {
                "name": s.get("name", tk),
                "shares": 0.0,
                "currency": (s.get("currency") or "USD").upper(),
            })
            agg_by_ticker[tk]["shares"] += float(s.get("shares", 0))

        for tk, info in agg_by_ticker.items():
            tr = tracking.get(tk, {})
            up_ex = str(tr.get("upcoming_ex_date") or "").strip()
            up_pay = str(tr.get("upcoming_pay_date") or "-").strip()
            last_dps = float(tr.get("last_received_dps") or 0)
            if not last_dps and tr.get("history"):
                last_dps = float(tr["history"][-1].get("dps", 0))

            d_day_label = "공시 대기"
            sort_key = 9999
            if up_ex and len(up_ex) >= 10:
                try:
                    ex_dt = datetime.strptime(up_ex[:10], "%Y-%m-%d").date()
                    diff = (ex_dt - kst_today).days
                    sort_key = diff if diff >= 0 else 5000 + abs(diff)
                    if diff == 0:
                        d_day_label = "🔥 D-Day (오늘 배당락)"
                    elif diff > 0:
                        d_day_label = f"⏳ D-{diff}"
                    else:
                        d_day_label = f"경과 (D+{abs(diff)})"
                except Exception:
                    pass

            est_krw = info["shares"] * last_dps * (fx_rate if info["currency"] == "USD" else 1.0) * 0.846
            alert_rows.append({
                "_sort": sort_key,
                "상태": d_day_label,
                "종목명": f"{info['name']} ({tk})",
                "보유수량": f"{info['shares']:,.0f}주",
                "차기 배당락일": up_ex if up_ex else "-",
                "예상 지급일": up_pay if up_pay else "-",
                "직전 1주당 배당": f"${last_dps:,.4f}" if info["currency"] == "USD" else f"{last_dps:,.0f}원",
                "예상 세후 수령액": f"{int(round(est_krw)):,}원",
            })

        if alert_rows:
            alert_rows.sort(key=lambda x: x["_sort"])
            df_alert = pd.DataFrame(alert_rows).drop(columns=["_sort"])
            st.dataframe(df_alert, use_container_width=True, hide_index=True)
        else:
            st.info("표시할 보유 종목 배당 정보가 없습니다. 상단의 시세·배당 갱신 버튼을 먼저 눌러주세요.")

    # --------------------------------------------------------------------------
    # TAB 2: 해외주식 양도소득세(연 250만 원 비과세) & 손익통산 시뮬레이터
    # --------------------------------------------------------------------------
    with up_tab2:
        st.caption("해외주식 매매차익은 연간 250만 원까지 기본공제(비과세)되며, 초과분에 대해서만 22%(지방소득세 포함) 양도소득세가 부과됩니다.")
        us_holdings = [
            s for s in stocks
            if (s.get("currency") or "").upper() == "USD"
            and float(s.get("shares", 0)) > 0
            and float(s.get("avg_price", 0)) > 0
            and not any(k in str(s.get("account", "")).upper() for k in ["ISA", "연금", "IRP"])
        ]

        if not us_holdings:
            st.info("매수 평단가가 입력된 일반 계좌 해외주식(USD) 종목이 없습니다.")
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
        for idx, s in enumerate(us_holdings):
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
                tax_free_shares = shares
                est_tax_all = 0.0
                action_guide = f"전량 매도 시 {abs(int(round(total_unrealized_krw))):,}원 손실상계(절세) 활용 가능"
            else:
                tax_free_shares = shares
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

        st.markdown("##### 🎯 종목별 매도 주수 시뮬레이션")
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


try:
    render_tax_and_dividend_alert_module()
except Exception as _up_err:
    st.warning(f"절세·배당 업그레이드 모듈 로딩 알림: {_up_err}")
