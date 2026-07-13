import meFixture from './fixtures/me.json';
import { normalizeMeResponse } from './normalize.js';
import { setState } from './store.js';
import { bootstrapAppData, shouldUseMock } from './api.js';

export async function runBootstrap() {
    try {
        const raw = await bootstrapAppData(meFixture);
        const normalized = normalizeMeResponse(raw);
        setState({
            ...normalized,
            ui: {
                loading: false,
                error: null,
                bootstrapped: true,
            },
        });
    } catch (err) {
        const message =
            err instanceof Error ? err.message : 'Не удалось загрузить данные';
        if (shouldUseMock()) {
            setState({
                ...normalizeMeResponse(meFixture),
                ui: {
                    loading: false,
                    error: message,
                    bootstrapped: true,
                },
            });
        } else {
            setState({
                ui: {
                    loading: false,
                    error: message,
                    bootstrapped: true,
                },
            });
        }
    }
}
