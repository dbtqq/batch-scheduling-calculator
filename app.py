"""化工间歇过程 Flow Shop 调度计算 Streamlit 应用。"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from scheduler import (
    calculate_schedule,
    enumerate_optimal,
    johnson_three_machine,
    johnson_two_machine,
)


DEFAULT_PROCESSING_TIMES = pd.DataFrame(
    {
        "M1": [7, 6, 8, 5, 9],
        "M2": [2, 3, 2, 4, 1],
        "M3": [8, 7, 9, 6, 10],
    },
    index=["J1", "J2", "J3", "J4", "J5"],
)


JOB_COLOR_PALETTE = [
    "#2563eb",
    "#dc2626",
    "#16a34a",
    "#f59e0b",
    "#7c3aed",
    "#0891b2",
    "#db2777",
    "#65a30d",
    "#ea580c",
    "#4f46e5",
    "#0f766e",
    "#be123c",
]


def create_empty_processing_times(n: int, m: int) -> pd.DataFrame:
    """按 n 个工件、m 台设备生成默认加工时间表。"""
    return pd.DataFrame(
        None,
        index=[f"J{i + 1}" for i in range(n)],
        columns=[f"M{i + 1}" for i in range(m)],
    )


def resize_processing_times(data: pd.DataFrame, n: int, m: int) -> pd.DataFrame:
    """保留已有输入，并根据 n、m 调整表格尺寸。"""
    resized = create_empty_processing_times(n, m)
    for job in resized.index:
        for machine in resized.columns:
            if job in data.index and machine in data.columns:
                resized.loc[job, machine] = data.loc[job, machine]
    return resized


def normalize_processing_times(input_data: pd.DataFrame) -> pd.DataFrame:
    """清洗 Streamlit 表格输入，保证行列名稳定。"""
    data = input_data.copy()
    data.index = [str(index) for index in data.index]
    data.columns = [str(column) for column in data.columns]
    return data.apply(pd.to_numeric, errors="coerce")


def build_gantt_chart(schedule: pd.DataFrame):
    """用 Plotly 根据时间表生成甘特图。"""
    gantt_data = schedule.copy()
    gantt_data["开始时间"] = gantt_data["开始时间"].astype(float)
    gantt_data["完成时间"] = gantt_data["完成时间"].astype(float)
    gantt_data["持续时间"] = gantt_data["完成时间"] - gantt_data["开始时间"]

    fig = go.Figure()
    shown_jobs: set[str] = set()
    jobs = list(dict.fromkeys(gantt_data["工件"].astype(str)))
    # 固定“工件 -> 颜色”的映射，让同一工件在不同设备上保持同一种颜色。
    color_map = {
        job: JOB_COLOR_PALETTE[index % len(JOB_COLOR_PALETTE)]
        for index, job in enumerate(jobs)
    }
    for _, row in gantt_data.iterrows():
        job = str(row["工件"])
        fig.add_trace(
            go.Bar(
                x=[row["持续时间"]],
                y=[row["设备"]],
                base=[row["开始时间"]],
                orientation="h",
                name=job,
                text=[job],
                textposition="inside",
                legendgroup=job,
                showlegend=job not in shown_jobs,
                marker_color=color_map[job],
                customdata=[
                    [
                        row["工件"],
                        row["设备"],
                        row["开始时间"],
                        row["完成时间"],
                        row["加工时间"],
                    ]
                ],
                hovertemplate=(
                    "工件=%{customdata[0]}<br>"
                    "设备=%{customdata[1]}<br>"
                    "开始时间=%{customdata[2]:.2f}<br>"
                    "完成时间=%{customdata[3]:.2f}<br>"
                    "加工时间=%{customdata[4]:.2f}<extra></extra>"
                ),
            )
        )
        shown_jobs.add(job)

    # 使用普通水平柱状图而不是 px.timeline，避免数值时间被 Plotly 转成日期轴。
    fig.update_yaxes(
        autorange="reversed",
        title="设备",
        categoryorder="array",
        categoryarray=list(dict.fromkeys(gantt_data["设备"])),
    )
    fig.update_xaxes(title="时间", type="linear", rangemode="tozero")
    fig.update_layout(
        title="Flow Shop 调度甘特图",
        barmode="overlay",
        height=max(360, 90 + 70 * schedule["设备"].nunique()),
        legend_title_text="工件",
        margin=dict(l=30, r=30, t=70, b=30),
    )
    return fig


def format_sequence(sequence: list[str]) -> str:
    """将工件排序展示为 J1 -> J2 的形式。"""
    return " -> ".join(sequence)


def solve_schedule(
    method: str, processing_times: pd.DataFrame, manual_sequence_text: str
) -> tuple[list[str], float, pd.DataFrame, list[str]]:
    """根据用户选择的求解方式返回排序、Fmax、时间表和提示信息。"""
    n, m = processing_times.shape
    messages: list[str] = []

    if method == "自动推荐":
        if n <= 8:
            messages.append("自动推荐：n <= 8，使用全排列枚举求严格最优解。")
            return (*enumerate_optimal(processing_times), messages)
        if m == 2:
            messages.append("自动推荐：m = 2，使用 Johnson 两机规则。")
            sequence = johnson_two_machine(processing_times)
        elif m == 3:
            sequence, message, guaranteed = johnson_three_machine(processing_times)
            messages.append(f"自动推荐：{message}")
            if sequence is None:
                sequence = list(processing_times.index)
                messages.append("已改用当前表格顺序计算时间表，仅供比较。")
            elif not guaranteed:
                messages.append("该排序不作为严格最优承诺。")
        else:
            sequence = list(processing_times.index)
            messages.append("自动推荐：n > 8 且 m 不是 2 或 3，使用当前表格顺序计算。")
        schedule, fmax = calculate_schedule(processing_times, sequence)
        return sequence, fmax, schedule, messages

    if method == "Johnson 两机规则":
        sequence = johnson_two_machine(processing_times)
        schedule, fmax = calculate_schedule(processing_times, sequence)
        return sequence, fmax, schedule, messages

    if method == "三机 Johnson 扩展规则":
        sequence, message, guaranteed = johnson_three_machine(processing_times)
        messages.append(message)
        if sequence is None:
            sequence = list(processing_times.index)
            messages.append("已使用当前表格顺序计算时间表，结果不保证最优。")
        elif not guaranteed:
            messages.append("该排序不作为严格最优承诺。")
        schedule, fmax = calculate_schedule(processing_times, sequence)
        return sequence, fmax, schedule, messages

    if method == "全排列枚举严格最优":
        sequence, fmax, schedule = enumerate_optimal(processing_times)
        return sequence, fmax, schedule, messages

    sequence = [item.strip() for item in manual_sequence_text.split(",") if item.strip()]
    schedule, fmax = calculate_schedule(processing_times, sequence)
    return sequence, fmax, schedule, messages


def main() -> None:
    st.set_page_config(page_title="间歇过程调度计算器", layout="wide")
    st.title("化工间歇过程 Flow Shop 调度计算器")

    if "processing_times" not in st.session_state:
        st.session_state.processing_times = create_empty_processing_times(5, 3)
    if "has_result" not in st.session_state:
        st.session_state.has_result = False

    with st.sidebar:
        st.header("输入参数")
        use_default = st.button("载入默认示例数据", width="stretch")
        if use_default:
            st.session_state.processing_times = DEFAULT_PROCESSING_TIMES.copy()
            st.session_state.has_result = False

        clear_input = st.button("清空输入", width="stretch")
        if clear_input:
            st.session_state.processing_times = create_empty_processing_times(5, 3)
            st.session_state.has_result = False

        current_data = st.session_state.processing_times
        n = st.number_input(
            "工件数 n",
            min_value=1,
            max_value=10,
            value=int(current_data.shape[0]),
            step=1,
        )
        m = st.number_input(
            "设备数 m",
            min_value=1,
            max_value=8,
            value=int(current_data.shape[1]),
            step=1,
        )

        resized_data = resize_processing_times(current_data, int(n), int(m))
        if resized_data.shape != current_data.shape or not resized_data.equals(current_data):
            st.session_state.processing_times = resized_data
            st.session_state.has_result = False

        method = st.selectbox(
            "求解方式",
            [
                "自动推荐",
                "Johnson 两机规则",
                "三机 Johnson 扩展规则",
                "全排列枚举严格最优",
                "手动输入排序",
            ],
        )

        default_sequence = ",".join(st.session_state.processing_times.index)
        manual_sequence_text = st.text_input(
            "手动排序（逗号分隔）",
            value=default_sequence,
            disabled=method != "手动输入排序",
            help="例如：J2,J1,J3",
        )

    st.subheader("加工时间输入")
    st.caption("修改表格后，点击“计算调度”再刷新结果，避免输入数字时页面反复重绘。")
    with st.form("processing_time_form"):
        edited_data = st.data_editor(
            st.session_state.processing_times,
            width="stretch",
            num_rows="fixed",
            key="processing_time_editor",
        )
        submitted = st.form_submit_button("计算调度", type="primary")

    if submitted:
        st.session_state.processing_times = normalize_processing_times(edited_data)
        st.session_state.has_result = True

    processing_times = st.session_state.processing_times
    if not st.session_state.has_result:
        st.info("请输入加工时间，然后点击“计算调度”查看排序、Fmax、时间表和甘特图。")
        st.stop()

    has_invalid_value = processing_times.isnull().any().any() or (processing_times < 0).any().any()

    if has_invalid_value:
        st.error("请检查加工时间：所有单元格必须为非负数字，不能留空。")
        st.stop()

    if method == "全排列枚举严格最优" and processing_times.shape[0] > 8:
        st.error("全排列枚举严格最优仅支持 n <= 8。")
        st.stop()

    try:
        sequence, fmax, schedule, messages = solve_schedule(
            method, processing_times, manual_sequence_text
        )
    except ValueError as error:
        st.error(str(error))
        st.stop()

    for message in messages:
        if "不能保证最优" in message or "不保证最优" in message:
            st.warning(message)
        else:
            st.info(message)

    result_left, result_right = st.columns([2, 1])
    with result_left:
        st.subheader("调度结果")
        st.success(f"工件顺序：{format_sequence(sequence)}")
    with result_right:
        st.metric("Fmax / 总完成时间", f"{fmax:g}")

    st.subheader("开始时间与完成时间表")
    st.dataframe(
        schedule.style.format({"开始时间": "{:.2f}", "完成时间": "{:.2f}", "加工时间": "{:.2f}"}),
        width="stretch",
    )

    st.subheader("甘特图")
    st.plotly_chart(build_gantt_chart(schedule), width="stretch")


if __name__ == "__main__":
    main()
