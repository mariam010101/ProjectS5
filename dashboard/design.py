import streamlit as st


def apply_design():

    st.markdown("""
    <style>

    .stApp {
        background: #F8F9F5;
    }

    .block-container {
        max-width: 1450px;
        padding-top: 2.5rem;
        padding-bottom: 3rem;
    }

    h1, h2, h3 {
        color: #193B32 !important;
        letter-spacing: -0.035em;
    }

    h1 {
        font-size: 2.7rem !important;
        font-weight: 750 !important;
    }

    [data-testid="stSidebar"] {
        background: #EAF0EA;
        border-right: 1px solid #DCE5DC;
    }

    [data-testid="stMetric"] {
        background: white;
        padding: 22px;
        border: 1px solid #E0E7DF;
        border-radius: 18px;
        box-shadow: 0 3px 12px rgba(25,59,50,0.04);
    }

    [data-testid="stMetricValue"] {
        color: #193B32;
        font-weight: 700;
    }

    [data-testid="stMetricLabel"] {
        color: #62766B;
    }

    [data-testid="stForm"] {
        background: white;
        border: 1px solid #DCE5DC;
        border-radius: 20px;
        padding: 24px;
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 18px;
    }

    .stButton button,
    .stFormSubmitButton button,
    .stDownloadButton button {
        border-radius: 12px;
        min-height: 46px;
        font-weight: 600;
        transition: 0.15s ease;
    }

    .stButton button:hover {
        border-color: #347864;
        color: #347864;
    }

    button[kind="primary"] {
        background: #193B32 !important;
        color: white !important;
        border: none !important;
    }

    button[kind="primary"]:hover {
        background: #347864 !important;
    }

    [data-baseweb="input"],
    [data-baseweb="select"] {
        border-radius: 10px !important;
    }

    [data-testid="stDataFrame"] {
        border-radius: 14px;
        overflow: hidden;
    }

    [data-testid="stPlotlyChart"] {
        background: white;
        border-radius: 18px;
        padding: 8px;
    }

    hr {
        border-color: #DCE5DC;
    }

    .hero {
        background: linear-gradient(
            120deg, #193B32, #347864
        );
        border-radius: 24px;
        padding: 36px;
        margin-bottom: 28px;
        color: white;
    }

    .hero h1 {
        color: white !important;
        margin: 0;
    }

    .hero p {
        color: #D8E9DF;
        font-size: 1.05rem;
        margin-top: 12px;
    }

    .eyebrow {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 3px;
        color: #B8D8C8;
        margin-bottom: 12px;
    }

    </style>
    """, unsafe_allow_html=True)


def estimator_header():

    st.markdown("""
    <div class="hero">
        <div class="eyebrow">
            BERLIN LIVING / PROPERTY INTELLIGENCE
        </div>
        <h1>Find the right rental price.</h1>
        <p>
            Discover the market value of your apartment,
            explore its neighborhood and rent with confidence.
        </p>
    </div>
    """, unsafe_allow_html=True)

