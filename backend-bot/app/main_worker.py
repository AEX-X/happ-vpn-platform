from __future__ import annotations

import asyncio
import contextlib
import signal

import uvicorn

from app.admin_api import app as admin_api
from app.config import get_settings
from app.db import init_db
from app.logging_setup import setup_logging
from app.worker_runtime import WorkerRuntime


async def _serve_api() -> None:
    settings = get_settings()
    server = uvicorn.Server(
        uvicorn.Config(
            admin_api,
            host=settings.worker_api_host,
            port=settings.worker_api_port,
            log_level="warning",
        )
    )
    await server.serve()


async def _main() -> None:
    setup_logging()
    await init_db()
    worker = WorkerRuntime()
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop_event.set)

    worker_task = asyncio.create_task(worker.start())
    api_task = asyncio.create_task(_serve_api())
    waiter = asyncio.create_task(stop_event.wait())
    await asyncio.wait({worker_task, api_task, waiter}, return_when=asyncio.FIRST_COMPLETED)
    await worker.stop()
    api_task.cancel()
    waiter.cancel()
    await asyncio.gather(worker_task, api_task, waiter, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(_main())
