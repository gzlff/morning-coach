const CONFIG_STORAGE_KEY = "morning_coach_deepseek_config";

const state = {
  context: null,
  users: [],
  selectedUserId: "",
  selectedDate: "",
  dates: [],
  history: [],
  chart: null,
  config: {
    base_url: "https://api.deepseek.com",
    api_key: "",
    model: "deepseek-chat",
    thinking: "disabled",
    ...loadStoredConfig(),
  },
};

const $ = (id) => document.getElementById(id);

function loadStoredConfig() {
  try {
    const raw = window.localStorage.getItem(CONFIG_STORAGE_KEY);
    if (!raw) {
      return {};
    }

    const stored = JSON.parse(raw);
    return {
      base_url: typeof stored.base_url === "string" ? stored.base_url : undefined,
      api_key: typeof stored.api_key === "string" ? stored.api_key : undefined,
      model: typeof stored.model === "string" ? stored.model : undefined,
      thinking: typeof stored.thinking === "string" ? stored.thinking : undefined,
    };
  } catch (error) {
    return {};
  }
}

function saveConfigToStorage() {
  window.localStorage.setItem(CONFIG_STORAGE_KEY, JSON.stringify(state.config));
}

async function readJson(response) {
  const text = await response.text();
  try {
    return text ? JSON.parse(text) : {};
  } catch (error) {
    const preview = text.slice(0, 80).replace(/\s+/g, " ");
    throw new Error(`接口没有返回 JSON：${preview}`);
  }
}

function setBadge(source) {
  const badge = $("sourceBadge");
  if (source === "deepseek") {
    badge.textContent = "DeepSeek";
    badge.dataset.source = "deepseek";
  } else if (source === "local_fallback") {
    badge.textContent = "本地兜底";
    badge.dataset.source = "local";
  } else {
    badge.textContent = "待生成";
    badge.dataset.source = "idle";
  }
}

function renderUsers(users) {
  state.users = users;
  const select = $("userSelect");
  select.innerHTML = "";

  for (const user of users) {
    const option = document.createElement("option");
    option.value = user.user_id;
    option.textContent = user.name || user.user_id;
    select.appendChild(option);
  }

  if (users.length > 0) {
    state.selectedUserId = state.selectedUserId || users[0].user_id;
    select.value = state.selectedUserId;
  }
}

function renderDates(dates) {
  state.dates = dates;
  const select = $("dateSelect");
  select.innerHTML = "";

  for (const date of dates) {
    const option = document.createElement("option");
    option.value = date;
    option.textContent = date;
    select.appendChild(option);
  }

  if (dates.length > 0) {
    state.selectedDate = dates.includes(state.selectedDate)
      ? state.selectedDate
      : dates[dates.length - 1];
    select.value = state.selectedDate;
  }
}

function renderContext(context) {
  state.context = context;
  const health = context.health_data;
  const profile = context.user_profile;
  state.selectedUserId = profile.user_id || state.selectedUserId;
  state.selectedDate = health.date || state.selectedDate;
  $("userSelect").value = state.selectedUserId;
  $("dateSelect").value = state.selectedDate;

  $("sleepScore").textContent = health.sleep_score;
  $("stressLevel").textContent = health.stress_level;
  $("baselineStatus").textContent = context.baseline_status;
  renderHealthChart();
  renderAgentTrace(context.agent_trace || []);
}

function getVisibleHistory() {
  if (state.history.length <= 30) {
    return state.history;
  }

  const selectedIndex = state.history.findIndex(
    (item) => item.date === state.selectedDate,
  );
  if (selectedIndex < 0) {
    return state.history.slice(-30);
  }

  const start = Math.max(0, selectedIndex - 29);
  return state.history.slice(start, selectedIndex + 1);
}

