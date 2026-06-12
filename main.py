from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel
import os
from agent import agent
from tools import add_to_knowledge_base

app = FastAPI(title="🤖 个人 AI 助手")

# 对话历史
sessions = {}


# 启动时加载默认知识库
@app.on_event("startup")
def startup():
    try:
        if os.path.exists("knowledge.txt"):
            add_to_knowledge_base("knowledge.txt")
            print("默认知识库已加载")
    except Exception as e:
        print(f"加载失败: {e}")


# ==================== 模型 ====================
class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class ChatResponse(BaseModel):
    reply: str


# ==================== 接口 ====================
@app.get("/")
def root():
    return {"message": "个人 AI 助手已启动", "docs": "/docs"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    sid = request.session_id
    if sid not in sessions:
        sessions[sid] = []

    history = sessions[sid]
    reply = agent(request.message, history=history)

    # 保存历史
    history.append({"q": request.message, "a": reply})
    sessions[sid] = history

    return ChatResponse(reply=reply)


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    if not (file.filename.endswith(".txt") or file.filename.endswith(".pdf")):
        raise HTTPException(400, "只支持 txt 和 pdf")

    os.makedirs("uploads", exist_ok=True)
    file_path = f"uploads/{file.filename}"

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    chunks = add_to_knowledge_base(file_path)
    return {"message": f"已添加 {chunks} 个段落", "filename": file.filename}


@app.post("/clear-history")
def clear_history(session_id: str = "default"):
    if session_id in sessions:
        sessions[session_id] = []
    return {"message": "对话历史已清空"}