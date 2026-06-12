import json
import re
from tools import (
    ask_cloud, search_knowledge, add_todo, list_todos,
    delete_todo, web_search,
)

TOOLS_PROMPT = """你是一个全能AI助手。你可以使用以下工具：

1. search_knowledge(query) - 搜索本地知识库（查文档、查资料）
2. add_todo(title) - 添加待办事项
3. list_todos() - 查看待办列表
4. delete_todo(id) - 删除指定ID的待办
5. web_search(query) - 搜索互联网
6. none - 不需要工具，直接聊天

请根据用户输入，只回复一个JSON：
{"tool": "工具名", "arg": "参数"}

示例：
用户："张三的邮箱是什么？" → {"tool": "search_knowledge", "arg": "张三的邮箱"}
用户："帮我记一下明天开会" → {"tool": "add_todo", "arg": "明天开会"}
用户："我有哪些待办？" → {"tool": "list_todos", "arg": ""}
用户："Python最新版本" → {"tool": "web_search", "arg": "Python最新版本"}
用户："你好" → {"tool": "none", "arg": "你好！有什么可以帮你的？"}
"""


def agent(user_input, history=None):
    """Agent：判断意图 → 执行工具 → 返回结果"""

    # 组装 Prompt
    history_text = ""
    if history:
        for h in history[-3:]:
            history_text += f"用户: {h['q']}\n助手: {h['a']}\n"

    prompt = f"""{TOOLS_PROMPT}

对话历史：
{history_text}

用户: {user_input}
你:"""

    # 调用大模型判断意图
    response = ask_cloud(prompt, max_tokens=100, temperature=0)
    print(f"🤔 模型判断: {response}")

    # 解析 JSON
    try:
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        data = json.loads(json_match.group() if json_match else response)
    except:
        return response

    tool = data.get("tool", "none")
    arg = data.get("arg", "")

    # 执行工具
    if tool == "search_knowledge":
        results = search_knowledge(arg)
        context = "\n".join(results)
        # 让模型基于检索结果生成回答
        final_prompt = f"""根据以下资料回答问题。资料没有就说"知识库中未找到相关信息"。

资料：{context}
问题：{user_input}
回答："""
        return ask_cloud(final_prompt, max_tokens=200)

    elif tool == "add_todo":
        result = add_todo(arg)
        return f"✅ {result}"

    elif tool == "list_todos":
        result = list_todos()
        return f"📋 你的待办事项：\n{result}" if result != "暂无待办事项" else "你还没有待办事项哦"

    elif tool == "delete_todo":
        try:
            result = delete_todo(int(arg))
            return f"🗑️ {result}"
        except:
            return "请告诉我要删除哪个ID"

    elif tool == "web_search":
        result = web_search(arg)
        # 让模型总结搜索结果
        final_prompt = f"""根据以下搜索结果回答用户问题。

搜索结果：{result}
用户问题：{user_input}
回答："""
        return ask_cloud(final_prompt, max_tokens=200)

    elif tool == "none":
        return arg

    return response