function renderHealthChart() {
  const chartEl = $("healthChart");
  const statusEl = $("chartStatus");
  if (!chartEl || !statusEl) {
    return;
  }

  if (!window.echarts) {
    statusEl.textContent = "图表库加载中";
    chartEl.innerHTML = '<div class="chart-fallback">图表资源加载中</div>';
    return;
  }

  if (!state.history.length) {
    statusEl.textContent = "暂无数据";
    chartEl.innerHTML = '<div class="chart-fallback">暂无趋势数据</div>';
    return;
  }

  if (!state.chart) {
    state.chart = window.echarts.init(chartEl, null, { renderer: "canvas" });
    window.addEventListener("resize", () => state.chart?.resize());
  }

  const visibleHistory = getVisibleHistory();
  const dates = visibleHistory.map((item) => item.date);
  const selectedDate = state.selectedDate || dates.at(-1);
  const selectedRecord = visibleHistory.find((item) => item.date === selectedDate);
  const sleepData = visibleHistory.map((item) => item.sleep_score);
  const stressData = visibleHistory.map((item) => item.stress_level);

  statusEl.textContent = `${visibleHistory.length} 天 · ${selectedDate || "-"}`;
  state.chart.setOption(
    {
      color: ["#226653", "#a64038"],
      animationDuration: 600,
      animationEasing: "cubicOut",
      grid: {
        left: 8,
        right: 8,
        top: 42,
        bottom: 22,
        containLabel: true,
      },
      legend: {
        top: 4,
        right: 0,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: {
          color: "#6f746f",
          fontSize: 12,
        },
      },
      tooltip: {
        trigger: "axis",
        axisPointer: {
          type: "line",
          lineStyle: {
            color: "rgba(34, 102, 83, 0.28)",
            width: 1,
          },
        },
        backgroundColor: "rgba(251, 250, 247, 0.94)",
        borderColor: "rgba(23, 26, 29, 0.1)",
        textStyle: {
          color: "#171a1d",
          fontSize: 12,
        },
        extraCssText:
          "box-shadow:0 8px 24px rgba(23,26,29,.12);border-radius:8px;backdrop-filter:blur(12px);",
      },
      xAxis: {
        type: "category",
        boundaryGap: false,
        data: dates,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: "rgba(23, 26, 29, 0.12)" } },
        axisLabel: {
          color: "#6f746f",
          fontSize: 11,
          formatter(value) {
            return value.slice(5);
          },
        },
      },
      yAxis: {
        type: "value",
        min: 0,
        max: 100,
        splitNumber: 4,
        axisLabel: {
          color: "#6f746f",
          fontSize: 11,
        },
        splitLine: {
          lineStyle: {
            color: "rgba(23, 26, 29, 0.08)",
          },
        },
      },
      series: [
        {
          name: "睡眠评分",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: 5,
          lineStyle: { width: 3 },
          areaStyle: {
            color: {
              type: "linear",
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: "rgba(34, 102, 83, 0.24)" },
                { offset: 1, color: "rgba(34, 102, 83, 0.02)" },
              ],
            },
          },
          markPoint: selectedRecord
            ? {
                symbol: "circle",
                symbolSize: 12,
                data: [
                  {
                    name: "当前日期",
                    coord: [selectedDate, selectedRecord.sleep_score],
                    itemStyle: { color: "#226653" },
                  },
                ],
              }
            : undefined,
          data: sleepData,
        },
        {
          name: "压力指数",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: 5,
          lineStyle: { width: 3 },
          areaStyle: {
            color: {
              type: "linear",
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: "rgba(166, 64, 56, 0.2)" },
                { offset: 1, color: "rgba(166, 64, 56, 0.02)" },
              ],
            },
          },
          markLine: {
            symbol: "none",
            label: { show: false },
            lineStyle: {
              color: "rgba(138, 100, 31, 0.42)",
              type: "dashed",
              width: 1,
            },
            data: selectedDate ? [{ xAxis: selectedDate }] : [],
          },
          data: stressData,
        },
      ],
    },
    true,
  );
}

function renderAgentTrace(traceItems) {
  const list = $("agentTrace");
  list.innerHTML = "";

  for (const item of traceItems) {
    const entry = document.createElement("li");
    entry.className = "trace-item";

    const stage = document.createElement("span");
    stage.className = "trace-stage";
    stage.textContent = item.stage || "Agent";

    const title = document.createElement("strong");
    title.textContent = item.title || "-";

    const detail = document.createElement("p");
    detail.textContent = item.detail || "";

    entry.append(stage, title, detail);
    list.appendChild(entry);
  }

  if (traceItems.length === 0) {
    const empty = document.createElement("li");
    empty.className = "trace-item";
    empty.textContent = "暂无日志。";
    list.appendChild(empty);
  }
}

function getConfigFromForm() {
  return {
    base_url: $("baseUrlInput").value.trim(),
    api_key: $("apiKeyInput").value.trim(),
    model: $("modelInput").value.trim(),
    thinking: $("thinkingSelect").value,
  };
}

function renderConfigForm() {
  $("baseUrlInput").value = state.config.base_url;
  $("apiKeyInput").value = state.config.api_key;
  $("modelInput").value = state.config.model;
  $("thinkingSelect").value = state.config.thinking;
}

function applyConfigFromForm() {
  state.config = getConfigFromForm();
  saveConfigToStorage();
  $("configMessage").textContent = "已保存到当前浏览器。";
}

function openConfig() {
  renderConfigForm();
  $("configModal").hidden = false;
  $("baseUrlInput").focus();
}

function closeConfig() {
  $("configModal").hidden = true;
}

async function loadUsers() {
  const response = await fetch("/api/users");
  const result = await readJson(response);
  if (!response.ok) {
    throw new Error(result.error || "读取用户列表失败");
  }
  renderUsers(result.users || []);
}

async function loadDates() {
  const query = state.selectedUserId
    ? `?user_id=${encodeURIComponent(state.selectedUserId)}`
    : "";
  const response = await fetch(`/api/dates${query}`);
  const result = await readJson(response);
  if (!response.ok) {
    throw new Error(result.error || "读取日期列表失败");
  }
  renderDates(result.dates || []);
}

