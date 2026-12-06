"""臺北 YouBike 空站觀察：115-1 地理資訊系統運用程式的 App 範本。

執行方式：在終端機輸入 solara run app.py
"""

import asyncio
import html
from pathlib import Path

import ipyleaflet
import ipywidgets
import leafmap
import pandas as pd
import plotly.express as px
import solara
import tdx

DATA_PATH = Path(__file__).parent / "data" / "w3_youbike_long.csv"

# 讀檔放在元件外面：App 啟動時只讀一次，切換選項時不會重新讀檔。
# sno、act 指定為字串，避免被自動轉成整數（W3 的 read_json 陷阱，read_csv 也一樣）。

全部資料 = pd.read_csv(DATA_PATH, dtype={"sno": str, "act": str})
df = 全部資料[全部資料["act"] == "1"]  # 分析圖表只看營運中的站

行政區們 = sorted(df["sarea"].unique())
時段們 = sorted(df["時段"].unique())

級距順序 = ["0 輛", "1–3 輛", "4–6 輛", "7–10 輛", "11 輛以上"]
級距顏色 = {
    "0 輛": "#00224e",
    "1–3 輛": "#3b496c",
    "4–6 輛": "#707173",
    "7–10 輛": "#c3b369",
    "11 輛以上": "#fee838",
    "無資料": "#808080",
}
狀態樣式 = {
    "空車": {"顏色": "#0072B2", "文字": "空", "形狀": "border-radius: 50%;"},
    "滿站": {"顏色": "#E69F00", "文字": "滿", "形狀": "border-radius: 2px;"},
    "正常": {
        "顏色": "#009E73",
        "文字": "正",
        "形狀": "clip-path: polygon(50% 0, 100% 50%, 50% 100%, 0 50%);",
    },
    "暫停營運": {
        "顏色": "#D55E00",
        "文字": "停",
        "形狀": "clip-path: polygon(25% 0, 75% 0, 100% 50%, 75% 100%, 25% 100%, 0 50%);",
    },
}

# reactive：值改變時，用到它的元件會自動重新執行。
門檻 = solara.reactive(0)
行政區 = solara.reactive(行政區們[0])
時段 = solara.reactive(時段們[0])


def 可借車級距(車數):
    """依可借車數回傳地圖與圖表使用的顏色級距。"""
    if pd.isna(車數) or 車數 < 0:
        return "無資料"
    if 車數 == 0:
        return "0 輛"
    if 車數 <= 3:
        return "1–3 輛"
    if 車數 <= 6:
        return "4–6 輛"
    if 車數 <= 10:
        return "7–10 輛"
    return "11 輛以上"


def 指定行政區時段站點(資料, 行政區名稱, 時段值):
    """取得目前選定行政區與時段的站點，不套用空站門檻。"""
    站點 = 資料[
        (資料["sarea"] == 行政區名稱) & (資料["時段"] == 時段值)
    ].copy()
    站點["可借車級距"] = 站點["available_rent_bikes"].apply(可借車級距)
    站點["站點狀態"] = 站點.apply(判斷站點狀態, axis=1)
    return 站點


def 判斷站點狀態(站):
    """依營運代碼與可借、可還數量分類站點狀態。"""
    if 站["act"] != "1":
        return "暫停營運"
    if 站["available_rent_bikes"] == 0:
        return "空車"
    if 站["available_return_bikes"] == 0:
        return "滿站"
    return "正常"


def 建立狀態圖示(狀態):
    """建立同時以顏色、形狀與文字區分的站點圖示。"""
    樣式 = 狀態樣式[狀態]
    return (
        f'<div style="width:28px;height:28px;display:flex;align-items:center;'
        f'justify-content:center;background:{樣式["顏色"]};color:#ffffff;'
        f'border:2px solid #ffffff;box-shadow:0 1px 4px #333;'
        f'font-size:12px;font-weight:700;{樣式["形狀"]}">'
        f'{樣式["文字"]}</div>'
    )


