import './style.css';
import { initNebula } from './animations/nebula.js';
import { initReferralNexus } from './animations/referrals.js';
import { getState, subscribe } from './app/store.js';
import { initBindings } from './app/bindings.js';
import { initAppEvents } from './app/events.js';
import { initSafeArea } from './app/safeArea.js';
import { runBootstrap } from './app/bootstrap.js';
import { initUiShell } from './app/uiShell.js';
import { renderServerList } from './app/serverList.js';
import { applyHashRoute } from './app/navigation.js';

if (window.Telegram?.WebApp) {
    window.Telegram.WebApp.ready();
    window.Telegram.WebApp.expand();
}

document.body.style.background = 'transparent';

initSafeArea();
initUiShell();

(async () => {
    await runBootstrap();

    initBindings();

    const serverRoot = document.getElementById('server-list-root');
    const syncServers = () =>
        renderServerList(serverRoot, getState().servers || []);
    syncServers();
    subscribe(syncServers);

    const appEl = document.getElementById('app');
    if (appEl) {
        initAppEvents(appEl);
    }

    applyHashRoute();

    initReferralNexus(getState().referralCount);

    let lastReferralCount = getState().referralCount;
    subscribe((state) => {
        if (state.referralCount !== lastReferralCount) {
            lastReferralCount = state.referralCount;
            initReferralNexus(state.referralCount);
        }
    });

    setTimeout(() => {
        initNebula();

        if (appEl) {
            appEl.classList.remove('layout-bottom');
            appEl.classList.add('layout-top');
        }
    }, 100);
})();
