"""Integration tests for FastAPI v1 REST API and static Web Cockpit dashboard."""

from __future__ import annotations

from fastapi.testclient import TestClient

from taxitech.bootstrap import AppContainer
from taxitech.interfaces.api.app import create_app


class TestTaxitechAPI:
    """End-to-end API contract verification against an isolated SQLite container."""

    def _login(self, client: TestClient, username: str = "taxista", password: str = "taxitech2025") -> str:
        resp = client.post(
            "/api/v1/auth/login", json={"username": username, "password": password}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["token_type"].lower() == "bearer"
        assert data["username"] == username
        return data["access_token"]

    def test_public_health_and_dashboard_static_assets(
        self, app_container: AppContainer
    ) -> None:
        app = create_app(app_container)
        with TestClient(app) as client:
            health = client.get("/api/v1/health")
            assert health.status_code == 200
            payload = health.json()
            assert payload["status"] == "ok"
            assert payload["storage"] == "sql"
            assert payload["active_ride"] is False
            assert payload["fare"]["stopped_rate"] == 0.02

            home = client.get("/")
            assert home.status_code == 200
            assert "text/html" in home.headers.get("content-type", "")
            assert "TaxiTech" in home.text

            js = client.get("/static/app.js")
            css = client.get("/static/styles.css")
            assert js.status_code == 200
            assert css.status_code == 200

    def test_protected_endpoints_reject_missing_and_bad_tokens(
        self, app_container: AppContainer
    ) -> None:
        app = create_app(app_container)
        with TestClient(app) as client:
            protected = [
                ("GET", "/api/v1/rides/current"),
                ("POST", "/api/v1/rides/start"),
                ("PUT", "/api/v1/rides/status"),
                ("POST", "/api/v1/rides/stop"),
                ("GET", "/api/v1/rides/history"),
                ("GET", "/api/v1/rides/summary"),
                ("GET", "/api/v1/rides/history/export.csv"),
                ("GET", "/api/v1/config/fares"),
                ("PUT", "/api/v1/config/fares"),
                ("POST", "/api/v1/auth/change-password"),
            ]
            for method, path in protected:
                assert client.request(method, path).status_code == 401
                assert (
                    client.request(
                        method, path, headers={"Authorization": "Bearer forged.token"}
                    ).status_code
                    == 401
                )

            bad_login = client.post(
                "/api/v1/auth/login", json={"username": "taxista", "password": "wrong"}
            )
            assert bad_login.status_code == 401

    def test_full_ride_lifecycle_history_csv_and_aliases(
        self, app_container: AppContainer
    ) -> None:
        app = create_app(app_container)
        with TestClient(app) as client:
            token = self._login(client)
            headers = {"Authorization": f"Bearer {token}"}

            # Start ride 1
            start_resp = client.post("/api/v1/rides/start", headers=headers)
            assert start_resp.status_code == 201
            ride1 = start_resp.json()
            assert ride1["status"] == "STOPPED"
            ride1_id = ride1["ride_id"]

            # Duplicate start -> 409
            dup_start = client.post("/api/v1/rides/start", headers=headers)
            assert dup_start.status_code == 409

            # Current ride
            current = client.get("/api/v1/rides/current", headers=headers)
            assert current.status_code == 200
            assert current.json()["active"] is True
            assert current.json()["ride"]["ride_id"] == ride1_id

            # Status changes MOVING -> STOPPED, plus invalid status check
            move_resp = client.put(
                "/api/v1/rides/status", json={"status": "MOVING"}, headers=headers
            )
            assert move_resp.status_code == 200
            assert move_resp.json()["status"] == "MOVING"

            stop_status = client.put(
                "/api/v1/rides/status", json={"status": "STOPPED"}, headers=headers
            )
            assert stop_status.status_code == 200
            assert stop_status.json()["status"] == "STOPPED"

            bad_status = client.put(
                "/api/v1/rides/status", json={"status": "FINISHED"}, headers=headers
            )
            assert bad_status.status_code in (400, 422)

            # Stop ride 1
            stop_resp = client.post("/api/v1/rides/stop", headers=headers)
            assert stop_resp.status_code == 200
            assert stop_resp.json()["status"] == "FINISHED"
            assert stop_resp.json()["ride_id"] == ride1_id

            # Duplicate stop -> 409
            dup_stop = client.post("/api/v1/rides/stop", headers=headers)
            assert dup_stop.status_code == 409

            # Alias /finish on ride 2
            r2_start = client.post("/api/v1/rides/start", headers=headers)
            assert r2_start.status_code == 201
            r2_finish = client.post("/api/v1/rides/finish", headers=headers)
            assert r2_finish.status_code == 200
            assert r2_finish.json()["status"] == "FINISHED"

            # History, summary, get by ID, 404, CSV export
            history = client.get("/api/v1/rides/history", headers=headers)
            assert history.status_code == 200
            assert history.json()["count"] == 2
            assert len(history.json()["items"]) == 2

            summary = client.get("/api/v1/rides/summary", headers=headers)
            assert summary.status_code == 200
            assert summary.json()["total_rides"] == 2

            by_id = client.get(f"/api/v1/rides/{ride1_id}", headers=headers)
            assert by_id.status_code == 200
            assert by_id.json()["ride_id"] == ride1_id

            missing = client.get("/api/v1/rides/nonexistent-id", headers=headers)
            assert missing.status_code == 404

            csv_resp = client.get("/api/v1/rides/history/export.csv", headers=headers)
            assert csv_resp.status_code == 200
            assert "text/csv" in csv_resp.headers.get("content-type", "")
            assert ride1_id in csv_resp.text

    def test_fare_config_update_and_change_password(
        self, app_container: AppContainer
    ) -> None:
        app = create_app(app_container)
        with TestClient(app) as client:
            token = self._login(client, username="admin", password="admin2025")
            headers = {"Authorization": f"Bearer {token}"}

            get_fare = client.get("/api/v1/config/fares", headers=headers)
            assert get_fare.status_code == 200
            assert get_fare.json()["stopped_rate"] == 0.02

            put_fare = client.put(
                "/api/v1/config/fares",
                json={
                    "stopped_rate": 0.04,
                    "moving_rate": 0.09,
                    "currency": "EUR",
                    "speed_threshold_kmh": 25.0,
                },
                headers=headers,
            )
            assert put_fare.status_code == 200
            assert put_fare.json()["stopped_rate"] == 0.04
            assert put_fare.json()["moving_rate"] == 0.09

            invalid_fare = client.put(
                "/api/v1/config/fares",
                json={"stopped_rate": -1.0, "moving_rate": 0.05},
                headers=headers,
            )
            assert invalid_fare.status_code in (400, 422)

            change_pw = client.post(
                "/api/v1/auth/change-password",
                json={
                    "current_password": "admin2025",
                    "new_password": "AdminNuevaClave2026!",
                },
                headers=headers,
            )
            assert change_pw.status_code == 200

            assert (
                client.post(
                    "/api/v1/auth/login",
                    json={"username": "admin", "password": "admin2025"},
                ).status_code
                == 401
            )
            self._login(client, username="admin", password="AdminNuevaClave2026!")
