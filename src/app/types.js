/**
 * Контракт GET /api/me (бекенд, snake_case). Marzban не используется.
 *
 * @typedef {Object} MeServer
 * @property {string} id
 * @property {string} flag_emoji
 * @property {string} name
 * @property {number} ping_ms
 * @property {boolean} [pro]
 * @property {boolean} [online]
 * @property {number} lat
 * @property {number} lng
 */

/**
 * @typedef {Object} MeKey
 * @property {string} tier
 * @property {string} days_label
 * @property {string} preview
 */

/**
 * @typedef {Object} MeResponse
 * @property {boolean} vpn_active
 * @property {string} hero_status
 * @property {string} active_connection_key
 * @property {MeKey[]} keys
 * @property {number} device_count
 * @property {number} referral_count
 * @property {string} ref_hero_val
 * @property {string} ref_bonus_days
 * @property {string} ref_link
 * @property {string} [servers_online_badge]
 * @property {MeServer[]} servers
 * @property {{ enabled?: boolean }} [billing]
 */

export {};
