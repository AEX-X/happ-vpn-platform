/**
 * Рендер списка серверов из state.servers.
 * @param {import('./types.js').MeServer[]} servers
 */
export function renderServerList(container, servers) {
    if (!container) return;

    const list = Array.isArray(servers) ? servers : [];
    container.innerHTML = list
        .map(
            (s) => `
        <div class="server-item" data-action="selectServer" data-server-name="${escapeAttr(s.name)}">
            <div class="srv-flag">${s.flag_emoji}</div>
            <div class="srv-info">
                <div class="srv-name">${escapeHtml(s.name)}${
                s.pro
                    ? ' <span class="badge pro">PRO</span>'
                    : ''
            }</div>
                <div class="srv-ping">${Number(s.ping_ms)} ms</div>
            </div>
            <div class="srv-dot ${s.online === false ? '' : 'green'}"></div>
        </div>`
        )
        .join('');
}

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function escapeAttr(str) {
    return escapeHtml(str).replace(/'/g, '&#39;');
}
