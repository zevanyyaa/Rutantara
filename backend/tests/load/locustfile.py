"""Locust load test untuk API Rutantara.

Jalankan: locust -f tests/load/locustfile.py --host http://localhost:8000
"""

from __future__ import annotations

from locust import HttpUser, between, task


class PublicUser(HttpUser):
    wait_time = between(1, 3)

    @task(3)
    def gempa_terbaru(self):
        self.client.get("/api/v1/gempa/terbaru?limit=20")

    @task(2)
    def arsip(self):
        self.client.get("/api/v1/gempa?size=20&minMag=5.0")

    @task(1)
    def stats(self):
        self.client.get("/api/v1/gempa/stats?group=bulan")

    @task(1)
    def health(self):
        self.client.get("/api/v1/health")

    @task(1)
    def sumber(self):
        self.client.get("/api/v1/sumber/status")
