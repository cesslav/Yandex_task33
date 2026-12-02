from __future__ import annotations

import streamlit as st
import pandas as pd

from data_loader import load_data
from metrics import overview_metrics, category_table
from charts import bar, split_donut, benchmark_chart, status_donut, BLUE, TEAL, AMBER

st.set_page_config(page_title="Аналитика сбора данных · Кейс 03", page_icon="📊", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
:root { --accent:#69A7E8; --muted:#AAB7C7; }
.block-container {max-width:1540px; padding-top:1.35rem; padding-bottom:2.6rem;}
[data-testid="stAppViewContainer"] {background:#0E1117;}
[data-testid="stSidebar"] {background:#171C26; border-right:1px solid #293344;}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {color:#D8E0EA;}
h1 {letter-spacing:-.035em; font-weight:750 !important;}
h2, h3 {letter-spacing:-.02em;}
.hero {padding:1.25rem 1.45rem; border:1px solid #29394D; border-radius:18px;
       background:linear-gradient(115deg,#17283B 0%,#182333 58%,#1C2D38 100%); margin:.4rem 0 1.2rem 0;}
.hero-kicker {font-size:.76rem; letter-spacing:.12em; text-transform:uppercase; color:#9BB9D9; font-weight:700;}
.hero-title {font-size:1.65rem; font-weight:750; color:#F5F8FC; margin:.3rem 0 .25rem 0;}
.hero-sub {font-size:.94rem; color:#B8C6D6;}
.kpi {background:linear-gradient(145deg,#1A2635,#182230); border:1px solid #2B3A4D; border-radius:15px;
      padding:1rem 1.1rem; min-height:112px; box-shadow:0 5px 18px rgba(0,0,0,.12);}
.kpi-label {font-size:.82rem; color:#B7C5D5; margin-bottom:.45rem;}
.kpi-value {font-size:2rem; line-height:1.15; font-weight:760; letter-spacing:-.035em; color:#F7FAFF;}
.kpi-foot {font-size:.73rem; color:#91A3B8; margin-top:.35rem;}
.section-intro {color:#AAB7C7; margin-top:-.35rem; margin-bottom:.8rem; font-size:.91rem;}
.note {background:#17283A; border:1px solid #2C4B69; border-left:4px solid #69A7E8; padding:.9rem 1rem;
       border-radius:10px; color:#D9E8F8; margin:.75rem 0 1rem 0;}
.warning {background:#302719; border:1px solid #6B512B; border-left:4px solid #F2B866; padding:.85rem 1rem;
          border-radius:10px; color:#F6E7C9; margin:.65rem 0;}
.good {background:#172D2A; border:1px solid #28584E; border-left:4px solid #45B69C; padding:.85rem 1rem;
       border-radius:10px; color:#D4F2E9; margin:.65rem 0;}
div[data-testid="stMetric"] {background:#1A2635; border:1px solid #2B3A4D; padding:1rem 1.1rem; border-radius:14px;}
[data-testid="stMetricLabel"] {color:#B7C5D5 !important;}
[data-testid="stMetricValue"] {color:#F7FAFF !important;}
[data-testid="stMetricDelta"] {color:#91A3B8 !important;}
[data-testid="stTabs"] button {font-weight:650;}
[data-testid="stDataFrame"] {border:1px solid #293344; border-radius:10px; overflow:hidden;}
div[data-testid="stExpander"] {border:1px solid #293344; border-radius:12px;}
.stDownloadButton button {border-radius:9px;}
footer {visibility:hidden;}
</style>
""", unsafe_allow_html=True)


def fmt(value: int) -> str:
    return f"{int(value):,}".replace(",", " ")


def kpi(label: str, value: str, foot: str, accent: str = BLUE):
    st.markdown(f'''<div class="kpi"><div class="kpi-label">{label}</div>
    <div class="kpi-value" style="color:{accent}">{value}</div><div class="kpi-foot">{foot}</div></div>''', unsafe_allow_html=True)


def display_category(value: str) -> str:
    if value == "подвеска и ходовая":
        return "Подвеска и ходовая часть"
    if value == "ТО и расходники":
        return value
    return str(value).capitalize()


st.markdown('''<div class="hero"><div class="hero-kicker">Кейс 03 · аналитика данных</div>
<div class="hero-title">Сбор и первичное описание корпуса</div>
<div class="hero-sub">Обслуживание и ремонт легковых автомобилей · данные на 30 ноября 2026 года</div></div>''', unsafe_allow_html=True)

try:
    data = load_data()
except Exception as exc:
    st.error(f"Не удалось загрузить данные проекта: {exc}")
    st.stop()

records, sources = data["records"], data["sources"]
benchmark, fetch_times, errors = data["benchmark"], data["fetch_times"], data["errors"]
if records.empty:
    st.error("Не найден data/raw_services.jsonl. Запустите приложение из корневой папки проекта.")
    st.stop()

m = overview_metrics(records, sources, errors)

with st.sidebar:
    st.markdown("## Настройки просмотра")
    st.caption("Фильтры меняют статистику корпуса и таблицы. Экспериментальные замеры показаны отдельно.")
    category_options = sorted(records["category"].dropna().unique().tolist())
    selected_categories = st.multiselect("Категории", category_options, default=[], placeholder="Все категории")
    city_options = sorted(records["city"].dropna().unique().tolist())
    selected_cities = st.multiselect("Города", city_options, default=[], placeholder="Все города")
    split_label = st.radio("Часть корпуса", ["Весь корпус", "Исследовательская", "Контрольная"], index=0)
    st.divider()
    st.markdown("**Текущий срез**")
    st.caption(f"{fmt(m['records'])} записей · {m['source_pages']} страниц-источников · {m['companies']} компаний")
    st.caption("Пустой фильтр означает, что включены все значения.")

filtered = records.copy()
if selected_categories:
    filtered = filtered[filtered["category"].isin(selected_categories)]
if selected_cities:
    filtered = filtered[filtered["city"].isin(selected_cities)]
if split_label == "Исследовательская":
    filtered = filtered[filtered["split"] == "research"]
elif split_label == "Контрольная":
    filtered = filtered[filtered["split"] == "control"]

st.markdown("### Текущий охват корпуса")
st.markdown("<div class='section-intro'>Показатели ниже учитывают выбранные фильтры. Это метрики сбора данных, а не качества алгоритма объединения.</div>", unsafe_allow_html=True)
cols = st.columns(5)
with cols[0]: kpi("Записи", fmt(len(filtered)), "строки прайсов", BLUE)
with cols[1]: kpi("Компании", fmt(filtered["company"].nunique()), "уникальные компании", TEAL)
with cols[2]: kpi("Страницы-источники", fmt(filtered["source_id"].nunique()), "с извлечёнными записями", BLUE)
with cols[3]: kpi("Города", fmt(filtered["city"].nunique()), "география корпуса", TEAL)
with cols[4]: kpi("Разных названий", fmt(filtered["raw_name"].fillna("").astype(str).str.strip().replace("", pd.NA).nunique()), "точное совпадение исходной строки", AMBER)

st.markdown("<div class='note'><b>Границы текущего этапа.</b> Сейчас анализируются найденные источники, извлечённые строки прайсов и производительность сбора. Нормализация, группировка услуг, Jaccard, Precision/Recall и качество поиска ещё не измеряются.</div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Обзор", "Структура корпуса", "Производительность", "Источники и ошибки", "Методика и ограничения"])

with tab1:
    left, right = st.columns([1.25, 1])
    with left:
        cat = filtered.groupby("category").size().sort_values(ascending=True).rename("records").reset_index()
        cat["category_label"] = cat["category"].map(display_category)
        st.plotly_chart(bar(cat, "records", "category_label", "Количество записей по категориям", True, height=490), use_container_width=True)
    with right:
        st.plotly_chart(split_donut(m["research"], m["control"]), use_container_width=True)
        st.markdown("#### Разбиение по компаниям")
        split_companies = pd.DataFrame({"Часть": ["Исследовательская", "Контрольная"],
                                        "Компаний": [m["research_companies"], m["control_companies"]]})
        st.dataframe(split_companies, use_container_width=True, hide_index=True)
    st.markdown("#### Ключевые наблюдения")
    exact_unique = m["exact_unique_names"]
    st.write(f"- В полном корпусе **{fmt(m['records'])} записей** от **{m['companies']} компаний** из **{m['cities']} городов**.")
    st.write(f"- По точному сравнению исходных строк после удаления внешних пробелов получено **{fmt(exact_unique)} уникальных названий**.")
    st.write(f"- Исследовательская часть: **{fmt(m['research'])} ({m['research']/max(m['records'],1):.1%})**; контрольная: **{fmt(m['control'])} ({m['control']/max(m['records'],1):.1%})**.")
    st.write(f"- В контрольной части отмечена **{fmt(m['duplicate_control'])} записей** с точным названием, встречающимся в research.")

with tab2:
    a, b = st.columns(2)
    with a:
        city = filtered.groupby("city").size().sort_values(ascending=False).rename("records").reset_index()
        st.plotly_chart(bar(city, "records", "city", "Распределение записей по городам", True, color=TEAL, height=440), use_container_width=True)
    with b:
        company = filtered.groupby("company").size().sort_values(ascending=False).head(15).rename("records").reset_index()
        st.plotly_chart(bar(company, "records", "company", "15 компаний с наибольшим числом записей", True, height=440), use_container_width=True)
    st.markdown("#### Категории услуг")
    ct = category_table(filtered)
    ct["category"] = ct["category"].map(display_category)
    ct = ct.rename(columns={"category": "Категория", "records": "Записей", "unique_names": "Уникальных исходных названий"})
    st.dataframe(ct, use_container_width=True, hide_index=True)
    with st.expander("Посмотреть исходные записи"):
        cols = [c for c in ["company", "city", "category", "raw_name", "raw_note", "raw_price", "split", "url"] if c in filtered]
        view = filtered[cols].copy()
        view = view.rename(columns={"company":"Компания", "city":"Город", "category":"Категория", "raw_name":"Исходное название", "raw_note":"Пояснение", "raw_price":"Цена из источника", "split":"Выборка", "url":"URL источника"})
        if "Категория" in view:
            view["Категория"] = view["Категория"].map(display_category)
        st.dataframe(view, use_container_width=True, hide_index=True, height=390)
    st.download_button("Скачать отфильтрованные записи (CSV)", filtered.to_csv(index=False).encode("utf-8-sig"),
                       file_name="filtered_services.csv", mime="text/csv")

with tab3:
    st.markdown("#### Масштабирование извлечения")
    st.markdown("<div class='section-intro'>Замеры по накопительному объёму источников. Это время извлечения и обработки полученных страниц в эксперименте, а не время работы алгоритма поиска похожих услуг.</div>", unsafe_allow_html=True)
    if not benchmark.empty:
        a, b = st.columns(2)
        with a:
            st.plotly_chart(benchmark_chart(benchmark, "seconds", "Время обработки", "Секунды"), use_container_width=True)
        with b:
            st.plotly_chart(benchmark_chart(benchmark, "peak_memory_mb", "Пиковая память", "МБ"), use_container_width=True)
        st.plotly_chart(benchmark_chart(benchmark, "records_per_second", "Пропускная способность", "Записей в секунду"), use_container_width=True)
        bench_view = benchmark.rename(columns={"sources":"Источников", "html_kb":"HTML, КБ", "records":"Извлечено записей", "seconds":"Время, с", "records_per_second":"Записей/с", "peak_memory_mb":"Пиковая память, МБ"})
        st.dataframe(bench_view, use_container_width=True, hide_index=True)
    else:
        st.warning("Файл bench/results.csv не найден или не содержит измерений.")
    st.markdown("#### Время загрузки отдельных страниц")
    if not fetch_times.empty:
        ft = fetch_times.sort_values("seconds", ascending=False).head(15)
        st.plotly_chart(bar(ft, "seconds", "source_id", "15 наиболее долгих загрузок", True, color=AMBER, height=440), use_container_width=True)
        st.caption(f"В таблице замеров: {len(fetch_times)} страниц; среднее время загрузки — {fetch_times['seconds'].mean():.2f} с, максимум — {fetch_times['seconds'].max():.2f} с. Это отдельный замер сетевой загрузки HTML.")

with tab4:
    if not sources.empty:
        status_counts = sources.groupby("status").size().rename("count").reset_index()
        status_counts["status"] = status_counts["status"].map({"ok":"Успешно", "pilot":"Пилот", "rejected":"Отклонено"}).fillna(status_counts["status"])
        status_counts = status_counts.rename(columns={"status":"status_label"})
        left, right = st.columns([1, 1.2])
        with left:
            # status_donut uses the original status keys to preserve semantic colors
            raw_status = sources.groupby("status").size().rename("count").reset_index()
            st.plotly_chart(status_donut(raw_status), use_container_width=True)
        with right:
            st.markdown("#### Сводка реестра источников")
            st.metric("Кандидатов в реестре", fmt(len(sources)))
            st.metric("Успешно извлечено или использовано в пилоте", fmt(m["successful_source_candidates"]))
            st.metric("Отклонено", fmt(int((sources["status"] == "rejected").sum())))
            st.metric("Ошибок в журнале", fmt(m["error_events"]))
        source_cols = [c for c in ["source_id", "company", "city", "status", "split", "url", "notes"] if c in sources]
        source_view = sources[source_cols].rename(columns={"source_id":"ID", "company":"Компания", "city":"Город", "status":"Статус", "split":"Выборка", "url":"URL", "notes":"Примечание"})
        source_view["Статус"] = source_view["Статус"].map({"ok":"Успешно", "pilot":"Пилот", "rejected":"Отклонено"}).fillna(source_view["Статус"])
        st.dataframe(source_view, use_container_width=True, hide_index=True)
    if not errors.empty:
        st.markdown("#### Журнал ошибок загрузки")
        err_view = errors.rename(columns={"source_id":"Источник", "url":"URL", "error":"Причина", "failed_at":"Время"})
        st.dataframe(err_view, use_container_width=True, hide_index=True)
        st.download_button("Скачать журнал ошибок (JSONL)", errors.to_json(orient="records", lines=True, force_ascii=False).encode("utf-8"),
                           file_name="errors.jsonl", mime="application/json")

with tab5:
    st.markdown("#### Что измеряется на текущем этапе")
    st.write("Дашборд описывает поиск и отбор сайтов, загрузку HTML, извлечение строк прайсов и структуру собранного корпуса.")
    st.markdown("#### Ограничения и замечания к данным")
    summary_unique = 2397
    delta_unique = m["exact_unique_names"] - summary_unique
    st.markdown(f"<div class='warning'><b>Расхождение числа уникальных формулировок.</b> В data/summary.md указано {fmt(summary_unique)}, а точный подсчёт raw_name после удаления внешних пробелов даёт {fmt(m['exact_unique_names'])}. Разница — {fmt(delta_unique)}. До итоговой сдачи нужно согласовать определение уникальной формулировки и пересчитать сводку.</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='warning'><b>Пересечение выборок.</b> {fmt(m['duplicate_control'])} контрольных записей имеют точное название в исследовательской части (флаг dup_in_research). Это необходимо учитывать при формировании эталона и расчёте контрольных метрик.</div>", unsafe_allow_html=True)
    st.markdown("<div class='note'><b>Категории предварительные.</b> Категории назначены правилами по ключевым словам; их точность пока не проверена независимой разметкой.</div>", unsafe_allow_html=True)
    st.write("- Поля `name_norm` и `group_id` пока не заполнены: нормализация и объединение услуг ещё не выполнены.")
    st.write("- Временные замеры доступны для 5, 10, 20 и 24 источников. Это предварительный эксперимент, а не доказательство поведения на существенно больших объёмах.")
    st.write("- `bench/results.csv` описывает обработку набора источников; `bench/fetch_times.csv` — время загрузки HTML отдельных страниц. Эти показатели нельзя смешивать.")
    st.write("- В реестре источников статусы `ok`, `pilot` и `rejected` относятся к кандидатам, а 24 страницы в KPI — к источникам, из которых фактически извлечены записи.")
    st.markdown("#### Что появится на следующих этапах")
    st.write("После реализации нормализации, эталонных пар и обратного индекса здесь можно добавить Jaccard, Precision, Recall, согласие разметчиков, полноту отбора кандидатов, сравнение полного перебора с индексом, инкрементальное обновление и анализ ошибок объединения.")
    st.markdown("#### Файлы, из которых строится дашборд")
    st.code("data/raw_services.jsonl\ndata/sources.csv\ndata/summary.md\nbench/results.csv\nbench/fetch_times.csv\nlogs/errors.jsonl", language="text")

st.divider()
st.caption("Источник: артефакты ветки сбора данных. Срез — 30.11.2026. Дашборд читает локальные файлы проекта, не выполняет повторный сбор сайтов и не изменяет исходные данные.")