async function loadHistory() {
  const query = state.selectedUserId
    ? `?user_id=${encodeURIComponent(state.selectedUserId)}`
    : "";
  const response = await fetch(`/api/history${query}`);
  const result = await readJson(response);
  if (!response.ok) {
    throw new Error(result.error || "读取趋势数据失败");
  }
  state.history = result.records || [];
  renderHealthChart();
}

async function loadDefaultConfig() {
  const response = await fetch("/api/config");
  if (!response.ok) {
    return;
  }
  const config = await readJson(response);
  state.config = {
    ...state.config,
    base_url: config.base_url || state.config.base_url,
    model: config.model || state.config.model,
    thinking: config.thinking || state.config.thinking,
    ...loadStoredConfig(),
  };
  if (config.has_env_api_key) {
    $("configMessage").textContent = "已检测到服务端环境变量 API Key。";
  }
  renderConfigForm();
}

async function loadContext() {
  const params = new URLSearchParams();
  if (state.selectedUserId) {
    params.set("user_id", state.selectedUserId);
  }
  if (state.selectedDate) {
    params.set("date", state.selectedDate);
  }
  const query = params.toString() ? `?${params.toString()}` : "";
  const response = await fetch(`/api/context${query}`);
  const result = await readJson(response);
  if (!response.ok) {
    throw new Error(result.error || "读取上下文失败");
  }
  renderContext(result);
}

function fillModelOptions(modelsResponse) {
  const select = $("modelSelect");
  select.innerHTML = "";
  const models = Array.isArray(modelsResponse.data) ? modelsResponse.data : [];
  if (models.length === 0) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "没有返回模型";
    select.appendChild(option);
    return;
  }

  for (const model of models) {
    const id = model.id || model.model || String(model);
    const option = document.createElement("option");
    option.value = id;
    option.textContent = id;
    select.appendChild(option);
  }

  const currentModel = $("modelInput").value.trim();
  const modelIds = models.map((model) => model.id || model.model || String(model));
  select.value = modelIds.includes(currentModel) ? currentModel : modelIds[0];
  $("modelInput").value = select.value;
}

async function refreshModels() {
  applyConfigFromForm();
  const button = $("refreshModelsBtn");
  button.disabled = true;
  button.textContent = "获取中";
  $("configMessage").textContent = "正在获取模型列表...";

  try {
    const response = await fetch("/api/models", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ config: state.config }),
    });
    const result = await readJson(response);
    if (!response.ok) {
      throw new Error(result.error || "获取模型失败");
    }
    fillModelOptions(result);
    $("configMessage").textContent = "模型列表已更新。";
  } catch (error) {
    $("configMessage").textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "获取模型";
  }
}

async function generateGreeting() {
  const button = $("generateBtn");
  const warning = $("warningText");
  applyConfigFromForm();
  button.disabled = true;
  button.textContent = "生成中";
  warning.hidden = true;

  try {
    const response = await fetch("/api/greeting", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_id: state.selectedUserId,
        date: state.selectedDate,
        config: state.config,
      }),
    });
    const result = await readJson(response);
    if (!response.ok) {
      throw new Error(result.error || "生成失败");
    }
    renderContext(result);
    $("greetingOutput").textContent = result.greeting;
    setBadge(result.source);
    if (result.warning) {
      warning.textContent = result.warning;
      warning.hidden = false;
    }
  } catch (error) {
    warning.textContent = error.message;
    warning.hidden = false;
  } finally {
    button.disabled = false;
    button.textContent = "生成";
  }
}

$("configBtn").addEventListener("click", openConfig);
$("closeConfigBtn").addEventListener("click", closeConfig);
$("configBackdrop").addEventListener("click", closeConfig);
$("saveConfigBtn").addEventListener("click", () => {
  applyConfigFromForm();
  closeConfig();
});
$("refreshModelsBtn").addEventListener("click", refreshModels);
$("modelSelect").addEventListener("change", (event) => {
  $("modelInput").value = event.target.value;
});
$("userSelect").addEventListener("change", async (event) => {
  state.selectedUserId = event.target.value;
  state.selectedDate = "";
  setBadge();
  $("greetingOutput").textContent = "点击生成。";
  $("warningText").hidden = true;
  await loadDates();
  await loadHistory();
  await loadContext();
});
$("dateSelect").addEventListener("change", async (event) => {
  state.selectedDate = event.target.value;
  setBadge();
  $("greetingOutput").textContent = "点击生成。";
  $("warningText").hidden = true;
  await loadContext();
});
$("generateBtn").addEventListener("click", generateGreeting);

Promise.all([loadDefaultConfig(), loadUsers()])
  .then(loadDates)
  .then(loadHistory)
  .then(loadContext)
  .catch((error) => {
    $("greetingOutput").textContent = error.message;
  });
