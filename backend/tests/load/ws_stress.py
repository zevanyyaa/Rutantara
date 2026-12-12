"""Uji beban WebSocket notifikasi (notif).

Menghubungkan banyak klien WS (butuh token akses). Contoh:
    python tests/load/ws_stress.py --token <JWT> --clients 50 --seconds 20
"""

from __future__ import annotations

import argparse
import asyncio

import websockets


async def one_client(url: str, seconds: int, results: list) -> None:
    try:
        async with websockets.connect(url) as ws:
            start = asyncio.get_event_loop().time()
            count = 0
            while asyncio.get_event_loop().time() - start < seconds:
                try:
                    await asyncio.wait_for(ws.recv(), timeout=2)
                    count += 1
                except TimeoutError:
                    pass
            results.append(count)
    except Exception as e:  # noqa: BLE001
        results.append(f"error:{e}")


async def main(token: str, clients: int, seconds: int, host: str) -> None:
    url = f"ws://{host}/ws/notif?token={token}"
    results: list = []
    await asyncio.gather(*(one_client(url, seconds, results) for _ in range(clients)))
    ok = [r for r in results if isinstance(r, int)]
    print(f"Klien sukses: {len(ok)}/{clients}, rata pesan: {sum(ok)/max(len(ok),1):.1f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--token", required=True)
    parser.add_argument("--clients", type=int, default=20)
    parser.add_argument("--seconds", type=int, default=10)
    parser.add_argument("--host", default="localhost:8000")
    args = parser.parse_args()
    asyncio.run(main(args.token, args.clients, args.seconds, args.host))
