import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# ==========================================
# [설정] 페이지 기본 설정 (가장 위에 배치 필수)
# ==========================================
st.set_page_config(
    page_title="서울시 반려동물 인프라 불균형 분석",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# [함수 정의] 데이터 필터링 및 시각화 유틸리티
# ==========================================

def filter_data(df, gu_list=None, status_list=None, night_only=False):
    """
    시군구(gu_list), 영업상태(status_list), 야간/24시 여부 조건에 맞춰 데이터를 필터링하는 함수
    """
    filtered = df.copy()
    if gu_list:
        filtered = filtered[filtered["시군구"].isin(gu_list)]
    if status_list:
        filtered = filtered[filtered["영업상태명"].isin(status_list)]
    if night_only:
        filtered = filtered[filtered["야간_24시_키워드"] == 1]
    return filtered


def kpi(df):
    """
    핵심 지표 3가지를 계산해 반환하는 함수
    """
    if df.empty:
        return 0, 0, 0.0
    
    active_hospitals = df[df["정상영업_여부"] == 1]
    num_active = len(active_hospitals)
    num_emergency = active_hospitals["야간_24시_키워드"].sum()
    
    district_stats = df.groupby("시군구").agg(
        정상영업_병원수=("정상영업_여부", "sum"),
        총_등록_누계=("총 등록 누계", "first")
    ).reset_index()
    
    district_stats = district_stats[district_stats["총_등록_누계"] > 0]
    
    if not district_stats.empty:
        ratio_series = district_stats["정상영업_병원수"] / (district_stats["총_등록_누계"] / 10000)
        avg_per_10k = round(ratio_series.mean(), 2)
    else:
        avg_per_10k = 0.0
        
    return num_active, int(num_emergency), float(avg_per_10k)


def make_gu_chart(df):
    """
    자치구별 반려동물 1만 마리당 정상영업 동물병원 수 비교 차트 반환
    """
    if df.empty:
        fig = go.Figure()
        fig.update_layout(title="데이터가 존재하지 않습니다.")
        return fig

    district_stats = df.groupby("시군구").agg(
        정상영업_병원수=("정상영업_여부", "sum"),
        총_등록_누계=("총 등록 누계", "first")
    ).reset_index()
    
    district_stats = district_stats[district_stats["총_등록_누계"] > 0]
    if district_stats.empty:
        fig = go.Figure()
        fig.update_layout(title="유효한 등록 통계 데이터가 없습니다.")
        return fig
        
    district_stats["1만마리당_병원수"] = (district_stats["정상영업_병원수"] / (district_stats["총_등록_누계"] / 10000)).round(2)
    district_stats = district_stats.sort_values(by="1만마리당_병원수", ascending=False)

    fig = px.bar(
        district_stats,
        x="시군구",
        y="1만마리당_병원수",
        title="자치구별 반려동물 1만 마리당 정상영업 동물병원 수",
        labels={"1만마리당_병원수": "병원 수 (1만 마리당)", "시군구": "자치구"},
        text="1만마리당_병원수",
        color="1만마리당_병원수",
        color_continuous_scale="Tealgrn"
    )
    fig.update_traces(texttemplate='%{text}', textposition='outside')
    fig.update_layout(xaxis_tickangle=-45, height=450)
    return fig


def make_scatter_chart(df):
    """
    자치구별 반려동물 등록 누계와 정상영업 병원 수 상관관계 차트 반환
    """
    if df.empty:
        fig = go.Figure()
        fig.update_layout(title="데이터가 존재하지 않습니다.")
        return fig
        
    district_stats = df.groupby("시군구").agg(
        정상영업_병원수=("정상영업_여부", "sum"),
        총_등록_누계=("총 등록 누계", "first")
    ).reset_index()
    
    if len(district_stats) < 2:
        fig = px.scatter(
            district_stats,
            x="총_등록_누계",
            y="정상영업_병원수",
            text="시군구",
            title="자치구별 반려동물 등록 수 vs 정상영업 병원 수"
        )
    else:
        fig = px.scatter(
            district_stats,
            x="총_등록_누계",
            y="정상영업_병원수",
            text="시군구",
            trendline="ols",
            title="자치구별 반려동물 등록 수 vs 정상영업 병원 수"
        )
    fig.update_traces(textposition='top center')
    fig.update_layout(height=450)
    return fig

# ==========================================
# [데이터 불러오기] @st.cache_data 적용
# ==========================================
@st.cache_data
def load_data():
    # 인코딩 예외처리 (utf-8-sig 선시도 후 cp949 적용)
    try:
        df = pd.read_csv("merged.csv", encoding="utf-8-sig")
    except Exception:
        df = pd.read_csv("merged.csv", encoding="cp949")
    
    # 분석 데이터 기본 전처리
    df = df[df["시군구"].notna()]
    return df

try:
    raw_df = load_data()
except Exception as e:
    st.error(f"데이터를 로드하는 데 실패했습니다. 파일 경로 및 인코딩을 확인해 주세요. 오류: {e}")
    st.stop()

# ==========================================
# [UI 구조] 대시보드 뷰 및 타이틀
# ==========================================
st.title("🐾 서울시 자치구별 반려동물 등록 규모와 야간·응급 동물병원 인프라는 얼마나 불균형할까?")
st.caption("반려동물 등록 현황 데이터와 행정 인허가 데이터를 융합 분석한 야간·응급 진료 취약지 탐색 대시보드입니다.")
st.markdown("---")

# ==========================================
# [사이드바] 필터 컨트롤
# ==========================================
st.sidebar.header("🔍 데이터 필터링")

# 1. 자치구 멀티셀렉트
all_gus = sorted(raw_df["시군구"].unique())
selected_gus = st.sidebar.multiselect("자치구 선택 (선택 안 할 시 전체)", all_gus, default=[])

# 2. 영업상태 멀티셀렉트
all_statuses = sorted(raw_df["영업상태명"].dropna().unique())
default_statuses = [s for s in all_statuses if s == "영업/정상"]
selected_statuses = st.sidebar.multiselect("영업 상태 선택", all_statuses, default=default_statuses)

# 3. 야간/24시 조건 토글
night_only_toggle = st.sidebar.checkbox("🌙 야간/24시/응급 가능 병원만 보기", value=False)

# 데이터 필터링 실행
filtered_df = filter_data(
    raw_df, 
    gu_list=selected_gus if len(selected_gus) > 0 else None,
    status_list=selected_statuses if len(selected_statuses) > 0 else None,
    night_only=night_only_toggle
)

# 필터 결과 예외 처리 (0행인 경우)
if filtered_df.empty:
    st.warning("⚠️ 선택하신 조건에 해당하는 동물병원 데이터가 없습니다. 필터 옵션을 변경해 주세요.")
    st.stop()

# ==========================================
# [KPI 카드 영역]
# ==========================================
active_cnt, emergency_cnt, avg_10k = kpi(filtered_df)

col1, col2, col3 = st.columns(3)
with col1:
    st.metric(label="🏥 분석 대상 병원 수 (정상영업)", value=f"{active_cnt}개")
with col2:
    st.metric(label="🌙 야간·24시·응급 가능 병원 수", value=f"{emergency_cnt}개")
with col3:
    st.metric(label="📊 반려동물 1만마리당 평균 병원 수", value=f"{avg_10k:.2f}개")

st.markdown("---")

# ==========================================
# [메인 차트 영역] 가로 2열 배치
# ==========================================
chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    st.markdown("##### 📊 자치구별 반려동물 수 대비 인프라 격차")
    fig1 = make_gu_chart(filtered_df)
    st.plotly_chart(fig1, use_container_width=True)

with chart_col2:
    st.markdown("##### 📈 반려동물 등록 수 vs 정상영업 병원 수 상관성")
    fig2 = make_scatter_chart(filtered_df)
    st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

# ==========================================
# [데이터 뷰 영역] Expander 처리
# ==========================================
with st.expander("📋 필터링된 동물병원 상세 데이터 보기"):
    st.dataframe(
        filtered_df[["사업장명", "시군구", "영업상태명", "도로명주소", "야간_24시_키워드", "총 등록 누계"]],
        use_container_width=True
    )
