# phone_agent/agent.py 详细代码讲解

## 📋 文件概览

这是整个项目的**核心文件**，实现了 PhoneAgent 类，负责协调整个自动化流程。

---

## 1️⃣ 导入和依赖（第 1-13 行）

```python
"""Main PhoneAgent class for orchestrating phone automation."""

import json
import traceback
from dataclasses import dataclass
from typing import Any, Callable

from phone_agent.actions import ActionHandler
from phone_agent.actions.handler import do, finish, parse_action
from phone_agent.adb import get_current_app, get_screenshot
from phone_agent.config import get_messages, get_system_prompt
from phone_agent.model import ModelClient, ModelConfig
from phone_agent.model.client import MessageBuilder
```

**导入说明：**
- `json`: 用于格式化输出动作字典
- `traceback`: 用于打印错误堆栈（调试模式）
- `dataclass`: 定义配置类和结果类
- `ActionHandler`: 动作执行器，负责执行 AI 输出的动作
- `do, finish, parse_action`: 动作解析和创建辅助函数
- `get_current_app, get_screenshot`: ADB 工具，获取屏幕状态
- `get_messages, get_system_prompt`: 配置管理，获取提示词
- `ModelClient, ModelConfig`: AI 模型客户端
- `MessageBuilder`: 消息构建工具

---

## 2️⃣ AgentConfig 配置类（第 16-28 行）

```python
@dataclass
class AgentConfig:
    """Configuration for the PhoneAgent."""

    max_steps: int = 100
    device_id: str | None = None
    lang: str = "cn"
    system_prompt: str | None = None
    verbose: bool = True

    def __post_init__(self):
        if self.system_prompt is None:
            self.system_prompt = get_system_prompt(self.lang)
```

**配置项说明：**
- `max_steps`: 最大执行步数，防止无限循环（默认 100）
- `device_id`: ADB 设备 ID，支持多设备（None 表示自动检测）
- `lang`: 语言选择，"cn" 或 "en"
- `system_prompt`: 系统提示词（None 时自动根据语言加载）
- `verbose`: 是否打印详细过程（调试用）

**`__post_init__` 方法：**
- 如果未指定系统提示词，根据语言自动加载
- 确保每个 Agent 都有有效的系统提示词

---

## 3️⃣ StepResult 结果类（第 31-39 行）

```python
@dataclass
class StepResult:
    """Result of a single agent step."""

    success: bool
    finished: bool
    action: dict[str, Any] | None
    thinking: str
    message: str | None = None
```

**字段说明：**
- `success`: 步骤是否成功执行
- `finished`: 任务是否完成
- `action`: 执行的动作字典（包含动作类型和参数）
- `thinking`: AI 的思考过程（用于调试和展示）
- `message`: 完成消息或错误消息

**用途：**
- 封装单步执行的结果
- 便于调试和状态检查
- 支持 `step()` 方法返回详细信息

---

## 4️⃣ PhoneAgent 类初始化（第 64-82 行）

```python
def __init__(
    self,
    model_config: ModelConfig | None = None,
    agent_config: AgentConfig | None = None,
    confirmation_callback: Callable[[str], bool] | None = None,
    takeover_callback: Callable[[str], None] | None = None,
):
    self.model_config = model_config or ModelConfig()
    self.agent_config = agent_config or AgentConfig()

    self.model_client = ModelClient(self.model_config)
    self.action_handler = ActionHandler(
        device_id=self.agent_config.device_id,
        confirmation_callback=confirmation_callback,
        takeover_callback=takeover_callback,
    )

    self._context: list[dict[str, Any]] = []
    self._step_count = 0
```

**初始化流程：**

1. **配置处理**：
   - 如果未提供配置，使用默认值
   - `model_config`: 模型 API 地址、模型名称等
   - `agent_config`: Agent 行为配置

2. **核心组件创建**：
   - `model_client`: 负责与 AI 模型通信
   - `action_handler`: 负责执行动作（点击、输入等）

3. **状态初始化**：
   - `_context`: 对话上下文列表（保存所有消息）
   - `_step_count`: 执行步数计数器

**回调函数：**
- `confirmation_callback`: 敏感操作确认（如支付、删除）
- `takeover_callback`: 人工接管（如登录、验证码）

---

## 5️⃣ run() 方法 - 完整任务执行（第 84-110 行）

```python
def run(self, task: str) -> str:
    """
    Run the agent to complete a task.

    Args:
        task: Natural language description of the task.

    Returns:
        Final message from the agent.
    """
    self._context = []
    self._step_count = 0

    # First step with user prompt
    result = self._execute_step(task, is_first=True)

    if result.finished:
        return result.message or "Task completed"

    # Continue until finished or max steps reached
    while self._step_count < self.agent_config.max_steps:
        result = self._execute_step(is_first=False)

        if result.finished:
            return result.message or "Task completed"

    return "Max steps reached"
```

