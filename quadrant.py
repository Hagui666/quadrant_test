import pandas as pd
import numpy as np
import plotly.express as px
import streamlit as st

APP_PASSWORD = st.secrets["APP_PASSWORD"]

password = st.text_input("請輸入存取密碼", type="password")

if password != APP_PASSWORD:
    st.stop()

st.set_page_config(page_title="象限散點圖", layout="wide")

# ====== 黑色主題（主頁 + 側欄）======
st.markdown(
    """
    <style>
      .stApp { background-color: #0e1117; color: #ffffff; }
      [data-testid="stSidebar"] { background-color: #0e1117; }
      /* 讓一般文字/標題在黑底可讀 */
      h1, h2, h3, h4, h5, h6, p, div, span, label { color: #ffffff !important; }
    </style>
    """,
    unsafe_allow_html=True
)

# ====== 讀檔 ======
# file_path = r"C:\Users\ian.chiang\OneDrive - wowprime.com\data\開發部專案管理\C-Money系統\指標品牌_營收力\sample.xlsx"
df = pd.read_excel(r"sample.xlsx")

x_col = "202512營收力"
y_col = "202512成長率"

need_cols = [x_col, y_col, "品牌門市", "city", "district", "商圈名稱(KIWI)"]
missing = [c for c in need_cols if c not in df.columns]
if missing:
    st.error(f"缺少欄位：{missing}\n目前欄位：{list(df.columns)}")
    st.stop()

def to_numeric_series(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)

    s2 = s.astype(str).str.strip()
    s2 = s2.replace({"": np.nan, "nan": np.nan, "None": np.nan, "NA": np.nan, "N/A": np.nan})

    is_pct = s2.str.contains("%", na=False)
    s2 = s2.str.replace(",", "", regex=False).str.replace("%", "", regex=False)

    out = pd.to_numeric(s2, errors="coerce")
    out = np.where(is_pct, out / 100.0, out)  # 12% -> 0.12
    return pd.Series(out, index=s.index, dtype="float64")

df["_x"] = to_numeric_series(df[x_col])
df["_y_raw"] = to_numeric_series(df[y_col])

df = df.dropna(subset=["_x", "_y_raw"]).copy()

# ====== (1) 修正成長率到 0~1：偵測式轉換 ======
# 如果 y 最大值看起來像 0~100(%) 或更大，就除以 100
y_max = float(df["_y_raw"].max())
if y_max > 1.5:   # 例如 80 表示 80%
    df["_y"] = df["_y_raw"] / 100.0
else:
    df["_y"] = df["_y_raw"]

# ====== 側邊欄：篩選器與開關 ======
st.sidebar.header("篩選與顯示設定")

city_list = ["全部"] + sorted(df["city"].dropna().astype(str).unique().tolist())
city_pick = st.sidebar.selectbox("依 city 篩選", city_list, index=0)

# ✅ (3) 資料標籤開關：加回來
show_labels = st.sidebar.toggle("顯示資料標籤（品牌門市）", value=False)

cut_mode = st.sidebar.radio("分界點", ["平均值", "中位數"], index=0)

# 套用 city 篩選
fdf = df.copy()
if city_pick != "全部":
    fdf = fdf[fdf["city"].astype(str) == city_pick].copy()

if len(fdf) == 0:
    st.warning("此 city 篩選結果為空，請改選其他 city。")
    st.stop()

# ====== 分界點 ======
if cut_mode == "平均值":
    x_cut = float(fdf["_x"].mean())
    y_cut = float(fdf["_y"].mean())
else:
    x_cut = float(fdf["_x"].median())
    y_cut = float(fdf["_y"].median())

# ====== 象限分類 ======
conds = [
    (fdf["_x"] >= x_cut) & (fdf["_y"] >= y_cut),
    (fdf["_x"] < x_cut) & (fdf["_y"] >= y_cut),
    (fdf["_x"] < x_cut) & (fdf["_y"] < y_cut),
    (fdf["_x"] >= x_cut) & (fdf["_y"] < y_cut),
]
labels = ["第一象限", "第二象限", "第三象限", "第四象限"]
fdf["象限"] = np.select(conds, labels, default="未分類")

# ====== 主畫面資訊 ======
st.title("202512 營收力 × 成長率 象限分析（互動）")
c1, c2, c3 = st.columns(3)
c1.metric("X 分界值", f"{x_cut:,.2f}")
c2.metric("Y 分界值", f"{y_cut:.4f}")  # 0~1 小數
c3.metric("資料筆數", f"{len(fdf):,}")

# ====== Plotly 圖 ======
fig = px.scatter(
    fdf,
    x="_x",
    y="_y",
    color="象限",
    text="品牌門市",
    hover_data={
        "品牌門市": True,
        "city": True,
        "district": True,
        "商圈名稱(KIWI)": True,
        x_col: True,
        y_col: True,
        "象限": True,
    },
    labels={"_x": x_col, "_y": y_col},
    title=f"象限散點圖（{cut_mode}分界）" + ("" if city_pick == "全部" else f"｜city={city_pick}")
)

fig.add_vline(x=x_cut, line_dash="dash", annotation_text=f"X分界: {x_cut:,.2f}", annotation_position="top")
fig.add_hline(y=y_cut, line_dash="dash", annotation_text=f"Y分界: {y_cut:.4f}", annotation_position="right")

# 標籤開關
if show_labels:
    fig.update_traces(mode="markers+text", textposition="top center")
else:
    fig.update_traces(mode="markers")

# ✅ y軸固定 0~1
fig.update_yaxes(
    range=[0, 1],
    tickmode="array",
    tickvals=[0, 0.25, 0.5, 0.75, 1],
    ticktext=["0%", "25%", "50%", "75%", "100%"],
)

# ✅ 關鍵：不要再鎖 scaleanchor，不然一定會被壓成線
# fig.update_yaxes(scaleanchor="x", scaleratio=1)  # <- 刪掉/不要用

# ✅ 用畫布 width/height 做正方形視覺
fig.update_layout(
    template="plotly_dark",
    hovermode="closest",
    legend_title_text="象限",
    height=900,
    width=900,
)

st.plotly_chart(fig, width=900)

# ======（可選）顯示象限統計表 ======
st.subheader("各象限筆數")
st.dataframe(
    fdf["象限"].value_counts().rename_axis("象限").reset_index(name="count"),
    width="stretch"
)
