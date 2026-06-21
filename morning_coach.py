from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "sample_data.csv"
PROFILE_FILE = BASE_DIR / "user_profile.json"

STATUS_GOOD = "状态良好"
STATUS_NORMAL = "状态一般"
STATUS_POOR = "状态欠佳"


DEFAULT_PROFILE: dict[str, Any] = {
    "user_id": "default",
    "name": "朋友",
    "communication_style": "gentle",
    "preferred_reflection_focus": "今天的节奏",
    "health_goals": ["保持稳定作息"],
    "morning_routine": ["喝一杯温水"],
    "support_preferences": {
        "likes": ["温和提醒"],
        "avoid": ["制造焦虑"],
    },
}


def get_yesterday_health_data(
    data_path: str | Path = DATA_FILE,
    user_id: str | None = None,
    target_date: str | date | None = None,
) -> dict[str, Any]:
    """Read yesterday's health data from a CSV file.

    If yesterday is not present in the sample data, use the latest available row.
    This keeps the demo runnable even when the sample data is older than today.
    """
    data_path = Path(data_path)
    if not data_path.exists():
        raise FileNotFoundError(f"找不到健康数据文件: {data_path}")

    records: list[dict[str, Any]] = []
    with data_path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        required_fields = {"date", "sleep_score", "stress_level"}
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError("CSV 必须包含 date、sleep_score、stress_level 三列")

        for row_number, row in enumerate(reader, start=2):
            row_user_id = row.get("user_id")
            if user_id and row_user_id and row_user_id != user_id:
                continue
            try:
                records.append(
                    {
                        "user_id": row_user_id,
                        "date": date.fromisoformat(row["date"]),
                        "sleep_score": int(row["sleep_score"]),
                        "stress_level": int(row["stress_level"]),
                    }
                )
            except (TypeError, ValueError) as exc:
                raise ValueError(f"第 {row_number} 行数据格式不正确: {row}") from exc

    if not records:
        raise ValueError("CSV 中没有可用的健康数据")

    if target_date:
        selected_date = (
            target_date
            if isinstance(target_date, date)
            else date.fromisoformat(str(target_date))
        )
        for record in records:
            if record["date"] == selected_date:
                return record
        raise ValueError(f"找不到 {selected_date.isoformat()} 的健康数据")

    yesterday = date.today() - timedelta(days=1)
    for record in records:
        if record["date"] == yesterday:
            return record

    return max(records, key=lambda item: item["date"])


def list_health_dates(
    data_path: str | Path = DATA_FILE,
    user_id: str | None = None,
) -> list[str]:
    """Return available health-data dates for a user."""
    data_path = Path(data_path)
    if not data_path.exists():
        raise FileNotFoundError(f"找不到健康数据文件: {data_path}")

    dates: set[date] = set()
    with data_path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            row_user_id = row.get("user_id")
            if user_id and row_user_id and row_user_id != user_id:
                continue
            dates.add(date.fromisoformat(row["date"]))

    return [item.isoformat() for item in sorted(dates)]


def list_health_records(
    data_path: str | Path = DATA_FILE,
    user_id: str | None = None,
) -> list[dict[str, Any]]:
    """Return sorted health records for a user."""
    data_path = Path(data_path)
    if not data_path.exists():
        raise FileNotFoundError(f"找不到健康数据文件: {data_path}")

    records: list[dict[str, Any]] = []
    with data_path.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        for row_number, row in enumerate(reader, start=2):
            row_user_id = row.get("user_id")
            if user_id and row_user_id and row_user_id != user_id:
                continue
            try:
                record = {
                    "user_id": row_user_id,
                    "date": date.fromisoformat(row["date"]),
                    "sleep_score": int(row["sleep_score"]),
                    "stress_level": int(row["stress_level"]),
                }
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"第 {row_number} 行数据格式不正确: {row}") from exc
            record["baseline_status"] = analyze_health_status(record)
            records.append(record)

    return sorted(records, key=lambda item: item["date"])


def analyze_health_status(health_data: dict[str, Any]) -> str:
    """Classify the user's morning baseline state."""
    sleep_score = int(health_data["sleep_score"])
    stress_level = int(health_data["stress_level"])

    if sleep_score >= 80 and stress_level <= 40:
        return STATUS_GOOD
    if sleep_score < 60 or stress_level >= 70:
        return STATUS_POOR
    return STATUS_NORMAL


def _merge_profile(profile: dict[str, Any]) -> dict[str, Any]:
    merged_profile = DEFAULT_PROFILE.copy()
    merged_profile.update(profile)
    return merged_profile


