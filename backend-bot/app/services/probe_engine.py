from __future__ import annotations

import ipaddress
import socket
from pathlib import Path

from app.config import get_settings
from app.crypto import decrypt_secret
from app.models import ServerProfile
from app.services.probe_profiles import (
    build_haproxy_config,
    build_nginx_config,
    build_nftables_config,
    build_server_config,
    build_sysctl_config,
    generate_probe_profile,
    write_client_profiles,
)
from app.services.ssh_ops import (
    ServerAccess,
    connect,
    ensure_key_on_conn,
    run,
    run_on_conn,
    write_files_on_conn,
)


INSTALL_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y curl jq unzip nftables ca-certificates haproxy nginx iproute2
if ! command -v xray >/dev/null 2>&1; then
  curl -fsSL https://github.com/XTLS/Xray-install/raw/main/install-release.sh -o /tmp/install-release.sh
  bash /tmp/install-release.sh install
fi
mkdir -p /opt/mobile-entry/static
systemctl enable xray haproxy nginx nftables
rm -f /etc/nginx/sites-enabled/default
"""


VERIFY_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
sysctl --system >/tmp/probe-sysctl.log 2>&1 || true
systemctl restart nftables
haproxy -c -f /etc/haproxy/haproxy.cfg
/usr/local/bin/xray run -test -config /usr/local/etc/xray/config.json
nginx -t
systemctl restart xray haproxy nginx
sleep 3
ss -ltnp | grep -E ':(22|80|443|1443|2443) ' >/dev/null

probe_one() {
  local name="$1"
  local config="/opt/mobile-entry/static/${name}"
  local log="/tmp/${name}.log"
  pkill -f "xray run -c ${config}" >/dev/null 2>&1 || true
  /usr/local/bin/xray run -c "${config}" >"${log}" 2>&1 &
  local pid=$!
  trap "kill ${pid} >/dev/null 2>&1 || true" RETURN
  for _ in $(seq 1 20); do
    if curl --socks5-hostname 127.0.0.1:10808 -fsS --max-time 10 https://api.ipify.org >/tmp/probe-ip.txt 2>/tmp/probe-curl.err; then
      kill ${pid} >/dev/null 2>&1 || true
      wait ${pid} >/dev/null 2>&1 || true
      trap - RETURN
      return 0
    fi
    sleep 1
  done
  kill ${pid} >/dev/null 2>&1 || true
  wait ${pid} >/dev/null 2>&1 || true
  trap - RETURN
  return 1
}

probe_one mobile-vk.pure.json
probe_one mobile-max.pure.json
"""


CLEANUP_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
systemctl stop xray haproxy nginx >/dev/null 2>&1 || true
rm -f /usr/local/etc/xray/config.json
rm -f /etc/haproxy/haproxy.cfg
rm -f /etc/nginx/conf.d/mobile-entry.conf
rm -f /etc/sysctl.d/99-mobile-entry.conf
rm -f /etc/nftables.conf
rm -rf /opt/mobile-entry
systemctl start nftables >/dev/null 2>&1 || true
"""


REMOTE_PUBLIC_KEY = (
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKIJti3jlZz357h2oBp1ipM+VYDy8mX7q4K6bFYeigru happ-vps"
)


def _server_access(profile: ServerProfile) -> ServerAccess:
    return ServerAccess(
        host=profile.host,
        port=profile.port,
        user=profile.ssh_user,
        auth_type=profile.auth_type,
        secret=decrypt_secret(profile.encrypted_secret),
    )


def _resolve_target_ip(profile: ServerProfile) -> str:
    try:
        return str(ipaddress.ip_address(profile.host))
    except ValueError:
        return socket.gethostbyname(profile.host)


async def deploy_probe(profile: ServerProfile, run_key: str) -> tuple[str, dict[str, Path]]:
    settings = get_settings()
    access = _server_access(profile)
    async with await connect(access) as conn:
        await ensure_key_on_conn(conn, access, REMOTE_PUBLIC_KEY)
        await run_on_conn(
            conn, access, INSTALL_SCRIPT, timeout=settings.probe_command_timeout, sudo=True
        )

        target_ip = _resolve_target_ip(profile)
        vk = generate_probe_profile("vk", "vk.com", "vk.com:443", 1443, "Мобильный VK Reality")
        mx = generate_probe_profile("max", "max.ru", "max.ru:443", 2443, "Мобильный MAX Reality")

        cache_dir = settings.cache_dir_path / run_key
        files = write_client_profiles(cache_dir, target_ip, vk, mx)

        remote_files = {
            "/usr/local/etc/xray/config.json": build_server_config(vk, mx),
            "/etc/haproxy/haproxy.cfg": build_haproxy_config(vk, mx),
            "/etc/nginx/conf.d/mobile-entry.conf": build_nginx_config(),
            "/etc/sysctl.d/99-mobile-entry.conf": build_sysctl_config(),
            "/etc/nftables.conf": build_nftables_config(),
            "/opt/mobile-entry/static/mobile-vk.compat.json": files[
                "mobile-vk.compat.json"
            ].read_text(encoding="utf-8"),
            "/opt/mobile-entry/static/mobile-vk.pure.json": files[
                "mobile-vk.pure.json"
            ].read_text(encoding="utf-8"),
            "/opt/mobile-entry/static/mobile-max.compat.json": files[
                "mobile-max.compat.json"
            ].read_text(encoding="utf-8"),
            "/opt/mobile-entry/static/mobile-max.pure.json": files[
                "mobile-max.pure.json"
            ].read_text(encoding="utf-8"),
            "/opt/mobile-entry/static/mobile-meta.json": files["mobile-meta.json"].read_text(
                encoding="utf-8"
            ),
        }
        await write_files_on_conn(conn, access, remote_files)
        await run_on_conn(
            conn, access, VERIFY_SCRIPT, timeout=settings.probe_command_timeout, sudo=True
        )

        return target_ip, files


async def cleanup_probe(profile: ServerProfile, run_key: str) -> None:
    _ = run_key
    access = _server_access(profile)
    await run(access, CLEANUP_SCRIPT, timeout=get_settings().probe_command_timeout, sudo=True)
