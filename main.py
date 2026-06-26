"""
Единый запуск всех микросервисов "Тайный Санта".
Запуск: python main.py
"""
import asyncio
import logging
import os
import sys

if sys.platform == "win32":
    os.environ["PYTHONWARNINGS"] = "ignore"
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn
import multiprocessing

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

SERVICES = [
    {"name": "User Service", "module": "user_service.main:app", "port": 8001},
    {"name": "Wishlists Service", "module": "wishlist_service.main:app", "port": 8002},
    {"name": "Events Service", "module": "event_service.main:app", "port": 8003},
]


def run_service(module: str, port: int):
    config = uvicorn.Config(module, host="0.0.0.0", port=port, log_level="info")
    server = uvicorn.Server(config)
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(server.serve())


async def start_all():
    logger.info("Starting all microservices...")

    # Fix Windows + psycopg event loop issue
    if sys.platform == "win32":
        multiprocessing.set_start_method("spawn", force=True)

    processes = []
    for svc in SERVICES:
        p = multiprocessing.Process(
            target=run_service,
            args=(svc["module"], svc["port"]),
            name=svc["name"],
        )
        p.start()
        processes.append(p)
        logger.info(f'{svc["name"]} started on port {svc["port"]}')

    logger.info("All services running!")
    logger.info("Swagger UI:")
    logger.info("  http://localhost:8001/docs (User Service)")
    logger.info("  http://localhost:8002/docs (Wishlists Service)")
    logger.info("  http://localhost:8003/docs (Events Service)")

    try:
        for p in processes:
            p.join()
    except KeyboardInterrupt:
        logger.info("Shutting down all services...")
        for p in processes:
            p.terminate()
        logger.info("Done.")


if __name__ == "__main__":
    asyncio.run(start_all())
