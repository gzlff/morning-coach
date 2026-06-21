# 晨间健康助手 Agent

这是一个可运行的 Python 示例项目，用来模拟「晨间健康助手」Agent。

脚本会读取 `sample_data.csv` 中的健康数据，根据睡眠评分和压力指数判断用户今天的基础状态，并结合 `user_profile.json` 中的用户画像生成一段适合晨间反思的问候。

项目现在包含两个运行方式：

- 命令行版：直接运行 `morning_coach.py`，使用本地规则生成问候。
- Web 版：运行 `web_app.py`，由前端页面调用后端接口，后端再通过 OpenAI-compatible API 接入 DeepSeek。

## 文件说明

- `morning_coach.py`：主程序，包含数据读取、状态判断、用户画像读取、问候生成和入口函数。
- `deepseek_client.py`：DeepSeek API 调用封装，使用 OpenAI-compatible Chat Completions 格式。
- `web_app.py`：轻量后端服务，提供页面和 `/api/context`、`/api/greeting` 接口。
- `static/`：前端页面资源。
- `sample_data.csv`：示例健康数据，包含 `user_id`、`date`、`sleep_score`、`stress_level` 四列。
- `user_profile.json`：多用户画像与偏好，当前内置 4 个测试用户。
- `.env.example`：环境变量示例。不要把真实 API Key 写进代码或提交到仓库。
- `requirements.txt`：依赖说明。当前透传实现只使用 Python 标准库。

## 命令行运行

确保本机已安装 Python 3.10 或更高版本，然后在项目目录中运行：

```bash
python morning_coach.py
```

如果使用 Windows PowerShell，也可以运行：

```powershell
python .\morning_coach.py
```

## Web 版运行

安装依赖：

```powershell
python -m pip install -r requirements.txt
```

设置 DeepSeek API Key：

```powershell
$env:DEEPSEEK_API_KEY="你的 DeepSeek API Key"
```

可选配置：

```powershell
$env:DEEPSEEK_BASE_URL="https://api.deepseek.com"
$env:DEEPSEEK_MODEL="deepseek-v4-flash"
$env:DEEPSEEK_THINKING="disabled"
```

启动后端：

```powershell
python .\web_app.py
```

浏览器打开：

```text
http://127.0.0.1:8000
```

页面右上角有「配置」按钮，可以配置：

- `Base URL`
- `API Key`
- `模型名称`
- `Thinking`

配置会保存到当前浏览器的 `localStorage`。刷新页面后，DeepSeek API Key、Base URL、模型名和 Thinking 设置会自动恢复；这些内容不会写入项目文件。

点击配置面板中的「获取模型」会调用本地 `/api/models` 接口，由后端透传到 DeepSeek 的 `GET /models`。

页面左侧可以选择测试用户。切换用户后，后端会根据当前 `user_id` 读取对应画像，并用这个用户画像生成问候；页面不直接展示用户画像明细。

用户选择下方有「健康趋势」图表，会展示当前用户最近一段时间的睡眠评分和压力指数，并用虚线标记当前选择的数据日期。

健康数据也会按当前用户读取。同一天里，不同用户会有不同的睡眠评分、压力指数和基础状态，避免所有用户共用一份固定数据。

页面顶部「数据日期」也可以选择。切换日期后，睡眠评分、压力指数、基础状态和生成问候都会使用当前用户在该日期的数据。

输出区下方有「Agent 处理过程」日志，可以看到每次运行时 Agent 的核心链路：

- 感知 Perception：读取当前用户、日期、睡眠评分和压力指数。
- 思考/规划 Reasoning/Planning：根据健康数据判断基础状态，并决定沟通策略。
- 记忆 Memory：读取用户画像、习惯、偏好和历史压力触发因素。
- 行动 Action：生成晨间问候并模拟发送给用户。

如果没有设置 `DEEPSEEK_API_KEY`，Web 页面仍可运行，但会使用本地规则生成兜底问候。

## 后端接口

读取当前健康上下文：

```text
GET /api/context
```

也可以指定用户：

```text
GET /api/context?user_id=xiaoming
```

也可以同时指定用户和日期：

```text
GET /api/context?user_id=xiaoming&date=2026-06-20
```

读取某个用户可选的数据日期：

```text
GET /api/dates?user_id=xiaoming
```

读取某个用户的历史健康数据，用于前端趋势图：

```text
GET /api/history?user_id=xiaoming
```

读取用户列表：

```text
GET /api/users
```

读取默认 DeepSeek 配置，不返回密钥明文：

```text
GET /api/config
```

获取模型列表，透传到 DeepSeek `GET /models`：

```text
POST /api/models
```

请求体示例：

```json
{
  "config": {
    "base_url": "https://api.deepseek.com",
    "api_key": "你的 DeepSeek API Key"
  }
}
```

生成晨间问候：

```text
POST /api/greeting
```

`/api/greeting` 会优先将 OpenAI-compatible 请求体透传到 DeepSeek `POST /chat/completions`；如果缺少 Key 或 API 调用失败，会自动返回本地兜底结果。

接口响应中会包含 `agent_trace` 字段，用于展示 Agent 的处理过程日志。

请求体可传入当前用户：

```json
{
  "user_id": "linna",
  "date": "2026-06-20",
  "config": {
    "base_url": "https://api.deepseek.com",
    "api_key": "你的 DeepSeek API Key",
    "model": "deepseek-chat",
    "thinking": "disabled"
  }
}
```

## 健康状态判断规则

当前版本使用简单规则作为 MVP：

- 状态良好：`sleep_score >= 80` 且 `stress_level <= 40`
- 状态欠佳：`sleep_score < 60` 或 `stress_level >= 70`
- 状态一般：其他情况

## 用户画像配置

`user_profile.json` 示例：

```json
{
  "name": "小明",
  "age": 29,
  "city": "上海",
  "occupation": "产品经理",
  "communication_style": "gentle",
  "wake_up_time": "07:00",
  "work_start_time": "09:30",
  "preferred_reflection_focus": "能量管理",
  "health_goals": [
    "保持稳定作息",
    "降低工作压力",
    "每周运动3次"
  ],
  "morning_routine": [
    "喝一杯温水",
    "做10分钟拉伸",
    "确认今天最重要的一件事"
  ],
  "stress_triggers": [
    "连续会议",
    "临近项目截止日期",
    "睡眠不足"
  ],
  "support_preferences": {
    "likes": [
      "具体的小建议",
      "温和提醒",
      "正向鼓励"
    ],
    "avoid": [
      "强迫式打卡",
      "过度鸡血",
      "制造焦虑"
    ]
  }
}
```

当前脚本会使用这些字段：

- `name`：用于称呼用户。
- `communication_style`：控制语气，支持 `gentle`、`direct`、`encouraging`。
- `preferred_reflection_focus`：生成今天的关注方向。
- `morning_routine`：生成一个低成本晨间行动建议。

其他字段暂时作为画像记忆保留，方便后续扩展真实 Agent 逻辑。

## Agent 架构对应

- 感知 Perception：`get_yesterday_health_data()` 从 CSV 读取健康数据。
- 思考/规划 Reasoning/Planning：`analyze_health_status()` 根据数据判断基础状态。
- 行动 Action：`generate_greeting()` 生成问候并由 `main()` 打印到控制台。
- 记忆 Memory：`user_profile.json` 记录用户画像、偏好和日常习惯。

## 数据读取逻辑

程序会先根据当前 `user_id` 过滤 `sample_data.csv`，再优先读取系统日期的前一天数据。如果没有对应日期，会自动使用该用户最新的一条数据，保证示例可以直接运行。
