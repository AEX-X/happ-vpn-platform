import { navigateTo } from './navigation.js';
import { actionHandlers } from './actions.js';

export function initAppEvents(root) {
    root.addEventListener('click', (event) => {
        const navTarget = event.target.closest('[data-nav]');
        if (navTarget) {
            const page = navTarget.dataset.nav;
            if (page) navigateTo(page);
            return;
        }

        const actionTarget = event.target.closest('[data-action]');
        if (actionTarget) {
            const name = actionTarget.dataset.action;
            if (name && actionHandlers[name]) {
                void actionHandlers[name](actionTarget);
            }
            return;
        }
    });
}