def 建立站點地圖(站點):
    """建立以營運狀態呈現的互動式站點地圖。"""
    有座標站點 = 站點.dropna(subset=["latitude", "longitude"])
    if 有座標站點.empty:
        return None, len(站點)

    中心 = [
        有座標站點["latitude"].mean(),
        有座標站點["longitude"].mean(),
    ]
    地圖 = leafmap.Map(
        center=中心,
        zoom=13,
        height="440px",
        width="100%",
        basemap="OpenStreetMap",
    )
    地圖.layout.min_width = "0"
    地圖.layout.max_width = "100%"
    緯度界線 = [有座標站點["latitude"].min(), 有座標站點["latitude"].max()]
    經度界線 = [有座標站點["longitude"].min(), 有座標站點["longitude"].max()]
    if len(有座標站點) > 1 and (
        緯度界線[0] != 緯度界線[1] or 經度界線[0] != 經度界線[1]
    ):
        地圖.fit_bounds(
            [
                [緯度界線[0], 經度界線[0]],
                [緯度界線[1], 經度界線[1]],
            ]
        )
    elif len(有座標站點) == 1:
        地圖.zoom = 16

    for _, 站 in 有座標站點.iterrows():
        狀態 = 站["站點狀態"]
        可借數 = 站["available_rent_bikes"]
        可還數 = 站["available_return_bikes"]
        可借文字 = "資料缺漏" if pd.isna(可借數) else f"{int(可借數)} 輛"
        可還文字 = "資料缺漏" if pd.isna(可還數) else f"{int(可還數)} 個"
        站名 = html.escape(str(站["sna"]))
        popup = ipywidgets.HTML(
            value=(
                f"<b>站名：</b>{站名}<br><b>狀態：</b>{狀態}"
                f"<br><b>可借車數：</b>{可借文字}"
                f"<br><b>可還車位：</b>{可還文字}"
            )
        )
        地圖.add(
            ipyleaflet.Marker(
                location=(站["latitude"], 站["longitude"]),
                icon=ipyleaflet.DivIcon(
                    html=建立狀態圖示(狀態),
                    icon_size=(28, 28),
                    icon_anchor=(14, 14),
                    class_name="station-status-icon",
                ),
                title=str(站["sna"]),
                popup=popup,
            )
        )

    圖例項目 = "".join(
        "<div style='display:flex;align-items:center;gap:8px;'>"
        f"{建立狀態圖示(狀態)}<span>{狀態}</span></div>"
        for 狀態 in 狀態樣式
    )
    圖例HTML = ipywidgets.HTML(
        value=(
            "<div style='background:#ffffff;padding:8px 10px;border:1px solid #777;"
            "border-radius:4px;color:#222;font-size:13px;'>"
            "<strong>站點狀態</strong>"
            f"<div style='display:grid;gap:4px;margin-top:6px;'>{圖例項目}</div>"
            "</div>"
        )
    )
    地圖.add(ipyleaflet.WidgetControl(widget=圖例HTML, position="bottomright"))
    return 地圖, len(站點) - len(有座標站點)


def 行政區各時段摘要(資料, 行政區名稱, 門檻值):
    """計算指定行政區各時段的站數、空站比例與車輛總數。"""
    資料 = 資料[資料["sarea"] == 行政區名稱].copy()
    資料["空站"] = 資料["available_rent_bikes"] <= 門檻值
    表 = 資料.groupby("時段").agg(
        總站數=("sno", "nunique"),
        空站數=("空站", "sum"),
        可借車總數=("available_rent_bikes", "sum"),
        可還車總數=("available_return_bikes", "sum"),
    )
    表["空站比例"] = (表["空站數"] / 表["總站數"]).round(3)
    return 表.reset_index()[
        ["時段", "總站數", "空站數", "空站比例", "可借車總數", "可還車總數"]
    ]


def 各區指定時段摘要(資料, 時段值, 門檻值):
    """計算指定時段各行政區的空站比例與車輛數。"""
    資料 = 資料[資料["時段"] == 時段值].copy()
    資料["空站"] = 資料["available_rent_bikes"] <= 門檻值
    表 = 資料.groupby("sarea").agg(
        總站數=("sno", "nunique"),
        空站數=("空站", "sum"),
        可借車總數=("available_rent_bikes", "sum"),
        可還車總數=("available_return_bikes", "sum"),
    )
    表["空站比例"] = (表["空站數"] / 表["總站數"]).round(3)
    return 表.sort_values("空站比例").reset_index()[
        ["sarea", "總站數", "空站數", "空站比例", "可借車總數", "可還車總數"]
    ]


def 行政區空站明細(資料, 行政區名稱, 時段值, 門檻值):
    """列出指定行政區、時段中符合空站門檻的站點。"""
    明細 = 資料[
        (資料["sarea"] == 行政區名稱)
        & (資料["時段"] == 時段值)
        & (資料["available_rent_bikes"] <= 門檻值)
    ]
    明細 = 明細[
        ["時段", "sno", "sna", "ar", "available_rent_bikes", "available_return_bikes"]
    ].rename(
        columns={
            "sno": "站點代碼",
            "sna": "站名",
            "ar": "地址",
            "available_rent_bikes": "可借車數",
            "available_return_bikes": "可還車數",
        }
    )
    return 明細.sort_values(["時段", "可借車數", "站名"]).reset_index(drop=True)


