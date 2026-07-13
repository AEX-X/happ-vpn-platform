# Security Policy

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Instead, use GitHub's
private **"Report a vulnerability"** flow (the *Security* tab of this repository).
You'll get an acknowledgement within a few days.

## Secrets & sanitization

This repository is **sanitized**. No real server IPs, domains, VPN credentials, bot
tokens or SSH secrets are committed — every `.env` is git-ignored and only
`.env.example` placeholders are tracked. If you ever spot a real secret in the tree
or in the git history, please report it privately as above.

## Hardening highlights

- Telegram `initData` is verified with a constant-time HMAC and an `auth_date`
  freshness check (replay protection).
- The backend refuses to boot with a placeholder/short `JWT_SECRET` outside dev mode.
- The bot's admin filter fails **closed**.
- All remote shell commands are `shlex.quote`-escaped; SSH secrets are encrypted at rest.

## Supported versions

Only the `main` branch is supported.
