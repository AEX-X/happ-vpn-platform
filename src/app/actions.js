/**
 * Действия UI и заглушки под будущий API.
 */
import { getState } from './store.js';

function hapticLight() {
    window.Telegram?.WebApp?.HapticFeedback?.impactOccurred?.('light');
}

export function runMockAlert(message) {
    hapticLight();
    const text = `${message}\n\n(Скоро будет доступно)`;
    const tw = window.Telegram?.WebApp;
    if (tw?.showAlert) {
        tw.showAlert(text);
    } else {
        window.alert(`${message} (Скоро)`);
    }
}

export function runInfoAlert(message) {
    hapticLight();
    const tw = window.Telegram?.WebApp;
    if (tw?.showAlert) {
        tw.showAlert(message);
    } else {
        window.alert(message);
    }
}

/** @type {Record<string, (el: HTMLElement) => void | Promise<void>>} */
export const actionHandlers = {
    selectServer(el) {
        const name = el.dataset.serverName || '';
        runMockAlert(`Смена сервера: ${name}`);
    },

    mockAlert(el) {
        const message = el.dataset.message || '';
        if (message) runMockAlert(message);
    },

    async copyKey(el) {
        const i = parseInt(el.dataset.keyIndex ?? '0', 10);
        const keys = getState().keysList || [];
        const text = keys[i]?.preview;
        if (!text) {
            runInfoAlert('Нет данных ключа');
            return;
        }
        try {
            await navigator.clipboard.writeText(text);
            runInfoAlert('Скопировано');
        } catch {
            runInfoAlert('Не удалось скопировать');
        }
    },
};
