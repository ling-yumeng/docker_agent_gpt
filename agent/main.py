from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
import uuid
import re
import json
import logging

from .docker_manager import DockerManager
from .session_store import SessionStore
from .llm_client import LlamaClient
from .tools import TOOLS, ToolExecutor


logging.basicConfig(level=logging.INFO)

def parse_tool_calls(content: str) -> list:
    tool_calls = []
    # 1. <tool_call> 标签
    pattern1 = r'<tool_call>(.*?)</tool_call>'
    matches1 = re.findall(pattern1, content, re.DOTALL)
    for match in matches1:
        try:
            data = json.loads(match.strip())
            if 'name' in data and 'arguments' in data:
                tool_calls.append(data)
        except:
            pass
    if tool_calls:
        return tool_calls

    # 2. 代码块
    pattern2 = r'```json\s*(.*?)\s*```'
    matches2 = re.findall(pattern2, content, re.DOTALL)
    for match in matches2:
        try:
            data = json.loads(match.strip())
            if 'name' in data and 'arguments' in data:
                tool_calls.append(data)
        except:
            pass
    if tool_calls:
        return tool_calls

    # 3. 寻找最外层的 JSON 对象（可能嵌套）
    # 使用更宽松的匹配：找到 { ... } 且包含 "name" 和 "arguments"
    # 简单的堆栈法
    stack = []
    json_candidates = []
    start = -1
    for i, ch in enumerate(content):
        if ch == '{':
            if not stack:
                start = i
            stack.append(ch)
        elif ch == '}':
            if stack:
                stack.pop()
                if not stack and start != -1:
                    json_candidates.append(content[start:i+1])
                    start = -1
    for candidate in json_candidates:
        try:
            data = json.loads(candidate)
            if 'name' in data and 'arguments' in data:
                tool_calls.append(data)
        except:
            pass
    return tool_calls

app = FastAPI()
docker_mgr = DockerManager()
session_store = SessionStore()
llm_client = LlamaClient()

SYSTEM_PROMPT = """You are an AI assistant that can execute commands in Docker containers. 
You have access to the following tools:
- create_container: Creates a new container. Arguments: {"image": "ubuntu:22.04"} (optional)
- exec_in_container: Execute a shell command. Arguments: {"container_id": "...", "command": "..."}
- delete_container: Delete a container. Arguments: {"container_id": "..."}
- list_containers: List containers. Arguments: {} (no arguments)
- write_file: Write content to a file in a container. Arguments: {"container_id": "...", "path": "/path/to/file", "content": "file contents"}

When you need to use a tool, output a <tool_call> block with JSON containing "name" and "arguments". For example:
<tool_call>
{"name": "create_container", "arguments": {"image": "ubuntu:22.04"}}
</tool_call>

You can output multiple tool calls in one response. After each tool call, you will receive a <tool_result> block with the result. Then you can continue.

Important rules:
- All operations (including web browsing, file manipulation, code execution) MUST be done inside a container.
- When you need to perform any action, first create a container if none exists, then use exec_in_container.
- The /storage directory inside containers is persistent across containers in the same session; use it to store data.
- You cannot mount host directories other than /storage.
- Privileged containers are disabled by default.
- Prefer debian container

Always think step by step. When you need to use a tool, output the <tool_call> block."""


# 存储每个会话的消息历史（生产环境可用 Redis）
chat_history: Dict[str, List[Dict]] = {}

class UserMessage(BaseModel):
    session_id: str
    message: str

class ToolResult(BaseModel):
    tool_call_id: str
    result: Any

@app.post("/new_session")
def new_session():
    session_id = session_store.create_session()
    chat_history[session_id] = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]
    return {"session_id": session_id}

@app.post("/chat")
def chat(user_msg: UserMessage):
    session_id = user_msg.session_id
    user_text = user_msg.message

    # 获取历史
    messages = chat_history.get(session_id, [])
    messages.append({"role": "user", "content": user_text})
    chat_history[session_id] = messages

    max_iter = 15
    executor = ToolExecutor(docker_mgr, session_store, session_id)

    for _ in range(max_iter):
        # 调用 LLM
        resp = llm_client.chat_completion(messages, tools=None)
        choice = resp["choices"][0]
        assistant_content = choice["message"]["content"]
        print("ASSISTANT: ")
        print(assistant_content)

        # 将 assistant 回复加入历史
        messages.append({"role": "assistant", "content": assistant_content})
        chat_history[session_id] = messages

        # 解析工具调用
        tool_calls = parse_tool_calls(assistant_content)
        if not tool_calls:
            # 无工具调用，返回最终答案
            return {"response": assistant_content}

        # 执行所有工具调用
        # 执行所有工具调用
        for tc in tool_calls:
            tool_name = tc.get("name")
            args = tc.get("arguments", {})
            logging.info(f"执行工具: {tool_name} 参数: {args}")
            tool_result = executor.execute(tool_name, args)
            # 将工具结果作为 user 消息加入历史
            result_text = f"<tool_result>\n{json.dumps(tool_result, ensure_ascii=False)}\n</tool_result>"
            messages.append({"role": "user", "content": result_text})
            chat_history[session_id] = messages
        # 继续循环，让模型处理工具结果

    return {"response": "达到最大迭代次数，未完成。"}

@app.delete("/session/{session_id}")
def delete_session(session_id: str):
    # 删除所有容器
    docker_mgr.cleanup_session(session_id)
    # 删除会话数据
    session_store.delete_session(session_id)
    if session_id in chat_history:
        del chat_history[session_id]
    return {"status": "deleted"}
