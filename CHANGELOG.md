# 二次开发变更日志 (Changelog)

本文档详细说明了本项目相对于原始 Open-AutoGLM 项目的所有改动和新增功能。

## 📋 目录

- [新增功能](#新增功能)
- [功能增强](#功能增强)
- [代码改进](#代码改进)
- [依赖更新](#依赖更新)
- [文件结构变化](#文件结构变化)
- [使用说明](#使用说明)

---

## 🆕 新增功能

### 1. 任务规划器 (Task Planner)

**文件**: `phone_agent/command_planner.py`

**功能描述**:
- 使用 LLM（如 Qwen）将复杂的自然语言任务自动拆解为多个子任务
- 支持多步骤任务的有序执行
- 提高复杂任务的执行成功率

**核心函数**:
- `plan_with_llm()`: 使用 LLM 进行任务拆解
- `run_multi_step()`: 执行多步骤任务

**使用示例**:
```python
from phone_agent.command_planner import run_multi_step

# 复杂任务会自动拆解为多个子任务
result = run_multi_step(agent, "打开微信寻找chz用户然后发送消息sb")
```

**工作原理**:
1. 将用户任务发送给规划 LLM
2. LLM 返回 JSON 格式的子任务列表
3. 按顺序执行每个子任务
4. 返回最终结果

**优势**:
- 提高复杂任务的执行准确性
- 减少单次任务过长导致的失败
- 支持任务分解和分步执行

---

### 2. OCR 文字定位功能

**文件**: `phone_agent/ocr/text_locator.py`

**功能描述**:
- 使用 PaddleOCR 识别屏幕上的文字
- 通过文字内容定位坐标，实现基于文字的点击操作
- 支持中文文字识别

**核心函数**:
- `find_text_center()`: 在截图中查找文字并返回中心坐标

**使用场景**:
- 当不知道按钮坐标时，可以通过文字内容点击
- 提高操作的鲁棒性，减少坐标依赖

**技术细节**:
- 使用 PaddleOCR 进行文字识别
- 支持中文识别（`lang="ch"`）
- 自动计算文字边界框的中心点
- 支持模糊匹配（包含匹配）

---

### 3. Tap_Text 动作类型

**文件**: `phone_agent/actions/handler.py` (新增 `_handle_tap_text()` 方法)

**功能描述**:
- 新增 `Tap_Text` 动作类型
- 通过文字内容而非坐标进行点击操作
- 自动回退机制：OCR 失败时使用备用坐标

**动作格式**:
```python
{
    "_metadata": "do",
    "action": "Tap_Text",
    "text": "搜索",  # 要点击的文字
    "element": [500, 200]  # 可选：备用坐标
}
```

**执行流程**:
1. 使用 OCR 在截图中查找文字
2. 找到文字后点击其中心点
3. 如果 OCR 失败，使用备用坐标（如果提供）
4. 如果都失败，返回错误信息

**优势**:
- 不依赖精确坐标
- 适配不同屏幕尺寸
- 提高操作成功率

---

## 🔧 功能增强

### 1. 截图文件管理优化

**文件**: 
- `phone_agent/adb/screenshot.py`
- `phone_agent/agent.py`

**改动说明**:
- `Screenshot` 类新增 `path` 字段，保存截图文件路径
- 截图文件不再立即删除，保留用于 OCR
- 在 OCR 使用后由 Agent 统一清理

**代码改动**:
```python
# 原项目：截图后立即删除
os.remove(temp_path)

# 本项目：保留文件路径，延迟删除
return Screenshot(
    base64_data=base64_data,
    width=width,
    height=height,
    path=temp_path  # 新增字段
)
```

**优势**:
- 支持 OCR 功能
- 减少重复截图
- 提高性能

---

### 2. 错误处理增强

**文件**: `phone_agent/agent.py`

**改动说明**:
- 增加了对异常 action 类型的检查
- 改进了调试输出的错误处理
- 防止模型输出异常导致程序崩溃

**代码改动**:
```python
# 防止模型输出异常导致 action 不是一个可序列化的 dict
if not isinstance(action, dict):
    action = finish(message=str(action))

# 改进调试输出
try:
    print(json.dumps(action, ensure_ascii=False, indent=2))
except TypeError as e:
    print(f"[WARN] Failed to serialize action for debug: {e}")
    print(str(action))
```

**优势**:
- 提高程序稳定性
- 更好的错误提示
- 防止异常崩溃

---

### 3. ActionHandler 增强

**文件**: `phone_agent/actions/handler.py`

**改动说明**:
- 新增 `Tap_Text` 动作处理器
- 新增 `get_screenshot_path()` 方法，用于获取截图路径
- 改进错误处理和回退机制

**新增方法**:
```python
def _handle_tap_text(self, action: dict, width: int, height: int) -> ActionResult:
    """Handle tap by text content using OCR."""
    # ... 实现细节
```

---

## 📝 代码改进

### 1. 截图路径管理

**改动位置**: 
- `phone_agent/agent.py` (第 149-150 行, 第 234-239 行)
- `phone_agent/adb/screenshot.py` (第 23 行, 第 77-78 行, 第 85 行)

**改动内容**:
- Agent 保存最后一张截图的路径
- ActionHandler 可以访问截图路径用于 OCR
- 执行完成后清理截图文件

---

### 2. 主程序集成

**文件**: `main.py`

**改动说明**:
- 导入 `run_multi_step` 函数
- 为后续集成任务规划功能做准备

**代码**:
```python
from phone_agent.command_planner import run_multi_step
```

---

## 📦 依赖更新

### 新增依赖

**文件**: `requirements.txt`

**新增内容**:
```
# Optional: OCR (lightweight, CPU-friendly)
paddlepaddle>=2.6.2,<3.0.0
paddleocr>=2.7.0
```

**说明**:
- PaddleOCR 是可选依赖，用于文字识别功能
- 如果不使用 OCR 功能，可以不安装
- 安装命令：`pip install paddleocr paddlepaddle`

---

## 📁 文件结构变化

### 新增文件

1. **`phone_agent/command_planner.py`** (172 行)
   - 任务规划器模块
   - 提供任务拆解和多步骤执行功能

2. **`phone_agent/ocr/__init__.py`**
   - OCR 模块初始化文件

3. **`phone_agent/ocr/text_locator.py`** (92 行)
   - OCR 文字定位实现
   - 使用 PaddleOCR 进行文字识别

4. **`examples/demo_thinking.py`** (65 行)
   - 演示 thinking 输出的示例脚本
   - 展示 verbose 模式下的详细输出

### 修改文件

1. **`phone_agent/agent.py`**
   - 新增 `_last_screenshot_path` 属性
   - 改进错误处理
   - 添加截图文件清理逻辑

2. **`phone_agent/actions/handler.py`**
   - 新增 `_handle_tap_text()` 方法
   - 新增 `get_screenshot_path()` 方法
   - 在 `_get_handler()` 中注册 `Tap_Text` 动作

3. **`phone_agent/adb/screenshot.py`**
   - `Screenshot` 类新增 `path` 字段
   - 修改截图清理逻辑（延迟删除）

4. **`main.py`**
   - 导入 `run_multi_step` 函数

5. **`requirements.txt`**
   - 添加 PaddleOCR 相关依赖

---

## 🚀 使用说明

### 1. 安装 OCR 依赖（可选）

如果使用 OCR 功能，需要安装 PaddleOCR：

```bash
pip install paddleocr paddlepaddle
```

### 2. 使用任务规划器

```python
from phone_agent import PhoneAgent
from phone_agent.command_planner import run_multi_step
from phone_agent.model import ModelConfig

# 创建 Agent
model_config = ModelConfig(
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    api_key="your-api-key",
    model_name="qwen-plus"
)
agent = PhoneAgent(model_config=model_config)

# 使用任务规划器执行复杂任务
result = run_multi_step(agent, "打开微信寻找chz用户然后发送消息sb")
```

### 3. 使用 OCR 文字定位

OCR 功能会自动在 `Tap_Text` 动作中使用：

```python
# 模型可以输出 Tap_Text 动作
{
    "_metadata": "do",
    "action": "Tap_Text",
    "text": "搜索"  # 通过文字定位并点击
}
```

### 4. 查看思考过程

运行演示脚本查看详细的思考过程：

```bash
python examples/demo_thinking.py
```

---

## 🔄 兼容性说明

### 向后兼容

- ✅ 所有原有功能保持不变
- ✅ 原有 API 接口完全兼容
- ✅ 不安装 OCR 依赖时，核心功能正常工作
- ✅ 原有动作类型（Tap, Swipe 等）完全支持

### 可选功能

- OCR 功能是可选的，不安装 PaddleOCR 不影响核心功能
- 任务规划器是可选的，可以直接使用 `agent.run()` 执行任务

---

## 📊 性能影响

### 正面影响

1. **任务规划器**:
   - 提高复杂任务的执行成功率
   - 减少单次任务过长导致的失败

2. **OCR 功能**:
   - 减少对精确坐标的依赖
   - 提高操作的鲁棒性

### 性能开销

1. **OCR 处理**:
   - 每次 OCR 识别需要额外时间（约 0.5-2 秒）
   - 仅在使用 `Tap_Text` 动作时触发

2. **任务规划**:
   - 需要额外的 LLM API 调用
   - 仅在使用 `run_multi_step()` 时触发

---

## 🐛 已知问题

1. **OCR 识别准确率**:
   - 在某些复杂界面可能识别失败
   - 建议提供备用坐标作为回退

2. **任务规划**:
   - 依赖 LLM 的拆解质量
   - 如果拆解失败，会回退为单步执行

---

## 🔮 未来计划

- [ ] 优化 OCR 识别准确率
- [ ] 支持更多 OCR 引擎（如 EasyOCR）
- [ ] 改进任务规划的提示词
- [ ] 添加任务规划缓存机制
- [ ] 支持任务执行状态保存和恢复

---

## 📄 许可证

本项目保持与原项目相同的许可证。

---

## 🙏 致谢

- 感谢原始 Open-AutoGLM 项目的贡献者
- 感谢 PaddleOCR 团队提供的优秀 OCR 工具

---

## 📞 联系方式

如有问题或建议，请通过以下方式联系：
- 提交 Issue
- 提交 Pull Request

---

**最后更新**: 2025年1月

