import requests
import json
from typing import List, Dict, Any, Optional

class LlamaClient:
    def __init__(self, base_url: str = "http://localhost:8080/v1"):
        self.base_url = base_url

    def chat_completion(self, messages: List[Dict], tools: Optional[List[Dict]] = None, tool_choice: str = "auto") -> Dict:
        payload = {
            "model": "local-model",  # 任意值，llama.cpp 会忽略
            "messages": messages,
            "max_tokens": 2000,
            "temperature": 0.7,
        }
        # 如果 tools 不为空且模型支持，可以添加，但 llama.cpp 可能不支持，所以先注释掉
        # if tools:
        #     payload["tools"] = tools
        #     payload["tool_choice"] = tool_choice

        try:
            resp = requests.post(f"{self.base_url}/chat/completions", json=payload, timeout=1200)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.HTTPError as e:
            print(f"LLM API 错误: {e.response.text}")
            raise
        except Exception as e:
            print(f"请求失败: {e}")
            raise