def 建立直向資料卡片(資料):
    """將資料表的每一列轉成可在窄版閱讀的直向資訊卡。"""
    卡片們 = []
    for _, 列 in 資料.iterrows():
        欄位內容 = []
        for 欄位, 值 in 列.items():
            if pd.isna(值):
                顯示值 = "—"
            elif 欄位 == "空站比例":
                顯示值 = f"{float(值):.1%}"
            else:
                顯示值 = str(值)
            欄位內容.append(
                '<div class="responsive-card-field">'
                f'<span class="responsive-card-label">{html.escape(str(欄位))}</span>'
                f'<span class="responsive-card-value">{html.escape(顯示值)}</span>'
                "</div>"
            )
        卡片們.append(
            '<article class="responsive-card">'
            + "".join(欄位內容)
            + "</article>"
        )

    if not 卡片們:
        return '<p class="responsive-empty">目前沒有資料。</p>'
    return '<div class="responsive-card-list">' + "".join(卡片們) + "</div>"


@solara.component
def 響應式資料呈現(資料):
    with solara.Column(classes=["responsive-table-desktop"]):
        solara.DataFrame(資料)
    with solara.Column(classes=["responsive-record-cards"]):
        solara.HTML(tag="div", unsafe_innerHTML=建立直向資料卡片(資料))


def 建立摘要指標HTML(資料, 行政區名稱, 時段值, 門檻值):
    """依既有空站統計口徑建立選定行政區與時段的摘要指標。"""
    摘要表 = 行政區各時段摘要(資料, 行政區名稱, 門檻值)
    本時段摘要 = 摘要表[摘要表["時段"] == 時段值]
    if 本時段摘要.empty:
        空站數 = 0
        營運中站數 = 0
        空站比例 = "—"
    else:
        摘要 = 本時段摘要.iloc[0]
        空站數 = int(摘要["空站數"])
        營運中站數 = int(摘要["總站數"])
        空站比例 = (
            f"{空站數 / 營運中站數:.1%}" if 營運中站數 else "—"
        )

    指標 = [
        ("空站數", f"{空站數} 站"),
        ("空站比例", 空站比例),
        ("營運中站點（比例分母）", f"{營運中站數} 站"),
    ]
    指標HTML = "".join(
        "<div class='summary-metric'>"
        f"<div class='summary-metric-label'>{html.escape(標籤)}</div>"
        f"<div class='summary-metric-value'>{html.escape(數值)}</div>"
        "</div>"
        for 標籤, 數值 in 指標
    )
    return (
        "<section aria-label='本區本時段摘要'>"
        "<h3>本區本時段摘要</h3>"
        f"<div class='summary-metrics'>{指標HTML}</div>"
        "<p class='summary-definition'>"
        f"空站定義：可借車數 ≤ {門檻值} 輛。空站比例 = 空站數 ÷ 營運中站點數；"
        "分母為本行政區、該時段的營運中站點總數，以不重複站點代碼計算。"
        "</p></section>"
    )


