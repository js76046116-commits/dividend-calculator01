import streamlit as st
import pandas as pd
import plotly.express as px

# --- 페이지 설정 ---
st.set_page_config(page_title="배당주 복리 계산기 Pro (Fixed)", layout="wide", page_icon="⚡")

# --- 스타일링 ---
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 15px;
        border-radius: 10px;
        border-left: 5px solid #ff4b4b;
    }
</style>
""", unsafe_allow_html=True)

st.title("⚡ 범용 배당주 복리 계산기 Pro (오류 수정완료)")
st.caption("성장률 변경 시 매월 즉시 반영되도록 로직이 수정되었습니다.")
st.markdown("---")

# ==========================================
# 1. 사이드바: 입력 패널
# ==========================================
with st.sidebar:
    st.header("⚙️ 시나리오 설정")

    # --- 기본 정보 ---
    st.subheader("1. 종목 및 환율")
    ticker_name = st.text_input("종목명", value="TSLY")
    exchange_rate = st.number_input("환율 (원/$)", value=1470.0, step=10.0)
    current_price = st.number_input("현재 주가 ($)", value=39.16, format="%.2f")

    # --- 배당 정보 ---
    st.subheader("2. 배당 및 성장률")
    div_freq = st.selectbox("배당 주기", ["주배당 (Weekly)", "월배당 (Monthly)", "분기배당 (Quarterly)", "연배당 (Yearly)"], index=0)
    div_amount = st.number_input("1회당 배당금 ($)", value=0.935, format="%.4f")
    
    st.markdown("---")
    st.markdown("**📉 성장률 설정 (매월 반영)**")
    # TSLY용 마이너스 기본값
    div_growth_rate = st.number_input("연 배당 성장률 (%)", value=-10.0, step=0.5, format="%.1f") / 100
    price_growth_rate = st.number_input("연 주가 상승률 (%)", value=-25.0, step=0.5, format="%.1f") / 100
    
    st.info(f"💡 월 단위로 환산되어 적용됩니다.\n- 월 주가 변동: {(1+price_growth_rate)**(1/12)-1:.2%}\n- 월 배당 변동: {(1+div_growth_rate)**(1/12)-1:.2%}")

    # --- 투자 규모 ---
    st.subheader("3. 기간 및 세금")
    initial_krw = st.number_input("초기 투자금 (원)", value=10000000, step=1000000)
    monthly_contribution_krw = st.number_input("월 적립금 (원)", value=0, step=100000)
    years = st.slider("투자 기간 (년)", 1, 30, 1) # 1년으로 해도 변화 보이게 설정
    
    with st.expander("세금 설정"):
        div_tax_rate = st.number_input("배당세 (%)", value=15.4) / 100
        cap_tax_rate = st.number_input("양도세 (%)", value=22.0) / 100
        basic_deduction = st.number_input("기본공제 (원)", value=2500000)

# ==========================================
# 2. 정밀 계산 로직 (수정됨: 월 복리 적용 + 리턴값 추가)
# ==========================================
def run_simulation():
    initial_usd = initial_krw / exchange_rate
    initial_shares = initial_usd / current_price
    total_months = years * 12
    
    # 주기별 월간 지급 횟수
    freq_map = {"월배당 (Monthly)": 1, "분기배당 (Quarterly)": 1/3, "연배당 (Yearly)": 1/12, "주배당 (Weekly)": 4.33}
    payouts_per_month_avg = freq_map[div_freq] 
    
    # 데이터 저장소
    data_simple = []
    data_compound = []
    
    s_shares = initial_shares
    s_cash_accum = 0
    s_invested_krw = initial_krw
    
    c_shares = initial_shares
    c_invested_krw = initial_krw
    
    # 변동치 적용을 위한 변수
    sim_price = current_price
    sim_div = div_amount
    
    # [핵심 수정] 연 수익률을 월 복리 승수로 변환
    monthly_price_factor = (1 + price_growth_rate) ** (1/12)
    monthly_div_factor = (1 + div_growth_rate) ** (1/12)
    
    for m in range(1, total_months + 1):
        # 1. 가격 및 배당금 변동 (매월 적용)
        sim_price *= monthly_price_factor
        sim_div *= monthly_div_factor
        
        # 2. 이번 달 배당 지급 여부 체크
        is_payout_month = True
        payout_multiplier = 0
        
        if div_freq in ["주배당 (Weekly)", "월배당 (Monthly)"]:
            payout_multiplier = payouts_per_month_avg
        elif div_freq == "분기배당 (Quarterly)":
            if m % 3 == 0: payout_multiplier = 1
            else: payout_multiplier = 0
        elif div_freq == "연배당 (Yearly)":
            if m % 12 == 0: payout_multiplier = 1
            else: payout_multiplier = 0
            
        # 3. 월 적립 (환율 고정 가정)
        monthly_add_usd = (monthly_contribution_krw / exchange_rate)
        
        # --- 단리 계산 ---
        s_shares += monthly_add_usd / sim_price
        s_invested_krw += monthly_contribution_krw
        
        if payout_multiplier > 0:
            div_gross = s_shares * sim_div * payout_multiplier
            div_net = div_gross * (1 - div_tax_rate)
            s_cash_accum += (div_net * exchange_rate)
            
        s_asset = (s_shares * sim_price * exchange_rate) + s_cash_accum
        
        # --- 복리 계산 ---
        c_shares += monthly_add_usd / sim_price
        c_invested_krw += monthly_contribution_krw
        
        if payout_multiplier > 0:
            div_gross_c = c_shares * sim_div * payout_multiplier
            div_net_c_usd = div_gross_c * (1 - div_tax_rate)
            # 재투자
            new_shares = div_net_c_usd / sim_price
            c_shares += new_shares
            
        c_asset = c_shares * sim_price * exchange_rate
        
        # 기록
        common = {"Month": m, "Year": round(m/12, 1), "Price": sim_price, "Div": sim_div}
        data_simple.append({**common, "Type": "단리", "Asset": s_asset, "Shares": s_shares, "Cash": s_cash_accum})
        data_compound.append({**common, "Type": "복리", "Asset": c_asset, "Shares": c_shares, "Cash": 0})
        
    # [수정] initial_shares를 반환값에 추가했습니다.
    return pd.DataFrame(data_simple), pd.DataFrame(data_compound), s_invested_krw, c_invested_krw, sim_price, sim_div, initial_shares

# [수정] 반환값을 여기서도 똑같이 받아줍니다.
df_s, df_c, inv_s, inv_c, final_price, final_div, initial_shares = run_simulation()

# ==========================================
# 3. 결과 대시보드
# ==========================================
# 최종값 계산
last_s = df_s.iloc[-1]
last_c = df_c.iloc[-1]

# 양도세
gain_s = (last_s["Shares"] * last_s["Price"] * exchange_rate) - inv_s
tax_s = max(0, (gain_s - basic_deduction) * cap_tax_rate)
res_s = last_s["Asset"] - tax_s

gain_c = last_c["Asset"] - inv_c
tax_c = max(0, (gain_c - basic_deduction) * cap_tax_rate)
res_c = last_c["Asset"] - tax_c

# --- UI 표시 ---
st.subheader("🔎 성장률 반영 검증")
col_check1, col_check2, col_check3 = st.columns(3)
with col_check1:
    st.info("**주가 변화 ($)**")
    st.write(f"{current_price} ➝ **{final_price:.2f}**")
    st.caption(f"변동률: {(final_price/current_price-1)*100:.1f}%")
with col_check2:
    st.info("**1회 배당금 변화 ($)**")
    st.write(f"{div_amount} ➝ **{final_div:.4f}**")
    st.caption(f"변동률: {(final_div/div_amount-1)*100:.1f}%")
with col_check3:
    st.warning("**최종 자산 차이 (복리 vs 단리)**")
    diff = res_c - res_s
    st.write(f"**+{diff:,.0f} 원**")
    st.caption("재투자가 만든 차이")

st.markdown("---")

# 메인 결과
col1, col2 = st.columns(2)
with col1:
    st.markdown("""<div class='metric-card'><h3>🐢 단리 (배당 소비)</h3>""", unsafe_allow_html=True)
    st.metric("최종 손에 쥐는 돈", f"{res_s:,.0f} 원", delta=f"{(res_s-inv_s)/inv_s*100:.1f}%")
    st.write(f"최종 보유 주식: {last_s['Shares']:,.1f} 주")
    st.write(f"누적 현금 배당: {last_s['Cash']:,.0f} 원")

with col2:
    st.markdown("""<div class='metric-card'><h3>🐇 복리 (재투자)</h3>""", unsafe_allow_html=True)
    st.metric("최종 손에 쥐는 돈", f"{res_c:,.0f} 원", delta=f"{(res_c-inv_s)/inv_s*100:.1f}%")
    st.write(f"최종 보유 주식: {last_c['Shares']:,.1f} 주")
    st.write(f"재투자로 늘어난 주식: +{last_c['Shares'] - initial_shares:.1f} 주")

# 차트
st.subheader("📈 자산 변화 차트")
df_all = pd.concat([df_s, df_c])
fig = px.line(df_all, x="Month", y="Asset", color="Type", 
              color_discrete_map={"단리": "gray", "복리": "#ff4b4b"})
st.plotly_chart(fig, use_container_width=True)