**执行流程：**

```
1. 重置状态
   ├── 清空上下文（_context = []）
   └── 重置步数（_step_count = 0）

2. 执行第一步
   ├── 传入用户任务
   ├── is_first=True（首次执行）
   └── 可能直接完成（简单任务）

3. 循环执行
   ├── 检查步数限制
   ├── 执行下一步（is_first=False）
   └── 检查是否完成

4. 返回结果
   ├── 正常完成 → 返回完成消息
   └── 达到最大步数 → 返回 "Max steps reached"
```

**设计要点：**
- 自动重置状态，支持多次调用
- 首次和后续步骤区分处理
- 防止无限循环（max_steps 限制）

---

## 6️⃣ step() 方法 - 单步执行（第 112-129 行）

```python
def step(self, task: str | None = None) -> StepResult:
    """
    Execute a single step of the agent.

    Useful for manual control or debugging.

    Args:
        task: Task description (only needed for first step).

    Returns:
        StepResult with step details.
    """
    is_first = len(self._context) == 0

    if is_first and not task:
        raise ValueError("Task is required for the first step")

    return self._execute_step(task, is_first)
```

**用途：**
- **调试模式**：逐步执行，观察每步结果
- **手动控制**：可以干预执行流程
- **状态检查**：查看每步的思考和动作

**使用示例：**
```python
agent = PhoneAgent(...)

# 第一步
result = agent.step("打开微信")
print(f"思考: {result.thinking}")
print(f"动作: {result.action}")

# 后续步骤
while not result.finished:
    result = agent.step()
    print(f"步骤 {agent.step_count}: {result.action}")
```

---

## 7️⃣ _execute_step() 方法 - 核心执行逻辑（第 136-243 行）

这是整个 Agent 的**核心方法**，实现了 ReAct 循环。

### 7.1 步骤 1：捕获屏幕状态（第 140-144 行）

```python
self._step_count += 1

# Capture current screen state
screenshot = get_screenshot(self.agent_config.device_id)
current_app = get_current_app(self.agent_config.device_id)
```

**功能：**
- 增加步数计数
- 获取屏幕截图（base64 编码的 PNG）
- 获取当前应用名称（如 "微信"、"System Home"）

**返回的 Screenshot 对象：**
```python
Screenshot(
    base64_data: str,      # base64 编码的图片
    width: int,            # 屏幕宽度（像素）
    height: int,           # 屏幕高度（像素）
    is_sensitive: bool     # 是否为敏感页面（支付/银行）
)
```

---

### 7.2 步骤 2：构建消息上下文（第 146-168 行）

```python
# Build messages
if is_first:
    # 首次执行：添加系统提示词和用户任务
    self._context.append(
        MessageBuilder.create_system_message(self.agent_config.system_prompt)
    )

    screen_info = MessageBuilder.build_screen_info(current_app)
    text_content = f"{user_prompt}\n\n{screen_info}"

    self._context.append(
        MessageBuilder.create_user_message(
            text=text_content, image_base64=screenshot.base64_data
        )
    )
else:
    # 后续执行：只添加屏幕信息
    screen_info = MessageBuilder.build_screen_info(current_app)
    text_content = f"** Screen Info **\n\n{screen_info}"

    self._context.append(
        MessageBuilder.create_user_message(
            text=text_content, image_base64=screenshot.base64_data
        )
    )
```

**首次执行的消息结构：**
```json
[
  {
    "role": "system",
    "content": "你是一个手机自动化助手..."
  },
  {
    "role": "user",
    "content": [
      {
        "type": "image_url",
        "image_url": {"url": "data:image/png;base64,..."}
      },
      {
        "type": "text",
        "text": "打开小红书搜索美食\n\n{\"current_app\": \"System Home\"}"
      }
    ]
  }
]
```

**后续执行的消息结构：**
```json
[
  ... (之前的消息)
  {
    "role": "user",
    "content": [
      {"type": "image_url", ...},
      {"type": "text", "text": "** Screen Info **\n\n{\"current_app\": \"小红书\"}"}
    ]
  }
]
```

**设计要点：**
- 首次包含完整任务描述
- 后续只提供屏幕状态更新
- 图片以 base64 嵌入消息

---

### 7.3 步骤 3：调用 AI 模型（第 170-182 行）

```python
# Get model response
try:
    response = self.model_client.request(self._context)
except Exception as e:
    if self.agent_config.verbose:
        traceback.print_exc()
    return StepResult(
        success=False,
        finished=True,
        action=None,
        thinking="",
        message=f"Model error: {e}",
    )
```

