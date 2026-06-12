import sqlite3
import json
import requests
import numpy as np
from datetime import datetime
from pypdf import PdfReader

# ==================== 火山引擎 API ====================
API_KEY = "ark-4dadb364-1de0-4f7f-a729-502099c1fedb-5f476"
BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
MODEL = "deepseek-v4-flash-260425"

def ask_cloud(prompt, max_tokens=200, temperature=0.3):
    """调用云端大模型"""
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    response = requests.post(
        f"{BASE_URL}/chat/completions",
        headers=headers,
        json=payload,
        timeout=30,
    )
    return response.json()["choices"][0]["message"]["content"].strip()


# ==================== 工具1：知识库检索 ====================
class OllamaEmbedding:
    def __init__(self, model="nomic-embed-text"):
        self.model = model

    def encode(self, text):
        response = requests.post(
            "http://localhost:11434/api/embeddings",
            json={"model": self.model, "prompt": text},
            timeout=30,
        )
        lines = response.text.strip().split("\n")
        for line in reversed(lines):
            try:
                data = json.loads(line)
                if "embedding" in data:
                    return data["embedding"]
            except:
                continue
        return None

embedding_model = OllamaEmbedding("nomic-embed-text")


def split_text(text, chunk_size=200, overlap=50):
    """文本切块"""
    chunks = []  # 准备空列表存切好的块
    start = 0  # 从第0个字符开始
    while start < len(text):  # 只要还没切完就继续
        end = start + chunk_size  # 计算这一块的结束位置
        if end >= len(text):  # 如果结束位置超出文本长度
            chunks.append(text[start:])  # 把剩下的全部作为最后一块
            break  # 结束循环
        chunk = text[start:end]  # 取出当前块
        last_period = max(chunk.rfind("。"), chunk.rfind("！"), chunk.rfind("？"))
        # 找最后一个句号/感叹号/问号的位置
        if last_period > chunk_size // 2:
            end = start + last_period + 1  # 在句号处断开
        chunks.append(text[start:end])  # 加入列表
        start = end - overlap  # 下一块的起点 = 当前终点 - 重叠量
        if start < 0:
            start = 0
    return chunks


def get_vector_db():
    conn = sqlite3.connect("vector_db.sqlite")
    conn.row_factory = sqlite3.Row
    return conn


def init_vector_db():
    conn = get_vector_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            vector TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def add_to_knowledge_base(file_path):
    """添加文档到知识库"""
    if file_path.endswith(".pdf"):
        reader = PdfReader(file_path)
        text = ""
        for page in reader.pages:
            t = page.extract_text()
            if t:
                text += t + "\n"
    else:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
        except UnicodeDecodeError:
            with open(file_path, "r", encoding="gbk") as f:
                text = f.read()

    chunks = split_text(text)
    conn = get_vector_db()
    for chunk in chunks:
        vec = embedding_model.encode(chunk)
        conn.execute(
            "INSERT INTO chunks (content, vector) VALUES (?, ?)",
            (chunk, json.dumps(vec)),
        )
    conn.commit()
    conn.close()
    return len(chunks)


def cosine_similarity(a, b):
    a = np.array(a)
    b = np.array(b)
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))


def search_knowledge(query, k=3):
    """搜索知识库"""
    q_vec = embedding_model.encode(query)
    if q_vec is None:
        return "知识库检索失败"

    conn = get_vector_db()
    rows = conn.execute("SELECT content, vector FROM chunks").fetchall()
    conn.close()

    scores = []
    for row in rows:
        vec = json.loads(row["vector"])  # JSON 字符串转回 Python 列表
        sim = cosine_similarity(q_vec, vec)  # 计算问题向量与段落向量的相似度
        scores.append((sim, row["content"]))  # 存 (分数, 内容)

    scores.sort(key=lambda x: x[0], reverse=True)  # 按分数从高到低排序
    results = [content for sim, content in scores[:k] if sim > 0.3]
    # 取前 k 个，且相似度要大于 0.3（过滤不相关的）
    return results if results else ["未找到相关信息"]


# ==================== 工具2：待办管理 ====================
def get_todo_db():
    conn = sqlite3.connect("todos.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_todo_db():
    conn = get_todo_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            completed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def add_todo(title):
    conn = get_todo_db()
    cur = conn.execute("INSERT INTO todos (title) VALUES (?)", (title,))
    conn.commit()
    todo_id = cur.lastrowid
    conn.close()
    return f"已添加待办: {title} (ID: {todo_id})"


def list_todos():
    conn = get_todo_db()
    rows = conn.execute(
        "SELECT * FROM todos WHERE completed = 0 ORDER BY id"
    ).fetchall()
    conn.close()
    if not rows:
        return "暂无待办事项"
    return "\n".join([f"[{r['id']}] {r['title']}" for r in rows])


def delete_todo(todo_id):
    conn = get_todo_db()
    cur = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
    conn.commit()
    affected = cur.rowcount
    conn.close()
    if affected > 0:
        return f"已删除待办 ID {todo_id}"
    return f"未找到 ID {todo_id}"


# ==================== 工具3：网络搜索 ====================
def web_search(query):
    """DuckDuckGo 搜索（免费，不需 API Key）"""
    try:
        response = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1},
            timeout=10,
        )
        data = response.json()
        abstract = data.get("AbstractText", "")
        if abstract:
            return abstract
        return "未找到搜索结果"
    except:
        return "搜索失败"

def ask_local(prompt, model="xiaozhi"):
    """调用本地微调模型"""
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": 150, "temperature": 0.7},
        },
        timeout=60,
    )
    return response.json()["response"].strip()

# ==================== 初始化 ====================
init_vector_db()
init_todo_db()