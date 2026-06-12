import gradio as gr
import requests

API_URL = "http://localhost:8000/chat"

def chat_fn(message, history):
    """处理用户消息"""
    try:
        resp = requests.post(
            API_URL,
            json={"message": message, "session_id": "web_user"},
            timeout=30,
        )
        return resp.json()["reply"]
    except Exception as e:
        return f"出错: {e}"

# 创建聊天界面
demo = gr.ChatInterface(
    fn=chat_fn,
    title="🤖 个人 AI 助手",
    description="我可以帮你查资料、管待办、搜网络。上传文档到 /docs 页面。",
    examples=[
        "张三的邮箱是什么？",
        "帮我记一下明天下午3点开会",
        "我有哪些待办？",
        "Python最新版本有什么新特性？",
    ],
)

if __name__ == "__main__":
    demo.launch(share=False)