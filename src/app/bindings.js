import { getState, subscribe } from './store.js';

function getByPath(obj, path) {
    if (!path) return undefined;
    return path.split('.').reduce((acc, key) => {
        if (acc == null) return undefined;
        return acc[key];
    }, obj);
}

export function applyBindings(root = document) {
    const s = getState();
    root.querySelectorAll('[data-bind]').forEach((el) => {
        const path = el.dataset.bind;
        const val = getByPath(s, path);
        if (val !== undefined && val !== null) {
            el.textContent = String(val);
        }
    });
}

export function initBindings() {
    applyBindings();
    subscribe(() => applyBindings());
}
