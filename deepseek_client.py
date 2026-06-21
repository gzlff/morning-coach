from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from morning_coach import analyze_health_status, build_micro_action


DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_THINKING = "disabled"


class DeepSeekConfigError(RuntimeError):
    """Raised when DeepSeek runtime configuration is missing."""


class DeepSeekAPIError(RuntimeError):
    """Raised when DeepSeek returns a non-2xx response."""

    def __init__(self, status: int, payload: dict[str, Any]) -> None:
        self.status = status
        self.payload = payload
        super().__init__(f"DeepSeek API returned HTTP {status}")


def default_deepseek_config() -> dict[str, Any]:
    return {
        "base_url": os.getenv("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL),
        "model": os.getenv("DEEPSEEK_MODEL", DEFAULT_MODEL),
        "thinking": os.getenv("DEEPSEEK_THINKING", DEFAULT_THINKING),
        "has_env_api_key": bool(os.getenv("DEEPSEEK_API_KEY")),
    }


def normalize_deepseek_config(config: dict[str, Any] | None = None) -> dict[str, str]:
    config = config or {}
    base_url = str(config.get("base_url") or os.getenv("DEEPSEEK_BASE_URL") or DEFAULT_BASE_URL).strip()
    model = str(config.get("model") or os.getenv("DEEPSEEK_MODEL") or DEFAULT_MODEL).strip()
    thinking = str(config.get("thinking") or os.getenv("DEEPSEEK_THINKING") or DEFAULT_THINKING).strip()
    api_key = str(config.get("api_key") or os.getenv("DEEPSEEK_API_KEY") or "").strip()

    if not base_url:
        raise DeepSeekConfigError("缺少 DeepSeek Base URL")
    if not model:
        raise DeepSeekConfigError("缺少 DeepSeek 模型名称")
    if thinking not in {"enabled", "disabled"}:
        thinking = DEFAULT_THINKING

    return {
        "base_url": base_url.rstrip("/"),
        "model": model,
        "thinking": thinking,
        "api_key": api_key,
    }


def _read_json_response(response: Any) -> dict[str, Any]:
    raw = response.read().decode("utf-8")
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw}


def deepseek_passthrough(
    method: str,
    path: str,
    config: dict[str, Any] | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized = normalize_deepseek_config(config)
    if not normalized["api_key"]:
        raise DeepSeekConfigError("缺少 DeepSeek API Key")

    url = urljoin(f"{normalized['base_url']}/", path.lstrip("/"))
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    request = Request(
        url,
        data=body,
        method=method.upper(),
        headers={
            "Authorization": f"Bearer {normalized['api_key']}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(request, timeout=30) as response:
            return _read_json_response(response)
    except HTTPError as exc:
        payload = _read_json_response(exc)
        raise DeepSeekAPIError(exc.code, payload) from exc
    except URLError as exc:
        raise RuntimeError(f"无法连接 DeepSeek API: {exc.reason}") from exc


def list_deepseek_models(config: dict[str, Any] | None = None) -> dict[str, Any]:
    return deepseek_passthrough("GET", "/models", config)


def _public_profile(user_profile: dict[str, Any]) -> dict[str, Any]:
    allowed_fields = {
        "name",
        "age",
        "city",
        "occupation",
        "communication_style",
        "wake_up_time",
        "work_start_time",
        "preferred_reflection_focus",
        "health_goals",
        "morning_routine",
        "stress_triggers",
        "support_preferences",
    }
    return {key: user_profile[key] for key in allowed_fields if key in user_profile}


def build_deepseek_messages(
    health_data: dict[str, Any],
    user_profile: dict[str, Any],
) -> list[dict[str, str]]:
    status = analyze_health_status(health_data)
    micro_action = build_micro_action(status, user_profile)
    payload = {
        "health_data": {
            "date": health_data["date"].isoformat(),
            "sleep_score": health_data["sleep_score"],
            "stress_level": health_data["stress_level"],
            "baseline_status": status,
        },
        "user_profile": _public_profile(user_profile),
        "recommended_micro_action": micro_action,
    }

    system_prompt = (
        "你是一个温和、有同理心的晨间健康助手 Agent。"
        "你的任务是根据用户昨日的健康数据和用户画像，生成一段中文晨间问候。"
        "要求：自然、简短、具体，不要像模板；不要做医疗诊断；不要制造焦虑；"
        "最后提出一个适合今天状态的晨间反思问题。"
        "输出 3 到 5 行纯文本即可，不要 Markdown 标题。"
    )
    user_prompt = (
        "请基于以下 JSON 数据生成晨间问候：\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}"
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_chat_completion_payload(
    health_data: dict[str, Any],
    user_profile: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized = normalize_deepseek_config(config)
    return {
        "model": normalized["model"],
        "messages": build_deepseek_messages(health_data, user_profile),
        "thinking": {"type": normalized["thinking"]},
        "temperature": 0.7,
        "max_tokens": 500,
    }


def generate_deepseek_greeting(
    health_data: dict[str, Any],
    user_profile: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized = normalize_deepseek_config(config)
    request_payload = build_chat_completion_payload(health_data, user_profile, normalized)
    response = deepseek_passthrough(
        "POST",
        "/chat/completions",
        normalized,
        request_payload,
    )
    content = (
        response.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )
    if not content:
        raise RuntimeError("DeepSeek 返回了空内容")

    return {
        "content": content,
        "model": response.get("model", normalized["model"]),
        "base_url": normalized["base_url"],
        "usage": response.get("usage"),
        "raw_response": response,
    }