def load_user_profiles(profile_path: str | Path = PROFILE_FILE) -> list[dict[str, Any]]:
    """Load all user profiles.

    Supports both the new {"users": [...]} format and the previous single-user
    object format, so older local files remain runnable.
    """
    profile_path = Path(profile_path)
    if not profile_path.exists():
        return [DEFAULT_PROFILE.copy()]

    with profile_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    if isinstance(payload, list):
        users = payload
    elif isinstance(payload, dict) and isinstance(payload.get("users"), list):
        users = payload["users"]
    elif isinstance(payload, dict):
        users = [payload]
    else:
        raise ValueError("user_profile.json 的顶层结构必须是 JSON 对象或数组")

    profiles = []
    for index, user in enumerate(users, start=1):
        if not isinstance(user, dict):
            raise ValueError(f"user_profile.json 第 {index} 个用户必须是 JSON 对象")
        merged = _merge_profile(user)
        if not merged.get("user_id"):
            merged["user_id"] = f"user_{index}"
        profiles.append(merged)

    return profiles or [DEFAULT_PROFILE.copy()]


def load_user_profile(
    profile_path: str | Path = PROFILE_FILE,
    user_id: str | None = None,
) -> dict[str, Any]:
    """Load one user profile by id, defaulting to the active or first user."""
    profiles = load_user_profiles(profile_path)

    active_user_id = None
    profile_path = Path(profile_path)
    if profile_path.exists():
        with profile_path.open("r", encoding="utf-8") as file:
            payload = json.load(file)
        if isinstance(payload, dict):
            active_user_id = payload.get("active_user_id")

    target_user_id = user_id or active_user_id
    if target_user_id:
        for profile in profiles:
            if str(profile.get("user_id")) == str(target_user_id):
                return profile

    return profiles[0]


def first_text(value: Any, fallback: str) -> str:
    """Return the first non-empty string from a list-like field."""
    if isinstance(value, list):
        for item in value:
            text = str(item).strip()
            if text:
                return text
    if isinstance(value, str) and value.strip():
        return value.strip()
    return fallback


def build_micro_action(status: str, user_profile: dict[str, Any]) -> str:
    routine_action = first_text(user_profile.get("morning_routine"), "喝一杯温水")
    focus = str(user_profile.get("preferred_reflection_focus", "今天的节奏")).strip()
    if not focus:
        focus = "今天的节奏"

    if status == STATUS_GOOD:
        return f"今天可以继续关注「{focus}」，顺手完成一个小动作：{routine_action}。"
    if status == STATUS_POOR:
        return f"今天先把目标放轻一点，只保留一个照顾自己的动作：{routine_action}。"
    return f"今天适合围绕「{focus}」慢慢进入状态，可以先做：{routine_action}。"


def generate_greeting(
    health_data: dict[str, Any],
    user_profile: dict[str, Any] | None = None,
) -> str:
    """Generate a morning greeting based on health status and user preference."""
    user_profile = user_profile or load_user_profile()
    name = str(user_profile.get("name", "朋友")).strip() or "朋友"
    style = str(user_profile.get("communication_style", "gentle")).strip()
    status = analyze_health_status(health_data)

    questions = {
        STATUS_GOOD: "今天有什么事情是你觉得不需要太操心、顺其自然就好的？",
        STATUS_NORMAL: "今天有哪些小事是你能稳稳做好的？从小处开始就好。",
        STATUS_POOR: "如果今天只做一件能照顾自己的小事，你希望它是什么？",
    }

    openings = {
        STATUS_GOOD: "昨天休息得不错！",
        STATUS_NORMAL: "昨天的状态似乎一般。",
        STATUS_POOR: "昨天似乎没休息好。",
    }

    if style == "direct":
        tone = "我们先把今天的节奏放简单一点。"
    elif style == "encouraging":
        tone = "你已经在认真照顾自己了，这很好。"
    else:
        tone = "不用急，慢慢开始就好。"

    health_summary = (
        f"睡眠评分 {health_data['sleep_score']}，"
        f"压力指数 {health_data['stress_level']}，"
        f"基础状态：{status}。"
    )
    micro_action = build_micro_action(status, user_profile)

    return (
        f"早上好，{name}。{openings[status]}{tone}\n"
        f"{health_summary}\n"
        f"{micro_action}\n"
        f"{questions[status]}"
    )


def main() -> None:
    user_profile = load_user_profile()
    health_data = get_yesterday_health_data(user_id=user_profile.get("user_id"))
    greeting = generate_greeting(health_data, user_profile)

    print("=== 晨间健康助手 ===")
    print(f"用户：{user_profile.get('name', '朋友')}")
    print(f"数据日期：{health_data['date'].isoformat()}")
    print(greeting)


if __name__ == "__main__":
    main()