@solara.component
def Page():
    solara.Title("YouBike 空站觀察")
    solara.Style(
        """
        .responsive-page,
        .responsive-page * {
            box-sizing: border-box;
        }
        .responsive-page {
            width: 100%;
            max-width: 100%;
            min-width: 0;
            overflow-x: clip;
        }
        .responsive-page .v-row,
        .responsive-page .v-col,
        .responsive-page .plotly-graph-div,
        .responsive-page .js-plotly-plot,
        .responsive-page .plot-container,
        .responsive-page .svg-container,
        .responsive-page .responsive-visual {
            max-width: 100%;
            min-width: 0;
        }
        .responsive-page .plotly-graph-div,
        .responsive-page .js-plotly-plot,
        .responsive-page .plot-container,
        .responsive-page .svg-container,
        .responsive-page .leaflet-container {
            width: 100% !important;
        }
        .responsive-page .responsive-visual {
            width: 100%;
            overflow: hidden;
        }
        .responsive-page .responsive-visual > .v-row,
        .responsive-page .responsive-visual > .v-col {
            min-width: 0;
            max-width: 100%;
        }
        .responsive-page {
            overflow-wrap: anywhere;
        }
        .responsive-page .responsive-time-selector {
            display: flex;
            flex-wrap: wrap;
            width: 100%;
            max-width: 100%;
        }
        .responsive-page .responsive-time-selector .v-btn {
            min-width: 0;
            white-space: normal;
        }
        .responsive-page .responsive-record-cards {
            display: none !important;
        }
        .responsive-card-list {
            display: grid;
            gap: 12px;
            width: 100%;
            min-width: 0;
        }
        .responsive-card {
            min-width: 0;
            padding: 12px;
            border: 1px solid #d7dce2;
            border-radius: 8px;
            background: #ffffff;
        }
        .responsive-card-field {
            display: grid;
            grid-template-columns: minmax(6.5em, 36%) minmax(0, 1fr);
            gap: 8px;
            padding: 4px 0;
        }
        .responsive-card-label {
            font-weight: 600;
        }
        .responsive-card-label,
        .responsive-card-value {
            min-width: 0;
            overflow-wrap: anywhere;
        }
        .responsive-empty {
            margin: 0;
        }
        .summary-metrics {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 10px;
            margin: 12px 0 8px;
        }
        .summary-metric {
            padding: 10px 12px;
            border: 1px solid #d7dce2;
            border-radius: 4px;
            background: #ffffff;
        }
        .summary-metric-label {
            font-size: 0.9rem;
            font-weight: 600;
        }
        .summary-metric-value {
            margin-top: 4px;
            font-size: 1.3rem;
            font-weight: 700;
            line-height: 1.2;
        }
        .summary-definition {
            margin: 8px 0 16px;
            line-height: 1.5;
        }
        @media (max-width: 959px) {
            .responsive-page .responsive-table-desktop {
                display: none !important;
            }
            .responsive-page .responsive-record-cards {
                display: block !important;
                width: 100%;
                min-width: 0;
            }
            .responsive-page .leaflet-container {
                max-width: 100%;
            }
            .responsive-page .responsive-visual {
                margin-left: 0;
                margin-right: 0;
            }
        }
        """
    )
    with solara.Column(classes=["responsive-page"]):
        solara.Markdown("# 臺北 YouBike 各行政區各時段空站比例與車輛數")

        with solara.ColumnsResponsive(12, medium=6):
            with solara.Column():
                solara.SliderInt("空站門檻：可借車 ≤", value=門檻, min=0, max=5)
            with solara.Column():
                solara.Select(label="選擇行政區", value=行政區, values=行政區們)
        solara.ToggleButtonsSingle(
            value=時段,
            values=時段們,
            classes=["responsive-time-selector"],
        )

        站點 = 指定行政區時段站點(df, 行政區.value, 時段.value)
        solara.HTML(
            tag="div",
            unsafe_innerHTML=建立摘要指標HTML(
                df, 行政區.value, 時段.value, 門檻.value
            ),
        )
        地圖站點 = 指定行政區時段站點(全部資料, 行政區.value, 時段.value)
        地圖, 無座標站數 = 建立站點地圖(地圖站點)
        solara.Markdown(f"## {行政區.value}・{時段.value}站點分布")
        with solara.ColumnsResponsive(12, medium=6):
            with solara.Column(classes=["responsive-visual"]):
                if 地圖 is None:
                    solara.Markdown("目前選擇的時段沒有可繪製座標的站點。")
                else:
                    solara.display(地圖)
                    if 無座標站數:
                        solara.Markdown(
                            f"有 {無座標站數} 個站點因缺少座標，未顯示於地圖。"
                        )
                solara.Markdown(
                    "地圖底圖來源：[OpenStreetMap 貢獻者]"
                    "(https://www.openstreetmap.org/copyright)。"
                )
            with solara.Column(classes=["responsive-visual"]):
                站點級距表 = (
                    站點["可借車級距"]
                    .value_counts()
                    .reindex(
                        級距順序
                        + (
                            ["無資料"]
                            if "無資料" in 站點["可借車級距"].values
                            else []
                        ),
                        fill_value=0,
                    )
                    .rename_axis("可借車數級距")
                    .reset_index(name="站點數")
                )
                站點圖 = px.bar(
                    站點級距表,
                    x="可借車數級距",
                    y="站點數",
                    color="可借車數級距",
                    category_orders={
                        "可借車數級距": 站點級距表["可借車數級距"].tolist()
                    },
                    color_discrete_map=級距顏色,
                    title=f"{行政區.value}・{時段.value}各級距站點數",
                    labels={"可借車數級距": "可借車數", "站點數": "站點數"},
                )
                站點圖.update_layout(
                    showlegend=False,
                    xaxis={
                        "categoryorder": "array",
                        "categoryarray": 站點級距表["可借車數級距"].tolist(),
                    },
                    margin={"l": 20, "r": 20, "t": 60, "b": 20},
                    autosize=True,
                    width=None,
                )
                solara.FigurePlotly(站點圖)

        各區表 = 各區指定時段摘要(df, 時段.value, 門檻.value)
        各區顯示表 = 各區表.assign(
            選定狀態=各區表["sarea"].apply(
                lambda 名稱: "目前選定行政區" if 名稱 == 行政區.value else "其他行政區"
            )
        )

        圖 = px.bar(
            各區顯示表,
            x="空站比例",
            y="sarea",
            orientation="h",
            color="選定狀態",
            color_discrete_map={
                "目前選定行政區": "#e76f51",
                "其他行政區": "#90a4ae",
            },
            title=f"{時段.value}各行政區空站比例（可借車 ≤ {門檻.value} 算空站）",
            labels={"sarea": "行政區", "空站比例": "空站比例"},
            hover_data=["總站數", "空站數", "可借車總數", "可還車總數"],
        )
        圖.update_layout(
            xaxis_tickformat=".0%",
            yaxis={"categoryorder": "total ascending"},
            autosize=True,
            width=None,
        )
        表 = 行政區各時段摘要(df, 行政區.value, 門檻.value)
        行政區顯示表 = 表.assign(
            選定狀態=表["時段"].apply(
                lambda 名稱: "目前選定時段" if 名稱 == 時段.value else "其他時段"
            )
        )

        行政區圖 = px.bar(
            行政區顯示表,
            x="空站比例",
            y="時段",
            orientation="h",
            color="選定狀態",
            color_discrete_map={
                "目前選定時段": "#e76f51",
                "其他時段": "#90a4ae",
            },
            title=(
                f"{行政區.value}各時段空站比例"
                f"（選定時段：{時段.value}，可借車 ≤ {門檻.value} 算空站）"
            ),
            labels={"時段": "時段", "空站比例": "空站比例"},
            hover_data=["總站數", "空站數", "可借車總數", "可還車總數"],
        )
        行政區圖.update_layout(
            xaxis_tickformat=".0%",
            yaxis={
                "categoryorder": "array",
                "categoryarray": list(reversed(表["時段"].tolist())),
            },
            autosize=True,
            width=None,
        )
        with solara.ColumnsResponsive(12, medium=6):
            with solara.Column(classes=["responsive-visual"]):
                solara.FigurePlotly(圖)
                響應式資料呈現(各區顯示表)
            with solara.Column(classes=["responsive-visual"]):
                solara.Markdown(f"## {行政區.value}各時段摘要")
                solara.FigurePlotly(行政區圖)
                響應式資料呈現(行政區顯示表)

        solara.Markdown("### 目前選定時段的營運站點")
        站點明細 = 站點[["sno", "sna", "available_rent_bikes"]].rename(
            columns={
                "sno": "站點代碼",
                "sna": "站名",
                "available_rent_bikes": "可借車數",
            }
        )
        站點明細 = 站點明細.sort_values(["可借車數", "站名"])
        響應式資料呈現(站點明細)

        solara.Markdown(f"### {行政區.value}空站站點明細")
        solara.Markdown(
            f"以下列出 {時段.value} 可借車數 ≤ {門檻.value} 的營運中站點。"
        )
        明細 = 行政區空站明細(df, 行政區.value, 時段.value, 門檻.value)
        if 明細.empty:
            solara.Markdown("目前門檻下沒有符合條件的空站。")
        else:
            響應式資料呈現(明細)

        solara.Markdown(
            "資料來源：臺北市 YouBike 2.0 即時資料（臺北市資料大平臺），"
            "依政府資料開放授權條款第 1 版使用。"
        )
        快照時間們 = sorted(站點["snapshot_time"].dropna().astype(str).unique())
        solara.Markdown(
            f"資料時間（目前選定時段快照）：{'、'.join(快照時間們) or '無資料'}。"
        )


