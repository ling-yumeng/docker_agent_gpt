import docker
import uuid
from typing import Optional, Dict, List
import tarfile
import io
import os

class DockerManager:
    def __init__(self):
        self.client = docker.from_env()

    def write_file(self, container_id: str, dest_path: str, content: str):
        container = self.client.containers.get(container_id)
        # 创建 tar 流
        tar_stream = io.BytesIO()
        with tarfile.open(fileobj=tar_stream, mode='w') as tar:
            tarinfo = tarfile.TarInfo(name=os.path.basename(dest_path))
            tarinfo.size = len(content.encode('utf-8'))
            tar.addfile(tarinfo, io.BytesIO(content.encode('utf-8')))
        tar_stream.seek(0)
        # 将 tar 流复制到容器的目标目录（put_archive 会将 tar 内容解压到指定目录）
        container.put_archive(os.path.dirname(dest_path), tar_stream)
        return True

    def create_container(
        self,
        session_id: str,
        image: str = "ubuntu:22.04",
        user_data_path: Optional[str] = None,
        extra_mounts: List[Dict] = None,
        privileged: bool = False,
        command: str = "sleep infinity",
    ):
        """
        创建容器，强制限制：
        - 除非显式 privileged=True（需额外开关），否则不启用特权
        - 只允许挂载 user_data_path 到 /storage，不允许其他宿主机挂载
        - 添加标签 session_id 用于清理
        """
        if privileged and not self._allow_privileged(session_id):
            raise PermissionError("Privileged containers are disabled for this session.")

        # 构建挂载
        mounts = []
        if user_data_path:
            mounts.append(docker.types.Mount(
                target="/storage",
                source=user_data_path,
                type="bind",
                read_only=False
            ))
        if extra_mounts:
            # 严格检查 extra_mounts 是否只允许数据卷（volume）而不是 bind mount 到宿主机
            for m in extra_mounts:
                if m.get("type") == "bind" and m.get("source") != user_data_path:
                    raise ValueError("Only user data folder can be bind mounted from host.")
                mounts.append(docker.types.Mount(**m))

        container = self.client.containers.create(
            image=image,
            command=command,
            mounts=mounts,
            labels={"session_id": session_id},
            detach=True,
            privileged=privileged,
            network_mode="bridge",  # 允许上网
            # 可选：资源限制
            mem_limit="2g",
            nano_cpus=int(1e9),  # 1 CPU
        )
        container.start()
        return container.id

    def exec_command(self, container_id: str, command: str):
        container = self.client.containers.get(container_id)
        # 使用 /bin/sh -c 执行命令，这样 &&、管道等都能工作
        exec_cmd = ["/bin/sh", "-c", command]
        exec_res = container.exec_run(exec_cmd, stdout=True, stderr=True)
        return {
            "exit_code": exec_res.exit_code,
            "stdout": exec_res.output.decode("utf-8", errors="ignore"),
            "stderr": exec_res.output.decode("utf-8", errors="ignore"),
        }

    def delete_container(self, container_id: str):
        """删除容器（强制）"""
        try:
            container = self.client.containers.get(container_id)
            container.remove(force=True)
            return True
        except docker.errors.NotFound:
            return False

    def list_containers(self, session_id: str) -> List[Dict]:
        """列出当前会话的所有容器（通过标签）"""
        containers = self.client.containers.list(
            all=True,
            filters={"label": f"session_id={session_id}"}
        )
        return [
            {
                "id": c.id,
                "name": c.name,
                "status": c.status,
                "image": c.image.tags[0] if c.image.tags else c.image.id,
            }
            for c in containers
        ]

    def cleanup_session(self, session_id: str):
        """删除会话所有容器"""
        for c in self.list_containers(session_id):
            self.delete_container(c["id"])

    def _allow_privileged(self, session_id: str) -> bool:
        """这里可以检查全局开关或会话级开关，目前简单返回 False 禁止所有特权容器"""
        # 你可以实现一个全局配置，或者从会话存储中读取用户是否开启特权开关
        return False
