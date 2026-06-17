"""Flow Shop 间歇过程调度计算核心函数。"""

from __future__ import annotations

from itertools import permutations
from typing import Iterable

import pandas as pd


def _validate_processing_times(processing_times: pd.DataFrame) -> pd.DataFrame:
    """校验加工时间表，并返回数值化后的副本。"""
    if processing_times.empty:
        raise ValueError("加工时间表不能为空。")

    numeric_times = processing_times.apply(pd.to_numeric, errors="coerce")
    if numeric_times.isnull().any().any():
        raise ValueError("加工时间必须全部为数字，不能包含空值。")

    if (numeric_times < 0).any().any():
        raise ValueError("加工时间不能为负数。")

    return numeric_times


def _validate_sequence(jobs: Iterable[str], sequence: list[str]) -> None:
    """校验排序是否刚好包含全部工件且不重复。"""
    job_set = set(jobs)
    sequence_set = set(sequence)

    if len(sequence) != len(job_set) or sequence_set != job_set:
        raise ValueError("工件排序必须包含每个工件且不能重复。")


def calculate_schedule(
    processing_times: pd.DataFrame, sequence: list[str]
) -> tuple[pd.DataFrame, float]:
    """按给定工件排序计算 Flow Shop 开始时间、完成时间和 Fmax。

    processing_times 的行是工件，列是设备；sequence 是工件加工顺序。
    """
    times = _validate_processing_times(processing_times)
    _validate_sequence(times.index, sequence)

    machines = list(times.columns)
    completion_grid: dict[tuple[str, str], float] = {}
    records: list[dict[str, object]] = []

    for job_position, job in enumerate(sequence):
        for machine_position, machine in enumerate(machines):
            # Flow Shop 约束：同一工件必须等上一台设备完成，同一设备必须等上一工件完成。
            previous_job_finish = 0.0
            if job_position > 0:
                previous_job = sequence[job_position - 1]
                previous_job_finish = completion_grid[(previous_job, machine)]

            previous_machine_finish = 0.0
            if machine_position > 0:
                previous_machine = machines[machine_position - 1]
                previous_machine_finish = completion_grid[(job, previous_machine)]

            start_time = max(previous_job_finish, previous_machine_finish)
            duration = float(times.loc[job, machine])
            finish_time = start_time + duration
            completion_grid[(job, machine)] = finish_time

            records.append(
                {
                    "工件": job,
                    "设备": machine,
                    "开始时间": start_time,
                    "完成时间": finish_time,
                    "加工时间": duration,
                }
            )

    schedule = pd.DataFrame(records)
    fmax = float(schedule["完成时间"].max()) if not schedule.empty else 0.0
    return schedule, fmax


def johnson_two_machine(processing_times: pd.DataFrame) -> list[str]:
    """使用 Johnson 规则求解 n/2/F/Fmax 的最优工件顺序。"""
    times = _validate_processing_times(processing_times)
    if times.shape[1] != 2:
        raise ValueError("Johnson 两机规则只适用于设备数 m = 2 的情况。")

    first_machine = times.columns[0]
    second_machine = times.columns[1]
    front: list[str] = []
    back: list[str] = []

    for job, row in times.iterrows():
        if row[first_machine] <= row[second_machine]:
            front.append(job)
        else:
            back.append(job)

    front.sort(key=lambda job: (times.loc[job, first_machine], job))
    back.sort(key=lambda job: (-times.loc[job, second_machine], job))
    return front + back


def johnson_three_machine(
    processing_times: pd.DataFrame,
) -> tuple[list[str] | None, str, bool]:
    """使用三机 Johnson 扩展规则求解 n/3/F/Fmax 的可保证最优情形。

    当 min(M1) >= max(M2) 或 min(M3) >= max(M2) 时，将三机问题转换为
    两台虚拟设备 G=M1+M2、H=M2+M3，再使用 Johnson 两机规则。
    """
    times = _validate_processing_times(processing_times)
    if times.shape[1] != 3:
        raise ValueError("三机 Johnson 扩展规则只适用于设备数 m = 3 的情况。")

    first_machine, second_machine, third_machine = times.columns
    condition_left = times[first_machine].min() >= times[second_machine].max()
    condition_right = times[third_machine].min() >= times[second_machine].max()

    if not (condition_left or condition_right):
        message = (
            "当前数据不满足 min(M1) >= max(M2) 或 min(M3) >= max(M2)，"
            "三机 Johnson 扩展规则不能保证最优。"
        )
        return None, message, False

    virtual_times = pd.DataFrame(
        {
            "G=M1+M2": times[first_machine] + times[second_machine],
            "H=M2+M3": times[second_machine] + times[third_machine],
        },
        index=times.index,
    )
    sequence = johnson_two_machine(virtual_times)
    message = "满足三机 Johnson 扩展规则条件，已按虚拟两机问题求得可保证最优的顺序。"
    return sequence, message, True


def _calculate_fmax_for_indices(
    time_rows: list[list[float]], sequence_indices: tuple[int, ...], machine_count: int
) -> float:
    """快速计算一个排列的 Fmax，枚举时避免反复创建 DataFrame。"""
    machine_completion = [0.0] * machine_count

    for job_index in sequence_indices:
        previous_machine_finish = 0.0
        job_times = time_rows[job_index]
        for machine_index in range(machine_count):
            start_time = max(machine_completion[machine_index], previous_machine_finish)
            finish_time = start_time + job_times[machine_index]
            machine_completion[machine_index] = finish_time
            previous_machine_finish = finish_time

    return machine_completion[-1]


def enumerate_optimal(processing_times: pd.DataFrame) -> tuple[list[str], float, pd.DataFrame]:
    """当 n <= 8 时，通过全排列枚举求严格最优解。"""
    times = _validate_processing_times(processing_times)
    jobs = list(times.index)
    if len(jobs) > 8:
        raise ValueError("全排列枚举只适合 n <= 8 的小规模问题。")

    time_rows = times.to_numpy(dtype=float).tolist()
    machine_count = len(times.columns)
    best_sequence_indices: tuple[int, ...] | None = None
    best_fmax = float("inf")

    for sequence_indices in permutations(range(len(jobs))):
        fmax = _calculate_fmax_for_indices(time_rows, sequence_indices, machine_count)
        if fmax < best_fmax:
            best_sequence_indices = sequence_indices
            best_fmax = fmax

    if best_sequence_indices is None:
        raise ValueError("没有可枚举的工件。")

    best_sequence = [jobs[index] for index in best_sequence_indices]
    best_schedule, best_fmax = calculate_schedule(times, best_sequence)
    return best_sequence, best_fmax, best_schedule
