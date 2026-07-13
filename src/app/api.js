/** @typedef {import('./types.js').MeResponse} MeResponse */

const TOKEN_KEY = 'happ.access_token';

function requestUrl(path) {
    const base = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/$/, '');
    if (base) return `${base}${path}`;
    return path;
}

export function shouldUseMock() {
    if (import.meta.env.VITE_USE_API_MOCK === 'true') return true;
    if (import.meta.env.VITE_USE_API_MOCK === 'false') return false;
    const base = (import.meta.env.VITE_API_BASE_URL || '').trim();
    if (!base && import.meta.env.DEV) return true;
    if (!base && import.meta.env.PROD) return true;
    return false;
}

export function getStoredToken() {
    try {
        return sessionStorage.getItem(TOKEN_KEY);
    } catch {
        return null;
    }
}

function setStoredToken(token) {
    try {
        if (token) sessionStorage.setItem(TOKEN_KEY, token);
        else sessionStorage.removeItem(TOKEN_KEY);
    } catch {
        /* ignore */
    }
}

/**
 * @param {MeResponse} fixture
 * @returns {Promise<MeResponse>}
 */
export async function bootstrapAppData(fixture) {
    if (shouldUseMock()) {
        return structuredClone
            ? structuredClone(fixture)
            : JSON.parse(JSON.stringify(fixture));
    }

    const initData = window.Telegram?.WebApp?.initData || '';

    const authBody =
        initData.length > 0
            ? { init_data: initData }
            : import.meta.env.DEV
              ? { telegram_id: 1000000001 }
              : { init_data: '' };

    const authRes = await fetch(requestUrl('/api/auth/telegram'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(authBody),
    });

    if (!authRes.ok) {
        const t = await authRes.text();
        throw new Error(t || `Ошибка входа (${authRes.status})`);
    }

    const authJson = await authRes.json();
    const token = authJson.access_token;
    if (!token) throw new Error('Нет токена в ответе');
    setStoredToken(token);

    const meRes = await fetch(requestUrl('/api/me'), {
        headers: { Authorization: `Bearer ${token}` },
    });

    if (!meRes.ok) {
        const t = await meRes.text();
        throw new Error(t || `Ошибка данных (${meRes.status})`);
    }

    return meRes.json();
}

export function clearStoredToken() {
    setStoredToken(null);
}
