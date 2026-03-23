from typing import Dict, Any, List
from .docker_manager import DockerManager
from .session_store import SessionStore

# 工具定义，用于发给 LLM
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_container",
            "description": "Create a new container to execute commands safely. The container will have /storage mounted to the user's persistent data folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "image": {
                        "type": "string",
                        "description": "Docker image to use (e.g., ubuntu:22.04, python:3.11-slim)",
                        "default": "ubuntu:22.04"
                    },
                    "extra_volumes": {
                        "type": "array",
                        "description": "Extra Docker volumes to attach (only volumes, not bind mounts)",
                        "items": {"type": "string"}
                    }
                },
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "exec_in_container",
            "description": "Execute a shell command in an existing container",
            "parameters": {
                "type": "object",
                "properties": {
                    "container_id": {"type": "string"},
                    "command": {"type": "string"}
                },
                "required": ["container_id", "command"],
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_container",
            "description": "Delete a container that is no longer needed",
            "parameters": {
                "type": "object",
                "properties": {
                    "container_id": {"type": "string"}
                },
                "required": ["container_id"],
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_containers",
            "description": "List all containers created in this session",
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write content to a file inside a container",
            "parameters": {
                "type": "object",
                "properties": {
                    "container_id": {"type": "string"},
                    "path": {"type": "string", "description": "Absolute path in the container"},
                    "content": {"type": "string", "description": "File content to write"}
                },
                "required": ["container_id", "path", "content"]
            }
        }
    }
]

class ToolExecutor:
    def __init__(self, docker_mgr: DockerManager, session_store: SessionStore, session_id: str):
        self.docker = docker_mgr
        self.session_store = session_store
        self.session_id = session_id

    def execute(self, tool_name: str, args: Dict[str, Any]) -> Any:
        if tool_name == "create_container":
            image = args.get("image", "ubuntu:22.04")
            extra_volumes = args.get("extra_volumes", [])
            # 转换为 Docker 挂载格式（只允许 volume）
            mounts = []
            for vol in extra_volumes:
                mounts.append(docker.types.Mount(
                    target=f"/mnt/{vol}",
                    source=vol,
                    type="volume",
                ))
            user_data_path = self.session_store.get_user_data_path(self.session_id)
            container_id = self.docker.create_container(
                session_id=self.session_id,
                image=image,
                user_data_path=user_data_path,
                extra_mounts=mounts,
                privileged=False  # 强制非特权
            )
            return {"container_id": container_id, "message": f"Container {container_id[:12]} created"}

        elif tool_name == "write_file":
            container_id = args["container_id"]
            path = args["path"]
            content = args["content"]
            self.docker.write_file(container_id, path, content)
            return {"success": True, "message": f"File written to {path}"}

        elif tool_name == "exec_in_container":
            container_id = args["container_id"]
            command = args["command"]
            result = self.docker.exec_command(container_id, command)
            # 打印到控制台（可选，便于调试）
            print(f"📝 命令执行结果: exit_code={result['exit_code']}")
            if result['stdout']:
                print(f"📤 stdout:\n{result['stdout'][:500]}")
            if result['stderr']:
                print(f"⚠️ stderr:\n{result['stderr'][:500]}")
            return result

        elif tool_name == "delete_container":
            container_id = args["container_id"]
            success = self.docker.delete_container(container_id)
            return {"deleted": success}

        elif tool_name == "list_containers":
            containers = self.docker.list_containers(self.session_id)
            return {"containers": containers}

        else:
            raise ValueError(f"Unknown tool: {tool_name}")