def 時間顯示(時間):
    """將 TDX 資料時間轉成台北時間文字。"""
    if 時間 is None or pd.isna(時間):
        return "無資料"
    時間 = pd.Timestamp(時間)
    if 時間.tzinfo is None:
        時間 = 時間.tz_localize(tdx.TW)
    else:
        時間 = 時間.tz_convert(tdx.TW)
    return 時間.strftime("%Y-%m-%d %H:%M:%S（UTC%z，台北時間）")


def 數量顯示(數量, 單位):
    if pd.isna(數量):
        return "資料缺漏"
    return f"{int(數量)} {單位}"


def 建立桃園站點地圖(站點):
    """建立桃園站點狀態地圖及色盲友善圖例。"""
    有座標站點 = 站點.dropna(subset=["緯度", "經度"])
    if 有座標站點.empty:
        return None

    地圖 = leafmap.Map(
        center=[有座標站點["緯度"].mean(), 有座標站點["經度"].mean()],
        zoom=11,
        height="520px",
        width="100%",
        basemap="OpenStreetMap",
    )
    地圖.layout.min_width = "0"
    地圖.layout.max_width = "100%"
    緯度界線 = [有座標站點["緯度"].min(), 有座標站點["緯度"].max()]
    經度界線 = [有座標站點["經度"].min(), 有座標站點["經度"].max()]
    if len(有座標站點) > 1:
        地圖.fit_bounds(
            [[緯度界線[0], 經度界線[0]], [緯度界線[1], 經度界線[1]]]
        )
    else:
        地圖.zoom = 15

    for _, 站 in 有座標站點.iterrows():
        狀態 = 站["狀態"]
        站名 = html.escape(str(站["站名"]))
        站點代碼 = html.escape(str(站.get("站點代碼") or "資料缺漏"))
        popup = ipywidgets.HTML(
            value=(
                f"<b>站點代碼：</b>{站點代碼}<br><b>站名：</b>{站名}"
                f"<br><b>狀態：</b>{狀態}"
                f"<br><b>可借車：</b>{數量顯示(站['可借車'], '輛')}"
                f"<br><b>可還空位：</b>{數量顯示(站['可還空位'], '格')}"
                f"<br><b>車柱容量：</b>{數量顯示(站['車柱數'], '格')}"
                f"<br><b>該站 UpdateTime：</b>{時間顯示(站['UpdateTime'])}"
            )
        )
        地圖.add(
            ipyleaflet.Marker(
                location=(站["緯度"], 站["經度"]),
                icon=ipyleaflet.DivIcon(
                    html=建立狀態圖示(狀態),
                    icon_size=(28, 28),
                    icon_anchor=(14, 14),
                    class_name="station-status-icon",
                ),
                title=str(站["站名"]),
                popup=popup,
            )
        )

    圖例項目 = "".join(
        "<div style='display:flex;align-items:center;gap:8px;'>"
        f"{建立狀態圖示(狀態)}<span>{狀態}</span></div>"
        for 狀態 in 狀態樣式
    )
    圖例 = ipywidgets.HTML(
        value=(
            "<div style='background:#ffffff;padding:8px 10px;border:1px solid #777;"
            "border-radius:4px;color:#222;font-size:13px;'>"
            "<strong>站點狀態</strong>"
            f"<div style='display:grid;gap:4px;margin-top:6px;'>{圖例項目}</div>"
            "</div>"
        )
    )
    地圖.add(ipyleaflet.WidgetControl(widget=圖例, position="bottomright"))
    return 地圖


