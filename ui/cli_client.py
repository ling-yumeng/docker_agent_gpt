#!/usr/bin/env python3
import requests
import json
import sys

AGENT_URL = "http://localhost:8000"
session_id = None

def new_session():
    global session_id
    resp = requests.post(f"{AGENT_URL}/new_session")
    if resp.status_code == 200:
        session_id = resp.json()["session_id"]
        print(f"✅ 新会话已创建: {session_id}\n")
    else:
        print(f"❌ 创建会话失败: {resp.text}")
        sys.exit(1)

def delete_session():
    global session_id
    if session_id:
        requests.delete(f"{AGENT_URL}/session/{session_id}")
        print("🗑️  会话已删除")
        session_id = None

def send_message(message):
    global session_id
    if not session_id:
        new_session()
    payload = {"session_id": session_id, "message": message}
    try:
        resp = requests.post(f"{AGENT_URL}/chat", json=payload)
        if resp.status_code == 200:
            reply = resp.json()["response"]
            print(f"\n🤖 AI: {reply}\n")
        else:
            print(f"\n❌ 错误: {resp.text}\n")
    except Exception as e:
        print(f"\n❌ 请求失败: {e}\n")

def print_help():
    print("""
命令:
  /new      创建新会话（自动覆盖旧会话）
  /exit     退出程序并删除当前会话
  /help     显示帮助
其他任何输入都会发送给 AI。
""")

def main():
    global session_id
    print("🤖 AI Docker Agent CLI")
    print("输入 /help 查看帮助\n")
    new_session()  # 启动时自动创建会话

    while True:
        try:
            user_input = input("👤 你: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n")
            delete_session()
            break

        if not user_input:
            continue

        if user_input == "/exit":
            delete_session()
            print("👋 再见")
            break
        elif user_input == "/new":
            delete_session()
            new_session()
        elif user_input == "/help":
            print_help()
        else:
            send_message(user_input)

if __name__ == "__main__":
    main()
