我是一个学生，电脑和服务器都没资源支持微调的模型，所以自己二次开发，支持普通大模型就可以使用了版本帮助大家学习使用 


# 与原项目的差异说明

本文档简要说明本项目相对于原始 [Open-AutoGLM](https://github.com/zai-org/Open-AutoGLM) 项目的核心差异。

## 🎯 核心差异概览

| 功能模块 | 原项目 | 本项目 | 状态 |
|---------|--------|--------|------|
| 任务规划 | ❌ 不支持 | ✅ 支持 | 🆕 新增 |
| OCR 文字定位 | ❌ 不支持 | ✅ 支持 | 🆕 新增 |
| Tap_Text 动作 | ❌ 不支持 | ✅ 支持 | 🆕 新增 |
| 截图文件管理 | 立即删除 | 延迟删除 | 🔧 改进 |
| 错误处理 | 基础处理 | 增强处理 | 🔧 改进 |

---

## 🆕 新增功能详解

### 1. 任务规划器 (Command Planner)

**问题**: 原项目对于复杂任务（如"打开微信寻找chz用户然后发送消息sb"）可能执行失败。

**解决方案**: 新增任务规划器，使用 LLM 将复杂任务拆解为多个子任务。

**示例**:
```python
# 原项目：直接执行（可能失败）
agent.run("打开微信寻找chz用户然后发送消息sb")

# 本项目：自动拆解为子任务
run_multi_step(agent, "打开微信寻找chz用户然后发送消息sb")
# 自动拆解为：
# 1. "打开微信并停留在聊天列表界面"
# 2. "在微信聊天列表中找到名为chz的用户并进入对话界面"
# 3. "在当前对话界面发送消息sb"
```

**文件**: `phone_agent/command_planner.py`

---

### 2. OCR 文字定位

**问题**: 原项目只能通过坐标点击，需要精确的坐标信息。

**解决方案**: 使用 PaddleOCR 识别屏幕文字，通过文字内容定位坐标。

**示例**:
```python
# 原项目：必须知道坐标
{
    "action": "Tap",
    "element": [500, 200]  # 需要精确坐标
}

# 本项目：可以通过文字定位
{
    "action": "Tap_Text",
    "text": "搜索"  # 自动查找文字并点击
}
```

**文件**: `phone_agent/ocr/text_locator.py`

---

### 3. Tap_Text 动作类型

**功能**: 新增基于文字的点击动作，自动使用 OCR 定位。

**优势**:
- 不依赖精确坐标
- 适配不同屏幕尺寸
- 自动回退机制（OCR 失败时使用备用坐标）

**文件**: `phone_agent/actions/handler.py` (新增方法)

---

## 🔧 功能改进

### 1. 截图文件管理

**原项目**:
- 截图后立即删除临时文件
- 无法用于 OCR 处理

**本项目**:
- 保留截图文件路径
- 延迟删除，支持 OCR 使用
- 使用后统一清理

**代码对比**:
```python
# 原项目
os.remove(temp_path)  # 立即删除
return Screenshot(base64_data=..., width=..., height=...)

# 本项目
return Screenshot(
    base64_data=...,
    width=...,
    height=...,
    path=temp_path  # 保留路径
)
# 延迟删除，在 OCR 使用后清理
```

---

### 2. 错误处理增强

**原项目**: 基础错误处理，可能因异常 action 导致崩溃。

**本项目**: 
- 检查 action 类型
- 改进调试输出
- 防止异常崩溃

**代码对比**:
```python
# 原项目
action = parse_action(response.action)
print(json.dumps(action, ...))  # 可能失败

# 本项目
action = parse_action(response.action)
if not isinstance(action, dict):  # 类型检查
    action = finish(message=str(action))
try:
    print(json.dumps(action, ...))
except TypeError:
    print(str(action))  # 回退方案
```

---

## 📦 依赖变化

### 新增依赖

```txt
# Optional: OCR (lightweight, CPU-friendly)
paddlepaddle>=2.6.2,<3.0.0
paddleocr>=2.7.0
```

**说明**: 
- 可选依赖，不影响核心功能
- 仅在使用 OCR 功能时需要安装

---

## 📁 文件变化

### 新增文件

```
phone_agent/
├── command_planner.py      # 任务规划器
└── ocr/
    ├── __init__.py
    └── text_locator.py     # OCR 文字定位

examples/
└── demo_thinking.py        # 演示示例
```

### 修改文件

```
phone_agent/
├── agent.py                # 截图路径管理、错误处理
├── actions/
│   └── handler.py          # 新增 Tap_Text 处理
└── adb/
    └── screenshot.py       # 保留截图路径

main.py                     # 导入任务规划器
requirements.txt            # 新增 OCR 依赖
```

---

## 🔄 兼容性

### ✅ 完全兼容

- 所有原有 API 保持不变
- 原有功能正常工作
- 不安装 OCR 依赖时，核心功能正常

### 🆕 新增功能

- 任务规划器：可选使用
- OCR 功能：可选使用
- Tap_Text 动作：模型可选择性使用

---

## 📊 使用建议

### 推荐使用场景

1. **复杂任务**: 使用 `run_multi_step()` 提高成功率
2. **文字按钮**: 使用 `Tap_Text` 动作，不依赖坐标
3. **调试模式**: 使用 `demo_thinking.py` 查看详细过程

### 性能考虑

- OCR 处理需要额外时间（0.5-2秒）
- 任务规划需要额外的 LLM API 调用
- 根据实际需求选择使用

---

## 🚀 快速开始

### 1. 安装依赖（可选）

```bash
# 如果使用 OCR 功能
pip install paddleocr paddlepaddle
```

### 2. 使用新功能

```python
from phone_agent.command_planner import run_multi_step

# 使用任务规划器
result = run_multi_step(agent, "复杂任务描述")
```

---

## 📝 总结

本项目在保持与原项目完全兼容的基础上，新增了：
- ✅ 任务规划功能（提高复杂任务成功率）
- ✅ OCR 文字定位（减少坐标依赖）
- ✅ Tap_Text 动作（更智能的点击）

同时改进了：
- ✅ 截图文件管理（支持 OCR）
- ✅ 错误处理（提高稳定性）

所有改动都是**向后兼容**的，可以无缝替换原项目使用。

---

**详细变更日志**: 请查看 [CHANGELOG.md](CHANGELOG.md)

