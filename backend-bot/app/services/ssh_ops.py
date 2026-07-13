from __future__ import annotations

import asyncio
import shlex
import uuid
from dataclasses import dataclass

import asyncssh

from app.config import get_settings


@dataclass(slots=True)
class ServerAccess:
    host: str
    port: int
    user: str
    auth_type: str
    secret: str


def _connection_kwargs(access: ServerAccess) -> dict:
    kwargs = {
        "host": access.host,
        "port": access.port,
        "username": access.user,
        "known_hosts": None,
        "connect_timeout": get_settings().probe_connect_timeout,
    }
    if access.auth_type == "password":
        kwargs["password"] = access.secret
    else:
        kwargs["client_keys"] = [asyncssh.import_private_key(access.secret)]
    return kwargs


def _wrap_command(access: ServerAccess, command: str, *, sudo: bool) -> str:
    shell_command = f"bash -lc {shlex.quote(command)}"
    if sudo and access.user != "root":
        return f"sudo {shell_command}"
    return shell_command


async def connect(access: ServerAccess) -> asyncssh.SSHClientConnection:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            return await asyncssh.connect(**_connection_kwargs(access))
        except (TimeoutError, OSError, asyncssh.Error) as exc:
            last_error = exc
            if attempt == 2:
                break
            await asyncio.sleep(2 * (attempt + 1))
    assert last_error is not None
    raise last_error


async def run(
    access: ServerAccess,
    command: str,
    *,
    check: bool = True,
    timeout: int | None = None,
    sudo: bool = False,
) -> asyncssh.SSHCompletedProcess:
    async with await connect(access) as conn:
        result = await asyncio.wait_for(
            conn.run(_wrap_command(access, command, sudo=sudo), check=check),
            timeout=timeout or get_settings().probe_command_timeout,
        )
        return result


async def run_on_conn(
    conn: asyncssh.SSHClientConnection,
    access: ServerAccess,
    command: str,
    *,
    check: bool = True,
    timeout: int | None = None,
    sudo: bool = False,
) -> asyncssh.SSHCompletedProcess:
    return await asyncio.wait_for(
        conn.run(_wrap_command(access, command, sudo=sudo), check=check),
        timeout=timeout or get_settings().probe_command_timeout,
    )


async def write_files(access: ServerAccess, files: dict[str, str]) -> None:
    async with await connect(access) as conn:
        await write_files_on_conn(conn, access, files)


async def write_files_on_conn(
    conn: asyncssh.SSHClientConnection,
    access: ServerAccess,
    files: dict[str, str],
) -> None:
    async with conn.start_sftp_client() as sftp:
        for path, content in files.items():
            dirname = path.rsplit("/", 1)[0]
            if access.user == "root":
                await conn.run(f"mkdir -p {shlex.quote(dirname)}", check=True)
                async with sftp.open(path, "w") as remote_file:
                    await remote_file.write(content)
                continue

            temp_path = f"/tmp/codex-upload-{uuid.uuid4().hex}"
            async with sftp.open(temp_path, "w") as remote_file:
                await remote_file.write(content)
            await conn.run(
                " && ".join(
                    [
                        f"sudo mkdir -p {shlex.quote(dirname)}",
                        f"sudo cp {shlex.quote(temp_path)} {shlex.quote(path)}",
                        f"rm -f {shlex.quote(temp_path)}",
                    ]
                ),
                check=True,
            )


async def ensure_key(access: ServerAccess, public_key: str) -> None:
    if access.auth_type != "password":
        return
    script = (
        "mkdir -p ~/.ssh && chmod 700 ~/.ssh && "
        "touch ~/.ssh/authorized_keys && "
        f"grep -qxF {shlex.quote(public_key)} ~/.ssh/authorized_keys || "
        f"printf '%s\\n' {shlex.quote(public_key)} >> ~/.ssh/authorized_keys && "
        "chmod 600 ~/.ssh/authorized_keys"
    )
    await run(access, script)


async def ensure_key_on_conn(
    conn: asyncssh.SSHClientConnection,
    access: ServerAccess,
    public_key: str,
) -> None:
    if access.auth_type != "password":
        return
    script = (
        "mkdir -p ~/.ssh && chmod 700 ~/.ssh && "
        "touch ~/.ssh/authorized_keys && "
        f"grep -qxF {shlex.quote(public_key)} ~/.ssh/authorized_keys || "
        f"printf '%s\\n' {shlex.quote(public_key)} >> ~/.ssh/authorized_keys && "
        "chmod 600 ~/.ssh/authorized_keys"
    )
    await run_on_conn(conn, access, script)
