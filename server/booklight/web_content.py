"""Bounded public URL downloads. Connect to the validated address, preserving TLS SNI."""
import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit, urlunsplit

from fastapi import HTTPException


def public_url(value: str) -> str:
    try:
        parts = urlsplit(value.strip())
        if (parts.scheme not in {"http", "https"} or not parts.hostname
                or parts.username is not None or parts.password is not None
                or parts.port not in {None, 80, 443}
                or any(ord(char) < 32 for char in value) or "\\" in value):
            raise ValueError()
        host = parts.hostname.encode("idna").decode("ascii").lower()
        authority = f"[{host}]" if ":" in host else host
        if parts.port and parts.port != (443 if parts.scheme == "https" else 80):
            authority += f":{parts.port}"
        return urlunsplit((parts.scheme, authority, parts.path or "/", parts.query, ""))
    except (ValueError, UnicodeError):
        raise HTTPException(422, "请输入有效的公开 HTTP 或 HTTPS 链接") from None


def public_addresses(host: str, port: int) -> list[str]:
    try:
        addresses = list(dict.fromkeys(info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)))
        if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
            raise HTTPException(422, "链接不能指向本机或内网地址")
        return addresses
    except socket.gaierror:
        raise HTTPException(422, "无法解析链接中的域名") from None


def download_public(value: str, max_bytes: int = 8 * 1024 * 1024) -> tuple[bytes, str, str]:
    url = public_url(value)
    deadline = time.monotonic() + 45
    try:
        for _ in range(6):
            parts = urlsplit(url)
            port = parts.port or (443 if parts.scheme == "https" else 80)
            addresses = public_addresses(parts.hostname, port)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError()
            connection = http.client.HTTPConnection(parts.hostname, port, timeout=min(12, remaining))
            # No second DNS lookup: pin the connection to a checked IP, including redirects.
            raw = socket.create_connection((addresses[0], port), timeout=min(12, remaining))
            connection.sock = raw
            try:
                if parts.scheme == "https":
                    connection.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=parts.hostname)
                target = parts.path or "/"
                if parts.query:
                    target += "?" + parts.query
                # http.client expects ASCII, while user-provided article paths may be Chinese.
                from urllib.parse import quote
                connection.request("GET", quote(target, safe="/%?=&:+,;@!$'()*~-._"), headers={
                    "User-Agent": "Booklight/0.3 (personal reading library)",
                    "Accept": "text/html,application/epub+zip,application/xml,application/json,*/*;q=0.5",
                    "Accept-Encoding": "identity",
                })
                response = connection.getresponse()
                if response.status in {301, 302, 303, 307, 308}:
                    location = response.getheader("Location")
                    if not location:
                        raise HTTPException(422, "链接跳转缺少目标地址")
                    url = public_url(urljoin(url, location))
                    continue
                if response.status != 200:
                    raise HTTPException(422, f"来源网站返回 {response.status}，可以改用粘贴正文")
                if response.getheader("Content-Encoding", "identity").lower() not in {"", "identity"}:
                    raise HTTPException(422, "来源返回了不支持的压缩内容，请改用下载后上传")
                content_type = response.getheader("Content-Type", "").lower()
                limit = max_bytes if "epub" in content_type or "octet-stream" in content_type or parts.path.lower().endswith(".epub") else min(max_bytes, 8 * 1024 * 1024)
                chunks = []
                size = 0
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError()
                    if connection.sock:
                        connection.sock.settimeout(min(12, remaining))
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > limit:
                        raise HTTPException(413, "远程文件超过导入大小限制")
                    chunks.append(chunk)
                return b"".join(chunks), url, content_type
            finally:
                connection.close()
                raw.close()
        raise HTTPException(422, "链接跳转次数过多")
    except (OSError, http.client.HTTPException, TimeoutError, UnicodeError):
        raise HTTPException(422, "下载失败或超时，请检查链接，或改用本地文件／粘贴正文") from None