**模型请求：**
- 发送完整的对话上下文（包含历史）
- 模型返回 `ModelResponse` 对象：
  ```python
  ModelResponse(
      thinking: str,    # AI 的思考过程
      action: str,      # 动作字符串（如 "do(action='Tap', ...)"）
      raw_content: str  # 原始响应
  )
  ```

**错误处理：**
- 捕获所有异常（网络错误、模型错误等）
- 在 verbose 模式下打印堆栈
- 返回错误结果，终止执行

---

### 7.4 步骤 4：解析动作（第 184-190 行）

```python
# Parse action from response
try:
    action = parse_action(response.action)
except ValueError:
    if self.agent_config.verbose:
        traceback.print_exc()
    action = finish(message=response.action)
```

**动作解析：**
- `parse_action()` 将字符串转换为动作字典
- 模型输出格式：
  - `do(action="Tap", element=[500, 200])`
  - `finish(message="任务完成")`

**解析后的动作字典：**
```python
{
    "_metadata": "do",      # 动作类型标识
    "action": "Tap",        # 动作名称
    "element": [500, 200]   # 动作参数
}
```

**错误处理：**
- 如果解析失败，转换为 `finish` 动作
- 将原始响应作为完成消息

---

### 7.5 步骤 5：打印调试信息（第 192-202 行）

```python
if self.agent_config.verbose:
    # Print thinking process
    msgs = get_messages(self.agent_config.lang)
    print("\n" + "=" * 50)
    print(f"💭 {msgs['thinking']}:")
    print("-" * 50)
    print(response.thinking)
    print("-" * 50)
    print(f"🎯 {msgs['action']}:")
    print(json.dumps(action, ensure_ascii=False, indent=2))
    print("=" * 50 + "\n")
```

**输出示例：**
```
==================================================
💭 思考过程:
--------------------------------------------------
当前在系统桌面，需要先启动小红书应用
--------------------------------------------------
🎯 执行动作:
{
  "_metadata": "do",
  "action": "Launch",
  "app": "小红书"
}
==================================================
```

**用途：**
- 实时观察 AI 的思考过程
- 调试动作执行
- 理解 AI 的决策逻辑

---

### 7.6 步骤 6：移除图片节省空间（第 204-205 行）

```python
# Remove image from context to save space
self._context[-1] = MessageBuilder.remove_images_from_message(self._context[-1])
```

**优化策略：**
- 图片占用大量 token
- 执行后移除图片，只保留文本
- 节省 API 调用成本
- 保留对话历史结构

**移除后的消息：**
```json
{
  "role": "user",
  "content": [
    {
      "type": "text",
      "text": "** Screen Info **\n\n{\"current_app\": \"小红书\"}"
    }
  ]
}
```

---

### 7.7 步骤 7：执行动作（第 207-217 行）

```python
# Execute action
try:
    result = self.action_handler.execute(
        action, screenshot.width, screenshot.height
    )
except Exception as e:
    if self.agent_config.verbose:
        traceback.print_exc()
    result = self.action_handler.execute(
        finish(message=str(e)), screenshot.width, screenshot.height
    )
```

**执行流程：**
1. 调用 `ActionHandler.execute()`
2. 传入动作字典和屏幕尺寸（用于坐标转换）
3. 返回 `ActionResult` 对象

**ActionResult 结构：**
```python
ActionResult(
    success: bool,           # 是否成功
    should_finish: bool,    # 是否应该结束
    message: str | None,    # 结果消息
    requires_confirmation: bool  # 是否需要确认
)
```

**错误处理：**
- 捕获执行异常
- 转换为 `finish` 动作，终止执行
- 在 verbose 模式下打印错误

---

### 7.8 步骤 8：更新上下文（第 219-224 行）

```python
# Add assistant response to context
self._context.append(
    MessageBuilder.create_assistant_message(
        f"<think>{response.thinking}</think><answer>{response.action}</answer>"
    )
)
```

**添加助手回复：**
- 保存 AI 的思考和动作到上下文
- 格式：`<think>...</think><answer>...</answer>`
- 供后续步骤参考

**完整的上下文示例：**
```json
[
  {"role": "system", "content": "..."},
  {"role": "user", "content": "打开小红书..."},
  {"role": "assistant", "content": "<think>需要启动应用</think><answer>do(action='Launch', app='小红书')</answer>"},
  {"role": "user", "content": "** Screen Info **\n\n{\"current_app\": \"小红书\"}"},
  ...
]
```

---

### 7.9 步骤 9：检查完成状态（第 226-235 行）

