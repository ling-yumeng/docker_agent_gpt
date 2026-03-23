import gradio as gr
import requests

AGENT_URL = "http://localhost:8000"
session_id = None

def new_session():
    global session_id
    resp = requests.post(f"{AGENT_URL}/new_session")
    if resp.status_code == 200:
        session_id = resp.json()["session_id"]
        return f"新会话已创建: {session_id}"
    return "创建会话失败"

def delete_session():
    global session_id
    if session_id:
        requests.delete(f"{AGENT_URL}/session/{session_id}")
        session_id = None
    return "会话已删除"

def clear_chat():
    return "", []

with gr.Blocks(title="AI Docker Agent") as demo:
    gr.Markdown("# AI Docker Agent")
    with gr.Row():
        new_btn = gr.Button("新会话")
        del_btn = gr.Button("删除会话")
    status = gr.Textbox(label="状态", interactive=False)

    chatbot = gr.Chatbot(label="对话")  # 默认 tuples 格式
    msg = gr.Textbox(label="输入消息")
    clear = gr.Button("清除对话")

    def respond(message, history):
        if not session_id:
            new_session()
        payload = {"session_id": session_id, "message": message}
        try:
            resp = requests.post(f"{AGENT_URL}/chat", json=payload)
            if resp.status_code == 200:
                reply = resp.json()["response"]
            else:
                reply = f"错误: {resp.text}"
        except Exception as e:
            reply = f"请求失败: {e}"
        history.append([message, reply])  # 关键：用列表形式
        return "", history

    msg.submit(respond, [msg, chatbot], [msg, chatbot])
    clear.click(clear_chat, None, [msg, chatbot], queue=False)
    new_btn.click(new_session, [], status)
    del_btn.click(delete_session, [], status)

demo.launch(server_name="0.0.0.0", server_port=7860)
