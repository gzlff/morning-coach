from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from deepseek_client import (
    DeepSeekAPIError,
    DeepSeekConfigError,
    default_deepseek_config,
    generate_deepseek_greeting,
    list_deepseek_models,
)
from morning_coach import (
    analyze_health_status,
    build_micro_action,
    generate_greeting,
    get_yesterday_health_data,
    list_health_dates,
    list_health_records,
    load_user_profile,
    load_user_profiles,
)


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def _json_default(value: Any) -> str:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _public_user(user_profile: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_id": user_profile.get("user_id"),
        "name": user_profile.get("name"),
        "age": user_profile.get("age"),
        "city": user_profile.get("city"),
        "occupation": user_profile.get("occupation"),
        "communication_style": user_profile.get("communication_style"),
        "preferred_reflection_focus": user_profile.get("preferred_reflection_focus"),
        "health_goals": user_profile.get("health_goals", []),
        "morning_routine": user_profile.get("morning_routine", []),
        "stress_triggers": user_profile.get("stress_triggers", []),
        "support_preferences": user_profile.get("support_preferences", {}),
    }


def _context_payload(
    user_id: str | None = None,
    target_date: str | None = None,
) -> dict[str, Any]:
    user_profile = load_user_profile(user_id=user_id)
    health_data = get_yesterday_health_data(
        user_id=user_profile.get("user_id"),
        target_date=target_date,
    )
    baseline_status = analyze_health_status(health_data)
    return {
        "health_data": health_data,
        "baseline_status": baseline_status,
        "user_profile": user_profile,
        "agent_trace": build_agent_trace(health_data, user_profile, baseline_status),
    }


def build_agent_trace(
    health_data: dict[str, Any],
    user_profile: dict[str, Any],
    baseline_status: str,
    action_result: str | None = None,
    source: str | None = None,
) -> list[dict[str, Any]]:
    micro_action = build_micro_action(baseline_status, user_profile)
    trace = [
        {
            "stage": "Perception",
            "title": "感知健康数据",
            "detail": (
                f"读取用户 {user_profile.get('name')} 在 "
                f"{health_data['date'].isoformat()} 的健康数据。"
            ),
            "data": {
                "user_id": user_profile.get("user_id"),
                "date": health_data["date"],
                "sleep_score": health_data["sleep_score"],
                "stress_level": health_data["stress_level"],
            },
        },
        {
            "stage": "Reasoning/Planning",
            "title": "判断基础状态并规划策略",
            "detail": (
                f"根据睡眠评分 {health_data['sleep_score']} 和压力指数 "
                f"{health_data['stress_level']}，判断为「{baseline_status}」。"
            ),
            "data": {
                "baseline_status": baseline_status,
                "communication_style": user_profile.get("communication_style"),
                "reflection_focus": user_profile.get("preferred_reflection_focus"),
                "planned_micro_action": micro_action,
            },
        },
        {
            "stage": "Memory",
            "title": "读取用户记忆",
            "detail": (
                "结合用户画像中的习惯、偏好和压力触发因素，"
                "调整问候语气和晨间行动建议。"
            ),
            "data": {
                "health_goals": user_profile.get("health_goals", []),
                "morning_routine": user_profile.get("morning_routine", []),
                "stress_triggers": user_profile.get("stress_triggers", []),
                "support_preferences": user_profile.get("support_preferences", {}),
            },
        },
    ]

    if action_result is not None:
        trace.append(
            {
                "stage": "Action",
                "title": "生成并发送晨间消息",
                "detail": (
                    "通过控制台/网页消息模拟主动触达用户。"
                    f"生成来源：{source or 'local_fallback'}。"
                ),
                "data": {
                    "source": source or "local_fallback",
                    "message_preview": action_result[:120],
                },
            }
        )

    return trace


class MorningCoachHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def read_json_body(self) -> dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0") or "0")
        if content_length <= 0:
            return {}

        raw_body = self.rfile.read(content_length).decode("utf-8")
        if not raw_body.strip():
            return {}

        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError as exc:
            raise ValueError("请求体不是合法 JSON") from exc

        if not isinstance(payload, dict):
            raise ValueError("请求体必须是 JSON 对象")
        return payload

    def send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=_json_default).encode(
            "utf-8"
        )
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        query = parse_qs(parsed_url.query)
        user_id = query.get("user_id", [None])[0]
        target_date = query.get("date", [None])[0]

        if path == "/api/context":
            self.send_json(_context_payload(user_id, target_date))
            return
        if path == "/api/users":
            users = [_public_user(profile) for profile in load_user_profiles()]
            self.send_json({"users": users})
            return
        if path == "/api/dates":
            user_profile = load_user_profile(user_id=user_id)
            self.send_json(
                {
                    "user_id": user_profile.get("user_id"),
                    "dates": list_health_dates(user_id=user_profile.get("user_id")),
                }
            )
            return
        if path == "/api/history":
            user_profile = load_user_profile(user_id=user_id)
            self.send_json(
                {
                    "user_id": user_profile.get("user_id"),
                    "records": list_health_records(user_id=user_profile.get("user_id")),
                }
            )
            return
        if path == "/api/config":
            self.send_json(default_deepseek_config())
            return
        if path == "/health":
            self.send_json({"ok": True})
            return
        if path == "/":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/models":
            self.handle_models()
            return
        if path == "/api/greeting":
            self.handle_greeting()
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def handle_models(self) -> None:
        try:
            request_payload = self.read_json_body()
            models_response = list_deepseek_models(request_payload.get("config"))
            self.send_json(models_response)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except DeepSeekConfigError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except DeepSeekAPIError as exc:
            self.send_json(exc.payload, exc.status)
        except Exception as exc:
            self.send_json(
                {"error": f"获取模型失败: {exc}"},
                HTTPStatus.BAD_GATEWAY,
            )

    def handle_greeting(self) -> None:
        try:
            request_payload = self.read_json_body()
        except ValueError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        user_id = request_payload.get("user_id")
        target_date = request_payload.get("date")
        context = _context_payload(user_id, target_date)
        health_data = context["health_data"]
        user_profile = context["user_profile"]
        local_greeting = generate_greeting(health_data, user_profile)
        config = request_payload.get("config")

        try:
            ai_result = generate_deepseek_greeting(health_data, user_profile, config)
            agent_trace = build_agent_trace(
                health_data,
                user_profile,
                context["baseline_status"],
                ai_result["content"],
                "deepseek",
            )
            self.send_json(
                {
                    "source": "deepseek",
                    "greeting": ai_result["content"],
                    "model": ai_result["model"],
                    "base_url": ai_result["base_url"],
                    "usage": ai_result["usage"],
                    "raw_response": ai_result["raw_response"],
                    "local_fallback": local_greeting,
                    **context,
                    "agent_trace": agent_trace,
                }
            )
        except DeepSeekConfigError as exc:
            agent_trace = build_agent_trace(
                health_data,
                user_profile,
                context["baseline_status"],
                local_greeting,
                "local_fallback",
            )
            self.send_json(
                {
                    "source": "local_fallback",
                    "greeting": local_greeting,
                    "warning": str(exc),
                    **context,
                    "agent_trace": agent_trace,
                }
            )
        except DeepSeekAPIError as exc:
            agent_trace = build_agent_trace(
                health_data,
                user_profile,
                context["baseline_status"],
                local_greeting,
                "local_fallback",
            )
            self.send_json(
                {
                    "source": "local_fallback",
                    "greeting": local_greeting,
                    "warning": f"DeepSeek 返回错误，已使用本地兜底: HTTP {exc.status}",
                    "upstream_error": exc.payload,
                    **context,
                    "agent_trace": agent_trace,
                }
            )
        except Exception as exc:
            agent_trace = build_agent_trace(
                health_data,
                user_profile,
                context["baseline_status"],
                local_greeting,
                "local_fallback",
            )
            self.send_json(
                {
                    "source": "local_fallback",
                    "greeting": local_greeting,
                    "warning": f"DeepSeek 调用失败，已使用本地兜底: {exc}",
                    **context,
                    "agent_trace": agent_trace,
                }
            )


def run_server() -> None:
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), MorningCoachHandler)
    print(f"Morning Coach web app: http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    run_server()
