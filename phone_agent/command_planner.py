"""Task planning utilities using an LLM (e.g., Qwen on DashScope).

This module provides a helper to decompose a high-level natural language task
into multiple simpler sub-tasks before passing them to PhoneAgent.
"""

from __future__ import annotations

import json
from typing import List

from openai import OpenAI


PLANNER_SYSTEM_PROMPT = """
你是一个“任务拆解器”，负责把用户的一句话任务拆解成若干条按顺序执行的子任务。

要求：
1. 只考虑用户的中文指令本身，不需要关心日期、地点等环境信息。
2. 拆解后的每个子任务必须是简短、明确、可以单独执行的一步操作说明。
3. 子任务应该按执行顺序排列，从第一个动作到最后一个动作。
4. 输出格式必须是一个 JSON 数组（list），数组中的每个元素是一个字符串。
5. 只允许输出这一段 JSON，不要输出任何解释或注释。

示例：
用户指令: "打开微信寻找chz用户然后发送消息sb"
你可以拆解为：
[
  "打开微信并停留在聊天列表界面",
  "在微信聊天列表中找到名为chz的用户并进入对话界面",
  "在当前对话界面发送消息sb"
]

再比如：
用户指令: "打开美团搜索附近的火锅店"
你可以拆解为：
[
  "打开美团并进入首页",
  "在美团首页中搜索附近的火锅店"
]

现在请根据上述要求，对接下来给出的用户指令进行拆解，并且只输出 JSON 数组。
"""


def _safe_parse_steps(raw: str, original_task: str) -> List[str]:
    """Parse planner output into a list of non-empty step strings."""
    raw = (raw or "").strip()
    if not raw:
        return [original_task]

    # 尝试直接解析整体内容
    def _normalize(steps) -> List[str]:
        if not isinstance(steps, list):
            raise ValueError("Planner output is not a list")
        result: List[str] = []
        for item in steps:
            if isinstance(item, str):
                s = item.strip()
            else:
                s = str(item).strip()
            if s:
                result.append(s)
        if not result:
            raise ValueError("Planner output list is empty after normalization")
        return result

    try:
        steps = json.loads(raw)
        return _normalize(steps)
    except Exception:
        pass

    # 尝试从文本中抽取第一个 [...] 作为 JSON 数组
    try:
        start = raw.index("[")
        end = raw.rindex("]") + 1
        snippet = raw[start:end]
        steps = json.loads(snippet)
        return _normalize(steps)
    except Exception:
        # 回退：无法可靠解析时，直接返回原始任务作为单一步骤
        return [original_task]


def plan_with_llm(
    task: str,
    base_url: str,
    api_key: str,
    model: str,
) -> List[str]:
    """Use an LLM to decompose a natural language task into multiple sub-tasks.

    Args:
        task: The original user task in natural language (Chinese).
        base_url: OpenAI-compatible API base URL (e.g., DashScope endpoint).
        api_key: API key for authentication.
        model: Model name to use for planning (e.g., qwen-plus).

    Returns:
        A list of sub-task strings. If planning fails, returns [task].
    """
    try:
        client = OpenAI(base_url=base_url, api_key=api_key, timeout=15.0)

        messages = [
            {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"用户指令：{task}\n\n请只输出 JSON 数组（list），不要输出其它任何内容。",
            },
        ]

        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.1,
            max_tokens=512,
        )

        content = response.choices[0].message.content
        return _safe_parse_steps(content, task)
    except Exception:
        # 任何错误时回退为单一步骤，避免影响主流程
        return [task]


def run_multi_step(
    agent,
    task: str,
    planner_model: str | None = None,
) -> str:
    """Run a high-level task by first planning it into multiple sub-tasks.

    This helper reuses the agent's model_config for base_url and api_key.

    Args:
        agent: PhoneAgent instance.
        task: High-level natural language task.
        planner_model: Optional override for planner model name. If None,
            falls back to the agent's model name.

    Returns:
        A summary string after executing all sub-tasks.
    """
    # 延用当前 Agent 的模型配置（DashScope base_url / apikey）
    base_url = getattr(getattr(agent, "model_config", None), "base_url", None)
    api_key = getattr(getattr(agent, "model_config", None), "api_key", None)
    model_name = planner_model or getattr(
        getattr(agent, "model_config", None), "model_name", ""
    )

    if not base_url or not api_key or not model_name:
        # 配置不完整时，不做拆解，直接执行原始任务
        return agent.run(task)

    steps = plan_with_llm(task=task, base_url=base_url, api_key=api_key, model=model_name)

    results: List[str] = []
    for idx, sub_task in enumerate(steps, start=1):
        print(f"\n[Planner] 子任务 {idx}/{len(steps)}: {sub_task}")
        try:
            result = agent.run(sub_task)
        except Exception as e:
            result = f"子任务执行失败: {e}"
        results.append(f"步骤 {idx}: {result}")

    # 简单返回最后一步的结果，并在控制台中保留每步详细输出
    return results[-1] if results else "No steps executed"


