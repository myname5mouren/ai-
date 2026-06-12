from tools import add_to_knowledge_base

# 加载 knowledge.txt
add_to_knowledge_base("saandsa.txt")
print("知识库已加载")

# 验证
from tools import search_knowledge
print(search_knowledge("张三的邮箱"))