@solara.component
def Page():
    solara.Title("桃園市 YouBike 2.0 即時站點狀況")
    solara.Style(
        """
        .taoyuan-page, .taoyuan-page * { box-sizing: border-box; }
        .taoyuan-page { width: 100%; max-width: 100%; min-width: 0; }
        .taoyuan-page .leaflet-container,
        .taoyuan-page .plotly-graph-div,
        .taoyuan-page .js-plotly-plot { width: 100% !important; max-width: 100%; }
        .taoyuan-metric {
            min-width: 0;
            padding: 10px 12px;
            border: 1px solid #d7dce2;
            border-radius: 4px;
            background: #ffffff;
        }
        .taoyuan-metric-value { font-size: 1.35rem; font-weight: 700; }
        html, body, .v-application {
            max-width: 100%;
            overflow-x: clip;
        }
        .taoyuan-page {
            width: 100%;
            max-width: 100%;
            min-width: 0;
            overflow-wrap: anywhere;
        }
        @media (max-width: 600px) {
            .v-main__wrap,
            .v-content__wrap,
            .v-container,
            .v-row,
            .v-col {
                min-width: 0;
                max-width: 100%;
            }
            .v-main__wrap,
            .v-content__wrap,
            .v-container {
                width: 100%;
                padding-left: 8px;
                padding-right: 8px;
                overflow-x: clip;
            }
            .v-row {
                margin-left: 0;
                margin-right: 0;
            }
            .v-col {
                padding: 4px;
            }
            .taoyuan-metric {
                flex: 0 0 50%;
                max-width: 50%;
                margin: 4px 0;
                padding: 8px;
            }
            .taoyuan-metric-value {
                font-size: 1.15rem;
            }
            .taoyuan-chart {
                flex: 0 0 100%;
                max-width: 100%;
            }
            .taoyuan-page h1,
            h1 {
                font-size: 1.45rem;
                line-height: 1.35;
                overflow-wrap: anywhere;
            }
            .taoyuan-page h2,
            h2 {
                font-size: 1.25rem;
                line-height: 1.35;
            }
            .leaflet-container {
                height: 390px !important;
            }
            .leaflet-control {
                max-width: calc(100% - 16px);
            }
            .plotly-graph-div,
            .js-plotly-plot,
            .plot-container,
            .svg-container {
                width: 100% !important;
                max-width: 100% !important;
                min-width: 0 !important;
            }
        }
        """
    )

    頁面脈動 = solara.use_reactive(0)
    顯示資料時間彈窗 = solara.use_reactive(True)

    def 啟動頁面定時檢查():
        async def 單次檢查():
            await asyncio.sleep(60)
            頁面脈動.value += 1

        工作 = asyncio.get_running_loop().create_task(單次檢查())
        return 工作.cancel

    solara.use_effect(啟動頁面定時檢查, [頁面脈動.value])
    _ = 頁面脈動.value

    資料包 = tdx.取得即時資料("Taoyuan")
    站點 = 資料包["表"]
    資料時間 = 時間顯示(資料包["資料時間"])
    下次更新 = 時間顯示(資料包["下次更新"])
    抓取時間 = 資料包["抓取時間"]
    if not tdx.即時模式:
        資料來源狀態 = "目前使用桃園本機快照，不會呼叫 TDX。"
    elif 資料包["錯誤"] and 抓取時間 is None:
        資料來源狀態 = "即時更新失敗，目前顯示桃園本機快照。"
    elif 資料包["錯誤"]:
        資料來源狀態 = "即時更新失敗，目前顯示上一次成功取得的 TDX 資料。"
    elif 抓取時間 is None:
        資料來源狀態 = "目前尚無成功的即時更新，畫面顯示桃園本機快照。"
    else:
        資料來源狀態 = "目前顯示 TDX 即時資料。"

    資料時間內容 = (
        f"{資料來源狀態}\n\n"
        f"資料時間（TDX UpdateTime）：{資料時間}\n\n"
        f"下次更新時間：{下次更新 if tdx.即時模式 else '未排定（快照模式）'}"
    )
    if 資料包["錯誤"]:
        資料時間內容 += f"\n\n更新失敗原因：{資料包['錯誤']}"

    def 開啟資料時間彈窗():
        顯示資料時間彈窗.value = True

    def 關閉資料時間彈窗():
        顯示資料時間彈窗.value = False

    solara.Button(label="查看資料時間", on_click=開啟資料時間彈窗)
    solara.lab.ConfirmationDialog(
        open=顯示資料時間彈窗,
        title="目前資料來源與時間",
        ok="知道了",
        cancel="關閉",
        on_ok=關閉資料時間彈窗,
        on_cancel=關閉資料時間彈窗,
        children=[solara.Markdown(資料時間內容)],
        max_width=460,
    )

    狀態順序 = ["空車", "滿站", "正常", "暫停營運"]
    狀態顏色 = {狀態: 狀態樣式[狀態]["顏色"] for 狀態 in 狀態順序}
    營運站點 = 站點[站點["狀態"] != "暫停營運"]
    空車站數 = int((站點["狀態"] == "空車").sum())
    滿站站數 = int((站點["狀態"] == "滿站").sum())
    營運站數 = len(營運站點)
    空車比例 = f"{空車站數 / 營運站數:.1%}" if 營運站數 else "—"

    solara.Markdown("# 桃園市 YouBike 2.0 即時站點狀況")
    with solara.ColumnsResponsive(12, medium=3):
        for 標籤, 數值 in [
            ("站點總數", f"{len(站點)} 站"),
            ("空車站數", f"{空車站數} 站"),
            ("空車比例", 空車比例),
            ("滿站數", f"{滿站站數} 站"),
        ]:
            with solara.Column(classes=["taoyuan-metric"]):
                solara.Markdown(f"**{標籤}**")
                solara.Markdown(f"<div class='taoyuan-metric-value'>{數值}</div>")
    if tdx.即時模式:
        solara.Markdown(
            f"**資料時間（TDX UpdateTime）：** {資料時間}  \n"
            f"**下次更新時間：** {下次更新}"
        )
        if 抓取時間 is None:
            solara.Markdown("目前尚無成功的即時更新，畫面暫以快照資料呈現。")
    else:
        solara.Markdown(
            f"**資料時間（快照內 TDX UpdateTime）：** {資料時間}  \n"
            "**下次更新時間：** 未排定（目前使用快照，不會自動呼叫 TDX）"
        )
    solara.Markdown(
        f"即時模式排程：台北時間 {tdx.更新時段文字()}，每 10 分鐘更新一次。"
    )
    if 資料包["錯誤"]:
        solara.Markdown(f"**更新狀態：** {html.escape(資料包['錯誤'])}")
    if 資料包["沒有座標"]:
        solara.Markdown(f"有 {資料包['沒有座標']} 個站點資料缺少座標，未顯示於地圖。")

    solara.Markdown("## 桃園市站點分布")
    地圖 = solara.use_memo(
        lambda: 建立桃園站點地圖(站點),
        dependencies=[抓取時間, 資料時間, len(站點)],
    )
    if 地圖 is None:
        solara.Markdown("目前沒有包含座標的站點資料。")
    else:
        solara.display(地圖)
    solara.Markdown(
        "底圖來源：[OpenStreetMap 貢獻者]"
        "(https://www.openstreetmap.org/copyright)。"
    )

    狀態計數 = 站點["狀態"].value_counts().reindex(狀態順序, fill_value=0)
    狀態圖 = px.bar(
        x=狀態計數.values,
        y=狀態計數.index,
        orientation="h",
        color=狀態計數.index,
        color_discrete_map=狀態顏色,
        labels={"x": "站點數", "y": "站點狀態", "color": "站點狀態"},
        title="各站點狀態數量",
    )
    狀態圖.update_layout(
        showlegend=False,
        autosize=True,
        width=None,
        yaxis={"categoryorder": "array", "categoryarray": 狀態順序[::-1]},
        margin={"l": 82, "r": 16, "t": 55, "b": 32},
    )

    可借排序 = 站點.dropna(subset=["可借車"]).nlargest(15, "可借車")
    可借排序["圖表站名"] = 可借排序["站名"].astype(str).apply(
        lambda 站名: 站名 if len(站名) <= 8 else f"{站名[:8]}…"
    )
    可借圖 = px.bar(
        可借排序.sort_values("可借車"),
        x="可借車",
        y="圖表站名",
        orientation="h",
        hover_name="站名",
        labels={"可借車": "可借車數（輛）", "圖表站名": "站點"},
        title="目前可借車數最多的 15 個站點",
    )
    可借圖.update_layout(
        autosize=True,
        width=None,
        yaxis={"categoryorder": "total ascending"},
        margin={"l": 78, "r": 16, "t": 55, "b": 32},
    )
    with solara.ColumnsResponsive(12, medium=6):
        with solara.Column(classes=["taoyuan-chart"]):
            solara.FigurePlotly(狀態圖)
        with solara.Column(classes=["taoyuan-chart"]):
            solara.FigurePlotly(可借圖)

    其他營運站數 = max(營運站數 - 空車站數, 0)
    空車比例數值 = 空車站數 / 營運站數 if 營運站數 else 0
    其他營運比例 = 其他營運站數 / 營運站數 if 營運站數 else 0
    空車比例資料 = pd.DataFrame(
        {
            "站點類型": ["空車站", "其他營運站"],
            "比例": [空車比例數值, 其他營運比例],
            "站點數": [空車站數, 其他營運站數],
            "統計範圍": ["營運站點"] * 2,
        }
    )
    空車比例圖 = px.bar(
        空車比例資料,
        x="比例",
        y="統計範圍",
        color="站點類型",
        custom_data=["站點數"],
        color_discrete_map={"空車站": "#0072B2", "其他營運站": "#D6DEE5"},
        labels={"比例": "營運站點比例", "統計範圍": "", "站點類型": "站點類型"},
        title="空車站比例",
    )
    空車比例圖.update_traces(
        hovertemplate=(
            "<b>%{fullData.name}</b><br>"
            "占營運站點：%{x:.1%}<br>"
            "站點數：%{customdata[0]} 站<extra></extra>"
        )
    )
    空車比例圖.update_layout(
        barmode="stack",
        autosize=True,
        width=None,
        height=190,
        xaxis={"range": [0, 1], "tickformat": ".0%", "title": "營運站點比例"},
        yaxis={"showticklabels": False, "title": ""},
        legend={"orientation": "h", "y": -0.3},
        margin={"l": 12, "r": 16, "t": 55, "b": 48},
    )
    solara.Markdown("## 空車站比例")
    if 營運站數:
        solara.Markdown(
            f"空車站數 {空車站數} ÷ 營運站數 {營運站數} = {空車比例}。"
            "分母為本次桃園資料中 `ServiceStatus = 1` 的站點數；暫停營運站不納入。"
        )
    else:
        solara.Markdown("目前沒有營運中的站點，無法計算空車比例。")
    solara.FigurePlotly(空車比例圖)

    solara.Markdown(
        "資料來源：交通部 TDX 運輸資料流通服務平台，YouBike 2.0 桃園市站點與即時資料；"
        "站點狀態及可借、可還數量取自 TDX。"
    )
    solara.Markdown(
        "---\n"
        f"**本次資料 API 呼叫次數：** {資料包['呼叫次數']} 次"
        "（本伺服器啟動後累計、全站共用；包含 Station／Availability 重試，不含 Token 驗證請求。）"
    )
