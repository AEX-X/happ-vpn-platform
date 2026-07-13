/**
 * Слой состояния: данные из GET /api/me (через normalize) + навигация + UI.
 */
import meFixture from './fixtures/me.json';
import { normalizeMeResponse } from './normalize.js';

function buildDataSlice() {
    return normalizeMeResponse(meFixture);
}

const dataSlice = buildDataSlice();

const initialState = {
    ...dataSlice,
    currentPage: 'home',
    ui: {
        loading: true,
        error: null,
        bootstrapped: false,
    },
    authToken: null,
};

let state = structuredClone
    ? structuredClone(initialState)
    : JSON.parse(JSON.stringify(initialState));

const listeners = new Set();

export function getState() {
    return state;
}

export function subscribe(listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
}

export function setState(patch) {
    state = { ...state, ...patch };
    listeners.forEach((fn) => fn(state));
}

export function resetState() {
    const next = {
        ...buildDataSlice(),
        currentPage: 'home',
        ui: {
            loading: false,
            error: null,
            bootstrapped: true,
        },
        authToken: null,
    };
    state = structuredClone
        ? structuredClone(next)
        : JSON.parse(JSON.stringify(next));
    listeners.forEach((fn) => fn(state));
}
