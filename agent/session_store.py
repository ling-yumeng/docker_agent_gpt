import uuid
from typing import Dict, Optional

class SessionStore:
    def __init__(self):
        self._sessions: Dict[str, Dict] = {}  # session_id -> {user_data_path, ...}

    def create_session(self) -> str:
        session_id = str(uuid.uuid4())
        # 每个会话对应一个独立的用户数据目录
        user_data_path = f"/tmp/ai_agent_data/{session_id}"
        import os
        os.makedirs(user_data_path, exist_ok=True)
        self._sessions[session_id] = {
            "user_data_path": user_data_path,
        }
        return session_id

    def get_user_data_path(self, session_id: str) -> Optional[str]:
        sess = self._sessions.get(session_id)
        return sess["user_data_path"] if sess else None

    def delete_session(self, session_id: str):
        if session_id in self._sessions:
            # 清理数据目录（可选，如果不清理可保留）
            import shutil
            shutil.rmtree(self._sessions[session_id]["user_data_path"], ignore_errors=True)
            del self._sessions[session_id]
