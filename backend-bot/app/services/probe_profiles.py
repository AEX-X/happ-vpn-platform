from __future__ import annotations

import base64
import json
import secrets
import uuid
from dataclasses import dataclass
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import x25519


@dataclass(slots=True)
class ProbeProfile:
    name: str
    uuid: str
    private_key: str
    public_key: str
    short_id: str
    server_name: str
    dest: str
    internal_port: int
    remark: str


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def generate_probe_profile(name: str, server_name: str, dest: str, internal_port: int, remark: str) -> ProbeProfile:
    private = x25519.X25519PrivateKey.generate()
    public = private.public_key()
    private_bytes = private.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_bytes = public.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return ProbeProfile(
        name=name,
        uuid=str(uuid.uuid4()),
        private_key=_b64url(private_bytes),
        public_key=_b64url(public_bytes),
        short_id=secrets.token_hex(8),
        server_name=server_name,
        dest=dest,
        internal_port=internal_port,
        remark=remark,
    )


def build_server_config(vk: ProbeProfile, mx: ProbeProfile) -> str:
    config = {
        "log": {"loglevel": "warning"},
        "inbounds": [
            {
                "tag": "mobile_vk_reality_1443",
                "listen": "127.0.0.1",
                "port": vk.internal_port,
                "protocol": "vless",
                "settings": {
                    "clients": [{"id": vk.uuid, "email": "mobile-vk@probe.local", "flow": "xtls-rprx-vision"}],
                    "decryption": "none",
                },
                "streamSettings": {
                    "network": "tcp",
                    "security": "reality",
                    "realitySettings": {
                        "show": False,
                        "dest": vk.dest,
                        "xver": 0,
                        "serverNames": [vk.server_name],
                        "privateKey": vk.private_key,
                        "shortIds": [vk.short_id],
                    },
                    "sockopt": {"tcpFastOpen": True},
                },
                "sniffing": {"enabled": False},
            },
            {
                "tag": "mobile_max_reality_2443",
                "listen": "127.0.0.1",
                "port": mx.internal_port,
                "protocol": "vless",
                "settings": {
                    "clients": [{"id": mx.uuid, "email": "mobile-max@probe.local", "flow": "xtls-rprx-vision"}],
                    "decryption": "none",
                },
                "streamSettings": {
                    "network": "tcp",
                    "security": "reality",
                    "realitySettings": {
                        "show": False,
                        "dest": mx.dest,
                        "xver": 0,
                        "serverNames": [mx.server_name],
                        "privateKey": mx.private_key,
                        "shortIds": [mx.short_id],
                    },
                    "sockopt": {"tcpFastOpen": True},
                },
                "sniffing": {"enabled": False},
            },
        ],
        "outbounds": [
            {"protocol": "freedom", "tag": "direct"},
            {"protocol": "blackhole", "tag": "block"},
        ],
    }
    return json.dumps(config, ensure_ascii=False, indent=2) + "\n"


def build_haproxy_config(vk: ProbeProfile, mx: ProbeProfile) -> str:
    return f"""global
    daemon
    maxconn 4096
    log /dev/log local0
    log /dev/log local1 notice

defaults
    mode tcp
    log global
    option dontlognull
    timeout connect 10s
    timeout client 2m
    timeout server 2m

frontend reality_in_443
    bind *:443
    tcp-request inspect-delay 5s
    tcp-request content accept if {{ req.ssl_hello_type 1 }}
    use_backend reality_vk_{vk.internal_port} if {{ req.ssl_sni -i {vk.server_name} }}
    use_backend reality_max_{mx.internal_port} if {{ req.ssl_sni -i {mx.server_name} }}
    tcp-request content reject

backend reality_vk_{vk.internal_port}
    server reality_vk 127.0.0.1:{vk.internal_port}

backend reality_max_{mx.internal_port}
    server reality_max 127.0.0.1:{mx.internal_port}
"""


def build_sysctl_config() -> str:
    return """net.core.default_qdisc=fq
net.ipv4.tcp_congestion_control=bbr
net.ipv4.tcp_fastopen=3
net.ipv4.tcp_mtu_probing=1
net.ipv4.tcp_slow_start_after_idle=0
net.ipv4.tcp_tw_reuse=1
net.core.rmem_default=1048576
net.core.wmem_default=1048576
net.core.rmem_max=16777216
net.core.wmem_max=16777216
net.ipv4.tcp_rmem=4096 131072 16777216
net.ipv4.tcp_wmem=4096 16384 16777216
vm.swappiness=1
"""


def build_nftables_config() -> str:
    return """flush ruleset

table inet filter {
  chain input {
    type filter hook input priority 0;
    policy drop;
    iif lo accept
    ct state established,related accept
    tcp dport {22,80,443} accept
    ip protocol icmp accept
    ip6 nexthdr icmpv6 accept
  }
  chain forward {
    type filter hook forward priority 0;
    policy drop;
  }
  chain output {
    type filter hook output priority 0;
    policy accept;
  }
}
"""


def build_nginx_config() -> str:
    return """server {
  listen 80 default_server;
  listen [::]:80 default_server;
  server_name _;
  root /opt/mobile-entry/static;
  autoindex on;
  location / {
    try_files $uri $uri/ =404;
  }
}
"""


