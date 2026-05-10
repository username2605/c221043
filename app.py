import streamlit as st
import pandas as pd
from pyomo.environ import *
import matplotlib.pyplot as plt

st.set_page_config(page_title="원예장비 생산계획", layout="wide")

st.title("원예장비 제조업체 총괄생산계획")

# 사이드바 
st.sidebar.header("비용, 파라미터 설정")
c_w = st.sidebar.number_input("정규시간 노동비 (W)", value=640)
c_o = st.sidebar.number_input("초과시간 노동비 (O)", value=6)
c_h = st.sidebar.number_input("고용비용 (H)", value=300)
c_l = st.sidebar.number_input("해고비용 (L)", value=500)
c_i = st.sidebar.number_input("재고유지비 (I)", value=2)
c_s = st.sidebar.number_input("재고부족비 (S)", value=5)
c_p = st.sidebar.number_input("재료비 (P)", value=10)
c_c = st.sidebar.number_input("하청비용 (C)", value=30)

st.sidebar.header("초기 및 기말 조건")
w_0 = st.sidebar.number_input("초기 작업자 수", value=80)
i_0 = st.sidebar.number_input("초기 재고량", value=1000)
i_target = st.sidebar.number_input("기말 목표 재고량", value=500)

st.sidebar.header("수요 설정")
demand_input = st.sidebar.text_input("월별 수요 (쉼표로 구분)", "1600, 3000, 3200, 3800, 2200, 2200")
D = [int(x.strip()) for x in demand_input.split(",")]

# 최적화 모델
def solve_app(D, params, initial):
    TH = len(D)
    TIME = range(0, TH+1)
    T = range(1, TH+1)
    
    m = ConcreteModel()
    m.W = Var(TIME, domain=NonNegativeIntegers)
    m.H = Var(TIME, domain=NonNegativeIntegers)
    m.L = Var(TIME, domain=NonNegativeIntegers)
    m.P = Var(TIME, domain=NonNegativeIntegers)
    m.I = Var(TIME, domain=NonNegativeIntegers)
    m.S = Var(TIME, domain=NonNegativeIntegers)
    m.C = Var(TIME, domain=NonNegativeIntegers)
    m.O = Var(TIME, domain=NonNegativeIntegers)

    m.Cost = Objective(expr = sum(
        params['W']*m.W[t] + params['O']*m.O[t] + params['H']*m.H[t] + params['L']*m.L[t] +
        params['I']*m.I[t] + params['S']*m.S[t] + params['P']*m.P[t] + params['C']*m.C[t] for t in T),
        sense=minimize)

    m.con = ConstraintList()
    for t in T:
        m.con.add(m.W[t] == m.W[t-1] + m.H[t] - m.L[t])
        m.con.add(m.P[t] <= 40*m.W[t] + 0.25*m.O[t])
        m.con.add(m.I[t] == m.I[t-1] + m.P[t] + m.C[t] - D[t-1] - m.S[t-1] + m.S[t])
        m.con.add(m.O[t] <= 10*m.W[t])

    m.con.add(m.W[0] == initial['W0'])
    m.con.add(m.I[0] == initial['I0'])
    m.con.add(m.S[0] == 0)
    m.con.add(m.I[TH] >= initial['IT'])
    m.con.add(m.S[TH] == 0)

    solver = SolverFactory('glpk')
    import os
    glpk_p = r'C:\Users\niced\Desktop\winglpk-4.65\glpk-4.65\w64\glpsol.exe'
    if os.path.exists(glpk_p):
        solver = SolverFactory('glpk', executable=glpk_p)
        
    solver.solve(m)
    return m, TH

# 결과 출력
if st.button("최적화 실행"):
    params = {'W':c_w, 'O':c_o, 'H':c_h, 'L':c_l, 'I':c_i, 'S':c_s, 'P':c_p, 'C':c_c}
    initial = {'W0':w_0, 'I0':i_0, 'IT':i_target}
    
    model, TH = solve_app(D, params, initial)
    
    T = range(1, TH+1)
    m1, m2, m3, m4 = st.columns(4)
    
    with m1:
        st.metric(label="총 생산 비용", value=f"{model.Cost():,.0f}원")
    with m2:
        avg_workers = sum(model.W[t]() for t in T) / TH
        st.metric(label="평균 필요 인원", value=f"{avg_workers:.1f}명")
    with m3:
        total_subcontract = sum(model.C[t]() for t in T)
        st.metric(label="총 외주 물량", value=f"{total_subcontract:,.0f}개")
    with m4:
        max_inventory = max(model.I[t]() for t in T)
        st.metric(label="최대 재고 수준", value=f"{max_inventory:,.0f}개")

    res_data = {
        "월": [f"{t}월" for t in range(1, TH+1)],
        "수요(D)": D,
        "작업자(W)": [model.W[t]() for t in range(1, TH+1)],
        "고용(H)": [model.H[t]() for t in range(1, TH+1)],
        "해고(L)": [model.L[t]() for t in range(1, TH+1)],
        "생산(P)": [model.P[t]() for t in range(1, TH+1)],
        "재고(I)": [model.I[t]() for t in range(1, TH+1)],
        "부족재고(S)": [model.S[t]() for t in range(1, TH+1)],
        "외주(C)": [model.C[t]() for t in range(1, TH+1)],
        "잔업(O)": [model.O[t]() for t in range(1, TH+1)]
    }
    df = pd.DataFrame(res_data)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("월별 생산 및 수요 현황")
        st.bar_chart(df.set_index("월")[["수요(D)", "생산(P)", "외주(C)"]])
        
    with col2:
        st.subheader("재고 및 노동력 변화")
        st.line_chart(df.set_index("월")[["재고(I)", "작업자(W)"]])
        
    st.subheader("상세 생산계획")
    st.table(df.set_index("월").style.format("{:,.0f}"))