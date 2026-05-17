"""Server that receives hook messages from clawd-tank-notify.

Uses a Unix domain socket on POSIX and a localhost TCP socket on Windows
(Windows has AF_UNIX, but asyncio.start_unix_server is POSIX-only).
"""

import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Callable, Awaitable

logger = logging.getLogger("clawd-tank.socket")

IS_WINDOWS = sys.platform == "win32"

SOCKET_PATH = Path.home() / ".clawd-tank" / "sock"
# Windows: daemon writes its bound TCP port here so clients can read it.
PORT_PATH = Path.home() / ".clawd-tank" / "sock.port"


class SocketServer:
    """Listens for newline-delimited JSON messages from clawd-tank-notify."""

    def __init__(self, on_message: Callable[[dict], Awaitable[None]],
                 socket_path: Path = SOCKET_PATH):
        self._on_message = on_message
        self._socket_path = socket_path
        self._server: asyncio.Server | None = None
        self._port: int | None = None

    async def start(self) -> None:
        if IS_WINDOWS:
            await self._start_tcp()
        else:
            await self._start_unix()

    async def _start_unix(self) -> None:
        self._socket_path.parent.mkdir(parents=True, exist_ok=True)
        if self._socket_path.exists():
            self._socket_path.unlink()
        self._server = await asyncio.start_unix_server(
            self._handle_client, path=str(self._socket_path)
        )
        os.chmod(self._socket_path, 0o600)
        logger.info("Listening on %s", self._socket_path)

    async def _start_tcp(self) -> None:
        PORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._server = await asyncio.start_server(
            self._handle_client, host="127.0.0.1", port=0
        )
        sock = self._server.sockets[0]
        self._port = sock.getsockname()[1]
        PORT_PATH.write_text(str(self._port))
        logger.info("Listening on tcp://127.0.0.1:%d", self._port)

    async def _handle_client(self, reader: asyncio.StreamReader,
                              writer: asyncio.StreamWriter) -> None:
        # Messages are newline-delimited JSON. readline() gives a clean
        # message boundary regardless of TCP/socket buffering.
        try:
            line = await asyncio.wait_for(reader.readline(), timeout=5.0)
            if line:
                try:
                    msg = json.loads(line.decode("utf-8"))
                    await self._on_message(msg)
                except json.JSONDecodeError:
                    logger.error("Received malformed JSON: %r", line[:200])
        except TimeoutError:
            logger.warning("Timed out waiting for message from client")
        except Exception:
            logger.exception("Unexpected error handling socket message")
        finally:
            writer.close()
            await writer.wait_closed()

    async def stop(self) -> None:
        if self._server:
            self._server.close()
            await self._server.wait_closed()
        if IS_WINDOWS:
            if PORT_PATH.exists():
                PORT_PATH.unlink()
        else:
            if self._socket_path.exists():
                self._socket_path.unlink()