def build_client_profile(profile: ProbeProfile, server_ip: str, mode: str) -> dict:
    if mode == "pure":
        return {
            "log": {"loglevel": "warning"},
            "dns": {"queryStrategy": "UseIPv4", "servers": ["1.1.1.1", "1.0.0.1"]},
            "inbounds": [
                {
                    "listen": "127.0.0.1",
                    "port": 10808,
                    "protocol": "socks",
                    "settings": {"auth": "noauth", "udp": True},
                    "tag": "socks",
                }
            ],
            "outbounds": [
                {
                    "mux": {
                        "enabled": False,
                        "concurrency": -1,
                        "xudpConcurrency": 8,
                        "xudpProxyUDP443": "",
                    },
                    "protocol": "vless",
                    "settings": {
                        "vnext": [
                            {
                                "address": server_ip,
                                "port": 443,
                                "users": [
                                    {
                                        "encryption": "none",
                                        "flow": "xtls-rprx-vision",
                                        "id": profile.uuid,
                                        "level": 8,
                                        "security": "auto",
                                    }
                                ],
                            }
                        ]
                    },
                    "streamSettings": {
                        "network": "tcp",
                        "security": "reality",
                        "realitySettings": {
                            "allowInsecure": False,
                            "fingerprint": "chrome",
                            "publicKey": profile.public_key,
                            "serverName": profile.server_name,
                            "shortId": profile.short_id,
                            "show": False,
                            "spiderX": "/",
                        },
                        "tcpSettings": {"header": {"type": "none"}},
                    },
                    "tag": "proxy",
                },
                {"protocol": "freedom", "settings": {"domainStrategy": "UseIP"}, "tag": "direct"},
                {"protocol": "blackhole", "settings": {"response": {"type": "http"}}, "tag": "block"},
            ],
        }

    return {
        "dns": {
            "hosts": {"domain:googleapis.cn": "googleapis.com"},
            "queryStrategy": "UseIPv4",
            "servers": [
                "1.1.1.1",
                {"address": "1.1.1.1", "domains": [], "port": 53},
                {"address": "8.8.8.8", "domains": [], "port": 53},
            ],
        },
        "inbounds": [
            {
                "listen": "127.0.0.1",
                "port": 10808,
                "protocol": "socks",
                "settings": {"auth": "noauth", "udp": True, "userLevel": 8},
                "sniffing": {"destOverride": ["http", "tls", "quic"], "enabled": True},
                "tag": "socks",
            },
            {
                "listen": "127.0.0.1",
                "port": 10809,
                "protocol": "http",
                "settings": {"userLevel": 8},
                "sniffing": {"destOverride": ["http", "tls", "quic"], "enabled": True},
                "tag": "http",
            },
            {
                "listen": "127.0.0.1",
                "port": 11111,
                "protocol": "dokodemo-door",
                "settings": {"address": "127.0.0.1"},
                "tag": "metrics_in",
            },
        ],
        "log": {"loglevel": "warning"},
        "metrics": {"tag": "metrics_out"},
        "outbounds": [
            {
                "mux": {
                    "concurrency": -1,
                    "enabled": False,
                    "xudpConcurrency": 8,
                    "xudpProxyUDP443": "",
                },
                "protocol": "vless",
                "settings": {
                    "vnext": [
                        {
                            "address": server_ip,
                            "port": 443,
                            "users": [
                                {
                                    "encryption": "none",
                                    "flow": "xtls-rprx-vision",
                                    "id": profile.uuid,
                                    "level": 8,
                                    "security": "auto",
                                }
                            ],
                        }
                    ]
                },
                "streamSettings": {
                    "network": "tcp",
                    "realitySettings": {
                        "allowInsecure": False,
                        "fingerprint": "chrome",
                        "publicKey": profile.public_key,
                        "serverName": profile.server_name,
                        "shortId": profile.short_id,
                        "show": False,
                        "spiderX": "/",
                    },
                    "security": "reality",
                    "tcpSettings": {"header": {"type": "none"}},
                },
                "tag": "proxy",
            },
            {"protocol": "freedom", "settings": {"domainStrategy": "UseIP"}, "tag": "direct"},
            {"protocol": "blackhole", "settings": {"response": {"type": "http"}}, "tag": "block"},
        ],
        "policy": {
            "levels": {
                "0": {"statsUserDownlink": True, "statsUserUplink": True},
                "8": {"connIdle": 300, "downlinkOnly": 1, "handshake": 4, "uplinkOnly": 1},
            },
            "system": {
                "statsInboundDownlink": True,
                "statsInboundUplink": True,
                "statsOutboundDownlink": True,
                "statsOutboundUplink": True,
            },
        },
        "remarks": profile.remark,
        "routing": {
            "domainStrategy": "IPIfNonMatch",
            "rules": [
                {"inboundTag": ["metrics_in"], "outboundTag": "metrics_out"},
                {"inboundTag": ["socks"], "outboundTag": "proxy", "port": "53"},
                {"ip": ["1.1.1.1"], "outboundTag": "proxy", "port": "53"},
                {"ip": ["8.8.8.8"], "outboundTag": "direct", "port": "53"},
            ],
        },
        "stats": {},
    }


def write_client_profiles(cache_dir: Path, server_ip: str, vk: ProbeProfile, mx: ProbeProfile) -> dict[str, Path]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "mobile-vk.compat.json": build_client_profile(vk, server_ip, "compat"),
        "mobile-vk.pure.json": build_client_profile(vk, server_ip, "pure"),
        "mobile-max.compat.json": build_client_profile(mx, server_ip, "compat"),
        "mobile-max.pure.json": build_client_profile(mx, server_ip, "pure"),
        "mobile-meta.json": {
            "server_ip": server_ip,
            "vk": {
                "uuid": vk.uuid,
                "public_key": vk.public_key,
                "short_id": vk.short_id,
                "server_name": vk.server_name,
            },
            "max": {
                "uuid": mx.uuid,
                "public_key": mx.public_key,
                "short_id": mx.short_id,
                "server_name": mx.server_name,
            },
        },
    }
    out: dict[str, Path] = {}
    for filename, payload in files.items():
        target = cache_dir / filename
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out[filename] = target
    return out
