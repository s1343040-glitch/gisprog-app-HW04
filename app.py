"""臺北 YouBike 空站觀察：115-1 地理資訊系統運用程式的 App 範本。

執行方式：在終端機輸入 solara run app.py
"""

import html
from pathlib import Path

import ipyleaflet
import ipywidgets
import leafmap
import pandas as pd
import plotly.express as px
import solara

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
