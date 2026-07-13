# Protocol Research Lab — sanitized artifacts

This folder documents the **transport-protocol research** behind the platform's
mobile-entry pipeline: which censorship-resistant VPN protocols were evaluated,
how they were configured, and how they compared.

> ⚠️ **All values below are placeholders.** The real experiments ran against live
> servers; every IP, domain, UUID, key, password and secret path has been replaced
> with `<PLACEHOLDER>` tokens. Nothing here is a working credential.

## Why this exists

The `backend-bot` probe pipeline needs *mobile-entry* endpoints that survive
mobile-carrier DPI and SNI-based blocking. To pick the right transport, several
modern protocols were benchmarked on a **Hiddify Manager + Xray + Sing-box** stack.

## Protocols evaluated

| Protocol | Transport | Camouflage | Notes |
|---|---|---|---|
| **VLESS + Reality** (XTLS-Vision) | TCP / 443 | TLS-in-TLS, real-SNI borrowing (`vk.com`, `max.ru`) | Primary mobile-entry transport |
| **Hysteria2** | UDP / QUIC (h3) | HTTP/3 masquerade | High-throughput, brutal-congestion option |
| **TUIC v5** | UDP / QUIC (h3) | HTTP/3 masquerade | BBR congestion control, 0-RTT evaluated |
| **Hiddify front QUIC** | UDP / 443 | — | Panel-native front |

## Mobile-entry channels

Each probe run generates four raw client profiles so a phone can be tested against
two SNI-camouflage channels in two compatibility modes:

- **`vk` / `max`** — the borrowed real-SNI channel (`vk.com` vs `max.ru`), so the
  handshake looks like traffic to a domain the carrier won't block.
- **`compat` / `pure`** — `compat` keeps the widest client compatibility (extra
  fields for older apps); `pure` is the minimal spec-clean profile.

### Example: VLESS + Reality profile (sanitized)

```
vless://<UUID>@<SERVER_IP>:443?type=tcp&security=reality&encryption=none
  &flow=xtls-rprx-vision&fp=chrome&sni=vk.com&alpn=http%2F1.1
  &pbk=<REALITY_PUBLIC_KEY>&sid=<SHORT_ID>&spx=%2F#mobile-vk-pure
```

### Example: Hysteria2 (sanitized)

```yaml
server: <SERVER_HOST>:443
auth: <PASSWORD>
tls:
  sni: <SERVER_HOST>
  alpn: [h3]
```

### Example: TUIC v5 (sanitized)

```json
{
  "server": "<SERVER_HOST>:8443",
  "uuid": "<UUID>",
  "password": "<PASSWORD>",
  "congestion_control": "bbr",
  "zero_rtt_handshake": false,
  "alpn": ["h3"]
}
```

## Speedlab methodology

Each candidate was pulled as a **clean subscription bundle** (Hiddify-format and
Happ-format) and measured under the same conditions:

- throughput (down/up) through a local SOCKS proxy,
- handshake latency and time-to-first-byte,
- stability of the tunnel over a sustained transfer,
- behaviour over a mobile-carrier NAT (the reason mobile-entry exists).

The winning transport per server feeds the `backend-bot` verdict pipeline, which
records a per-IP-prefix reputation so flaky exit ranges are down-weighted over time.

## What was removed

The original raw artifacts (working `vless://` / Hysteria2 / TUIC configs, Hiddify
panel URLs, subscription blobs) were **removed** rather than committed — they were
live credentials. This README preserves the *engineering* they represent without
exposing any infrastructure.
