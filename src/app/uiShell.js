import { getState, subscribe } from './store.js';

function syncUi() {
    const { ui } = getState();
    const overlay = document.getElementById('app-loading-overlay');
    const banner = document.getElementById('app-error-banner');

    if (overlay) {
        overlay.hidden = !ui.loading;
        overlay.setAttribute('aria-busy', ui.loading ? 'true' : 'false');
    }

    if (banner) {
        if (ui.error) {
            banner.hidden = false;
            banner.textContent = ui.error;
        } else {
            banner.hidden = true;
            banner.textContent = '';
        }
    }
}

export function initUiShell() {
    syncUi();
    subscribe(() => syncUi());
}
