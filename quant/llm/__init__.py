"""项目内 LLM 能力包。

对外只用三个符号：
    from llm import client
    ok, why = client.available()      # 页面据此显示「AI 已启用 / 未启用（原因）」
    data = client.chat_json(skill, system, user, schema)

新增技能 = 在 llm/prompts/ 加一份提示词 + 在 llm/config.yaml 加一段参数 + 在技能脚本里调 chat_json。
不在这里加任何业务逻辑。
"""

__all__ = ["client"]
