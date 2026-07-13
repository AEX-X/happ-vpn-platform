import { getState, setState } from './store.js';
import { initGlobe } from '../animations/globe.js';

const PAGE_IDS = ['home', 'ref', 'connect', 'servers', 'support'];

let globeInitialized = false;

function globePointsFromState() {
    const servers = getState().servers || [];
    return servers
        .filter((s) => typeof s.lat === 'number' && typeof s.lng === 'number')
        .map((s) => ({ lat: s.lat, lng: s.lng }));
}

export function navigateTo(targetPage) {
    const tw = window.Telegram?.WebApp;
    tw?.HapticFeedback?.impactOccurred?.('light');

    PAGE_IDS.forEach((page) => {
        document.getElementById(`page-${page}`)?.classList.remove('active');
        document.getElementById(`nav-${page}`)?.classList.remove('active');
    });

    document.getElementById(`page-${targetPage}`)?.classList.add('active');

    if (targetPage !== 'connect') {
        document.getElementById(`nav-${targetPage}`)?.classList.add('active');
    }

    if (targetPage === 'servers' && !globeInitialized) {
        setTimeout(() => {
            initGlobe(globePointsFromState());
            globeInitialized = true;
        }, 50);
    }

    const content = document.querySelector('.content');
    if (content) content.scrollTop = 0;

    setState({ currentPage: targetPage });
}

// Deep-link support (e.g. the portfolio demo links to `#servers` to open on the
// 3D globe). Leaves the app's default landing page unchanged otherwise.
export function applyHashRoute() {
    const hash = (window.location.hash || '').replace(/^#/, '');
    if (PAGE_IDS.includes(hash)) {
        navigateTo(hash);
    }
}
