from __future__ import annotations

from pathlib import Path
import shlex

from app.config import get_settings
from app.types import DistributorBundle

import asyncssh


async def publish_probe_bundle(run_key: str, files: dict[str, Path]) -> DistributorBundle:
    settings = get_settings()
    private_key = settings.distributor_private_key
    conn_kwargs = {
        "host": settings.distributor_host,
        "port": settings.distributor_port,
        "username": settings.distributor_user,
        "known_hosts": None,
    }
    if private_key:
        conn_kwargs["client_keys"] = [asyncssh.import_private_key(private_key)]
    elif settings.distributor_ssh_password:
        conn_kwargs["password"] = settings.distributor_ssh_password
    else:
        raise RuntimeError("Distributor SSH credentials are not configured")

    remote_dir = f"{settings.distributor_static_root}/{run_key}"
    symlink_target = (
        f"{settings.distributor_hiddify_static_dir}/{settings.distributor_static_alias}"
    )

    async with await asyncssh.connect(**conn_kwargs) as conn:
        await conn.run(
            f"mkdir -p {shlex.quote(settings.distributor_static_root)} {shlex.quote(remote_dir)}",
            check=True,
        )
        await conn.run(
            f"ln -sfn {shlex.quote(settings.distributor_static_root)} {shlex.quote(symlink_target)}",
            check=True,
        )
        async with conn.start_sftp_client() as sftp:
            for local_path in files.values():
                remote_path = f"{remote_dir}/{local_path.name}"
                async with sftp.open(remote_path, "w") as remote_file:
                    await remote_file.write(local_path.read_text(encoding='utf-8'))

    base_url = f"{settings.distributor_static_url_prefix.rstrip('/')}/{run_key}"
    return DistributorBundle(
        base_url=base_url,
        vk_compat_url=f"{base_url}/mobile-vk.compat.json",
        vk_pure_url=f"{base_url}/mobile-vk.pure.json",
        max_compat_url=f"{base_url}/mobile-max.compat.json",
        max_pure_url=f"{base_url}/mobile-max.pure.json",
    )


async def delete_probe_bundle(run_key: str) -> None:
    settings = get_settings()
    private_key = settings.distributor_private_key
    conn_kwargs = {
        "host": settings.distributor_host,
        "port": settings.distributor_port,
        "username": settings.distributor_user,
        "known_hosts": None,
    }
    if private_key:
        conn_kwargs["client_keys"] = [asyncssh.import_private_key(private_key)]
    elif settings.distributor_ssh_password:
        conn_kwargs["password"] = settings.distributor_ssh_password
    else:
        raise RuntimeError("Distributor SSH credentials are not configured")

    remote_dir = f"{settings.distributor_static_root}/{run_key}"
    async with await asyncssh.connect(**conn_kwargs) as conn:
        await conn.run(f"rm -rf {shlex.quote(remote_dir)}", check=True)
