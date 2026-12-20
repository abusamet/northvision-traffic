# SPDX-License-Identifier: MIT
"""Multi-camera registry and RTSP URL building (credentials stay in env)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from urllib.parse import quote

_HOST_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def build_rtsp_url(host: str, *, port: int = 554, path: str = "/stream1",
                   username: str | None = None, password: str | None = None) -> str:
    """Build an RTSP URL. Pass credentials from environment variables only."""
    host = str(host).strip()
    if not host or not _HOST_RE.match(host):
        raise ValueError(f"invalid host: {host!r}")
    if not 1 <= int(port) <= 65535:
        raise ValueError("port must be 1..65535")
    if not path.startswith("/"):
        path = "/" + path
    if any(ch.isspace() for ch in path):
        raise ValueError("path must not contain whitespace")
    auth = ""
    if username:
        auth = quote(username, safe="")
        if password:
            auth += ":" + quote(password, safe="")
        auth += "@"
    return f"rtsp://{auth}{host}:{int(port)}{path}"


def mask_rtsp_url(url: str) -> str:
    """Mask any password in an RTSP URL for safe logging/display."""
    return re.sub(r"(rtsp://[^:/@]+):[^@]*@", r"\1:***@", url)


@dataclass
class CameraConfig:
    camera_id: str
    name: str
    host: str
    port: int = 554
    path: str = "/stream1"
    username_env: str | None = None   # name of env var, never the value
    password_env: str | None = None
    enabled: bool = True
    tags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.camera_id.strip() or not self.name.strip():
            raise ValueError("camera_id and name required")
        build_rtsp_url(self.host, port=self.port, path=self.path)  # validates

    def rtsp_url(self, *, resolve_env: bool = False) -> str:
        user = os.environ.get(self.username_env) if (resolve_env and self.username_env) else None
        pw = os.environ.get(self.password_env) if (resolve_env and self.password_env) else None
        return build_rtsp_url(self.host, port=self.port, path=self.path,
                              username=user, password=pw)

    def safe_dict(self) -> dict:
        return {"camera_id": self.camera_id, "name": self.name,
                "url": mask_rtsp_url(self.rtsp_url()), "enabled": self.enabled,
                "tags": list(self.tags)}


class CameraRegistry:
    def __init__(self) -> None:
        self._cameras: dict[str, CameraConfig] = {}

    def add(self, camera: CameraConfig) -> CameraConfig:
        if camera.camera_id in self._cameras:
            raise ValueError(f"duplicate camera_id {camera.camera_id!r}")
        self._cameras[camera.camera_id] = camera
        return camera

    def remove(self, camera_id: str) -> CameraConfig:
        try:
            return self._cameras.pop(camera_id)
        except KeyError:
            raise KeyError(f"unknown camera {camera_id!r}") from None

    def get(self, camera_id: str) -> CameraConfig:
        try:
            return self._cameras[camera_id]
        except KeyError:
            raise KeyError(f"unknown camera {camera_id!r}") from None

    def list(self, *, enabled_only: bool = False) -> list[CameraConfig]:
        cams = [self._cameras[k] for k in sorted(self._cameras)]
        return [c for c in cams if c.enabled] if enabled_only else cams

    def __len__(self) -> int: return len(self._cameras)
    def __contains__(self, camera_id: str) -> bool: return camera_id in self._cameras