```python
# Check if finished
finished = action.get("_metadata") == "finish" or result.should_finish

if finished and self.agent_config.verbose:
    msgs = get_messages(self.agent_config.lang)
    print("\n" + "🎉 " + "=" * 48)
    print(
        f"✅ {msgs['task_completed']}: {result.message or action.get('message', msgs['done'])}"
    )
    print("=" * 50 + "\n")
```

**完成判断：**
- 动作类型为 `finish`
- 或执行结果要求结束（`should_finish=True`）

**完成输出示例：**
```
🎉 ================================================
✅ 任务完成: 已成功搜索美食攻略
==================================================
```

---

### 7.10 步骤 10：返回结果（第 237-243 行）

```python
return StepResult(
    success=result.success,
    finished=finished,
    action=action,
    thinking=response.thinking,
    message=result.message or action.get("message"),
)
```

**返回的 StepResult：**
- `success`: 步骤是否成功
- `finished`: 任务是否完成
- `action`: 执行的动作
- `thinking`: AI 的思考过程
- `message`: 完成消息或错误消息

---

## 8️⃣ 辅助方法

### 8.1 reset() 方法（第 131-134 行）

```python
def reset(self) -> None:
    """Reset the agent state for a new task."""
    self._context = []
    self._step_count = 0
```

**用途：**
- 重置 Agent 状态
- 清空对话上下文
- 重置步数计数
- 准备执行新任务

**使用场景：**
- 交互模式中，每个任务后重置
- 批量任务执行

---

### 8.2 context 属性（第 245-248 行）

```python
@property
def context(self) -> list[dict[str, Any]]:
    """Get the current conversation context."""
    return self._context.copy()
```

**用途：**
- 获取当前对话上下文
- 返回副本，防止外部修改
- 用于调试和分析

---

### 8.3 step_count 属性（第 250-253 行）

```python
@property
def step_count(self) -> int:
    """Get the current step count."""
    return self._step_count
```

**用途：**
- 获取当前执行步数
- 用于调试和监控
- 判断是否接近最大步数

---

## 🔄 完整执行流程图

```
用户调用 agent.run("打开小红书搜索美食")
    ↓
重置状态（_context=[], _step_count=0）
    ↓
┌─────────────────────────────────────────┐
│ _execute_step(task, is_first=True)       │
│                                          │
│ 1. 截图 + 获取当前应用                    │
│ 2. 构建消息（系统提示词 + 任务 + 截图）   │
│ 3. 调用模型 → ModelResponse              │
│ 4. 解析动作 → action 字典                │
│ 5. 打印调试信息（verbose 模式）           │
│ 6. 移除图片节省空间                       │
│ 7. 执行动作 → ActionResult               │
│ 8. 更新上下文（添加助手回复）              │
│ 9. 检查完成状态                           │
│ 10. 返回 StepResult                      │
└─────────────────────────────────────────┘
    ↓
检查是否完成
    ├── 完成 → 返回消息
    └── 未完成 → 继续循环
    ↓
┌─────────────────────────────────────────┐
│ _execute_step(is_first=False)          │
│ （重复上述流程，但只添加屏幕信息）        │
└─────────────────────────────────────────┘
    ↓
... 循环直到完成或达到最大步数 ...
```

---

## 💡 关键设计模式

### 1. ReAct 模式（Reasoning + Acting）
- **观察（Observe）**：截图获取屏幕状态
- **思考（Think）**：AI 模型分析并规划
- **行动（Act）**：执行具体操作
- **循环**：重复直到完成

### 2. 上下文管理
- 保存完整对话历史
- 移除图片节省空间
- 支持多轮交互

### 3. 错误恢复
- 模型错误 → 返回错误信息
- 动作解析失败 → 转换为 finish
- 动作执行异常 → 捕获并处理

### 4. 状态管理
- `_context`: 对话上下文
- `_step_count`: 执行步数
- 支持重置和查询

---

## 🎯 学习要点总结

1. **核心循环**：`_execute_step()` 实现了完整的 ReAct 循环
2. **消息构建**：首次和后续步骤的消息结构不同
3. **上下文优化**：执行后移除图片，节省 token
4. **错误处理**：多层错误捕获和恢复机制
5. **调试支持**：verbose 模式、step() 方法、context 属性

---

## 📝 实践建议

1. **理解流程**：先理解 `_execute_step()` 的完整流程
2. **观察输出**：使用 verbose 模式观察每步执行
3. **单步调试**：使用 `step()` 方法逐步执行
4. **查看上下文**：使用 `context` 属性查看对话历史
5. **修改配置**：尝试不同的 max_steps、verbose 等参数

