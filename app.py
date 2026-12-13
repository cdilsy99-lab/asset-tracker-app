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

    # 자동 100% 보정 컨트롤 영역
    c_auto1, c_auto2, c_auto3 = st.columns([1.4, 1.3, 1.3])
    with c_auto1:
        item_names = [f"{r['종목명']} ({r['티커']})" for _, r in edited_df.iterrows()]
        filler_idx = st.selectbox(
            "잔여 비중 자동 채움 기준 종목",
            range(len(item_names)),
            format_func=lambda i: item_names[i],
            help="다른 종목 비중만 입력한 뒤, 남은 퍼센트를 몰아줄 기준 종목입니다.",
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

    if abs(rem_pct) <= 0.05:
        st.success(f"현재 입력 합계: **{raw_sum:.1f}%** (정확히 100%입니다)")
    elif rem_pct > 0:
        st.info(f"현재 입력 합계: **{raw_sum:.1f}%** (부족한 **{rem_pct:.1f}%**는 아래 계산에서 자동 비율 보정되며, 위 버튼으로 즉시 100% 고정 가능합니다)")
    else:
        st.warning(f"현재 입력 합계: **{raw_sum:.1f}%** (**{abs(rem_pct):.1f}%** 초과 — 위 '비율 유지 100% 자동 환산' 버튼을 누르면 바로 맞춰집니다)")

    # 리밸런싱 계산 (입력 합계가 100%가 아니어도 자동으로 100% 정규화하여 즉시 산출)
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
                "권장 액션": action_txt,
                "예상 체결금액": f"{exec_krw:+,}원",
                "참고 계좌": ", ".join(it["accounts"]),
            })

    m1, m2, m3 = st.columns(3)
    m1.metric("리밸런싱 기준 총액", f"{target_total_krw:,.0f} 원")
    m2.metric("총 매수 필요 금액", f"{total_buy_krw:,.0f} 원")
    if "적립식" in rebal_mode:
        m3.metric("매수 후 잔여 현금", f"{max(0, new_cash_krw - total_buy_krw):,.0f} 원")
    else:
        m3.metric("총 매도 필요 금액", f"{total_sell_krw:,.0f} 원")

    st.dataframe(pd.DataFrame(order_rows), use_container_width=True, hide_index=True)
