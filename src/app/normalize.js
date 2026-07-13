/**
 * Ответ GET /api/me -> поля store / data-bind.
 * @param {import('./types.js').MeResponse} raw
 */
export function normalizeMeResponse(raw) {
    const keys = Array.isArray(raw.keys) ? raw.keys : [];
    const keysList = keys.map((k) => ({
        tier: k.tier,
        daysLabel: k.days_label,
        preview: k.preview,
    }));

    const onlineCount = Array.isArray(raw.servers)
        ? raw.servers.filter((s) => s.online !== false).length
        : 0;

    return {
        vpnActive: Boolean(raw.vpn_active),
        heroStatus: raw.hero_status ?? '',
        activeConnectionKey: raw.active_connection_key ?? '',
        keysList,
        keysCountLabel: keysCountLabelRu(keysList.length),
        deviceCount: raw.device_count ?? 0,
        referralCount: raw.referral_count ?? 0,
        refHeroVal: raw.ref_hero_val ?? '',
        refBonusDays: raw.ref_bonus_days ?? '',
        refLink: raw.ref_link ?? '',
        serversOnlineBadge:
            raw.servers_online_badge ??
            (onlineCount > 0 ? `${onlineCount} онлайн` : ''),
        servers: Array.isArray(raw.servers) ? raw.servers : [],
        billing:
            raw.billing && typeof raw.billing === 'object'
                ? { enabled: Boolean(raw.billing.enabled) }
                : { enabled: false },
    };
}

function keysCountLabelRu(n) {
    const mod10 = n % 10;
    const mod100 = n % 100;
    if (mod100 >= 11 && mod100 <= 14) return `${n} ключей`;
    if (mod10 === 1) return `${n} ключ`;
    if (mod10 >= 2 && mod10 <= 4) return `${n} ключа`;
    return `${n} ключей`;
}
