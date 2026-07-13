/**
 * Дополнительные отступы из Telegram WebApp (viewportChanged).
 * Базовые safe-area задаются в CSS через env().
 */

function applyTelegramInsets() {
    const tg = window.Telegram?.WebApp;
    const root = document.documentElement;

    if (!tg?.safeAreaInset && !tg?.contentSafeAreaInset) {
        root.style.setProperty('--tg-inset-top', '0px');
        root.style.setProperty('--tg-inset-bottom', '0px');
        root.style.setProperty('--tg-inset-left', '0px');
        root.style.setProperty('--tg-inset-right', '0px');
        return;
    }

    const safe = tg.safeAreaInset || {};
    const content = tg.contentSafeAreaInset || {};

    root.style.setProperty(
        '--tg-inset-top',
        `${Math.max(safe.top || 0, content.top || 0)}px`
    );
    root.style.setProperty(
        '--tg-inset-bottom',
        `${Math.max(safe.bottom || 0, content.bottom || 0)}px`
    );
    root.style.setProperty(
        '--tg-inset-left',
        `${Math.max(safe.left || 0, content.left || 0)}px`
    );
    root.style.setProperty(
        '--tg-inset-right',
        `${Math.max(safe.right || 0, content.right || 0)}px`
    );
}

export function initSafeArea() {
    applyTelegramInsets();
    window.Telegram?.WebApp?.onEvent?.('viewportChanged', applyTelegramInsets);
}
