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

            favicon_ico = client.get("/favicon.ico")
            assert favicon_ico.status_code == 200
            assert "image/" in favicon_ico.headers.get("content-type", "")
            assert len(favicon_ico.content) > 0

            favicon_svg = client.get("/static/favicon.svg")
            assert favicon_svg.status_code == 200
            assert "svg" in favicon_svg.headers.get("content-type", "").lower()

            manifest = client.get("/static/site.webmanifest")
            assert manifest.status_code == 200
            assert "TaxiTech" in manifest.text

            for icon_path in ("/static/apple-touch-icon.png", "/static/icon-192.png"):
                icon_resp = client.get(icon_path)
                assert icon_resp.status_code == 200
                assert len(icon_resp.content) > 0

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
                ("GET", "/api/v1/payments/sandbox-info"),
                ("POST", "/api/v1/rides/sample-id/pay"),
                ("GET", "/api/v1/rides/sample-id/payments"),
                ("GET", "/api/v1/admin/users"),
                ("POST", "/api/v1/admin/users"),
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
            assert "payment_status" in csv_resp.text.splitlines()[0]
            assert "payment_method" in csv_resp.text.splitlines()[0]
            assert "payment_reference" in csv_resp.text.splitlines()[0]
            assert "tip_amount" in csv_resp.text.splitlines()[0]
            assert ride1_id in csv_resp.text

    def test_payment_gateway_endpoints_card_bizum_cash_and_errors(
        self, app_container: AppContainer
    ) -> None:
        app = create_app(app_container)
        with TestClient(app) as client:
            token = self._login(client)
            headers = {"Authorization": f"Bearer {token}"}

            sandbox = client.get("/api/v1/payments/sandbox-info", headers=headers)
            assert sandbox.status_code == 200
            sandbox_data = sandbox.json()
            assert sandbox_data["is_sandbox"] is True
            assert set(sandbox_data["methods"]) == {"CARD", "BIZUM", "CASH"}

            # Create 3 finished rides for Card, Bizum, and Cash flows
            ride_ids: list[str] = []
            for _ in range(3):
                assert client.post("/api/v1/rides/start", headers=headers).status_code == 201
                stopped = client.post("/api/v1/rides/stop", headers=headers)
                assert stopped.status_code == 200
                ride_ids.append(stopped.json()["ride_id"])

            card_ride, bizum_ride, cash_ride = ride_ids

            # Unknown ride -> 404
            assert (
                client.post(
                    "/api/v1/rides/unknown-id/pay",
                    json={"method": "CASH"},
                    headers=headers,
                ).status_code
                == 404
            )

            # Invalid Luhn -> 400
            bad_luhn = client.post(
                f"/api/v1/rides/{card_ride}/pay",
                json={
                    "method": "CARD",
                    "card_number": "4242 4242 4242 4243",
                    "card_holder": "Ana Test",
                    "card_expiry": "12/30",
                    "card_cvc": "123",
                },
                headers=headers,
            )
            assert bad_luhn.status_code == 400

            # Insufficient funds decline -> 402
            declined_funds = client.post(
                f"/api/v1/rides/{card_ride}/pay",
                json={
                    "method": "CARD",
                    "tip_amount": 1.0,
                    "card_number": "4000 0000 0000 9995",
                    "card_holder": "Ana Test",
                    "card_expiry": "12/30",
                    "card_cvc": "123",
                },
                headers=headers,
            )
            assert declined_funds.status_code == 402
            assert declined_funds.json()["code"] == "INSUFFICIENT_FUNDS"
            assert declined_funds.json()["transaction"]["status"] == "FAILED"

            # Issuer decline -> 402
            declined_issuer = client.post(
                f"/api/v1/rides/{card_ride}/pay",
                json={
                    "method": "CARD",
                    "card_number": "4000 0000 0000 0002",
                    "card_holder": "Ana Test",
                    "card_expiry": "12/30",
                    "card_cvc": "123",
                },
                headers=headers,
            )
            assert declined_issuer.status_code == 402
            assert declined_issuer.json()["code"] == "ISSUER_DECLINED"

            # Retry with Visa 4242 -> 200 PAID (no raw PAN in response)
            paid_card = client.post(
                f"/api/v1/rides/{card_ride}/pay",
                json={
                    "method": "CARD",
                    "tip_amount": 1.5,
                    "card_number": "4242 4242 4242 4242",
                    "card_holder": "Ana Test",
                    "card_expiry": "12/30",
                    "card_cvc": "987",
                },
                headers=headers,
            )
            assert paid_card.status_code == 200
            assert "4242424242424242" not in paid_card.text
            assert "4242 4242 4242 4242" not in paid_card.text
            assert "987" not in paid_card.text
            card_body = paid_card.json()
            assert card_body["ride"]["payment_status"] == "PAID"
            assert card_body["ride"]["payment_method"] == "CARD"
            assert card_body["ride"]["tip_amount"] == 1.5
            assert card_body["transaction"]["card_brand"] == "VISA"
            assert card_body["transaction"]["card_last4"] == "4242"

            # Already paid -> 409
            dup_pay = client.post(
                f"/api/v1/rides/{card_ride}/pay",
                json={"method": "CASH"},
                headers=headers,
            )
            assert dup_pay.status_code == 409

            # Payment attempt history includes 2 failed + 1 paid
            attempts = client.get(f"/api/v1/rides/{card_ride}/payments", headers=headers)
            assert attempts.status_code == 200
            assert len(attempts.json()["items"]) == 3

            # Bizum decline then approval
            bizum_fail = client.post(
                f"/api/v1/rides/{bizum_ride}/pay",
                json={"method": "BIZUM", "bizum_phone": "600000000"},
                headers=headers,
            )
            assert bizum_fail.status_code == 402

            bizum_ok = client.post(
                f"/api/v1/rides/{bizum_ride}/pay",
                json={"method": "BIZUM", "tip_amount": 0.5, "bizum_phone": "612345678"},
                headers=headers,
            )
            assert bizum_ok.status_code == 200
            assert bizum_ok.json()["transaction"]["bizum_phone_masked"] == "*** *** 678"

            # Cash payment with change calculation
            cash_ok = client.post(
                f"/api/v1/rides/{cash_ride}/pay",
                json={"method": "CASH", "tip_amount": 2.0, "amount_tendered": 10.0},
                headers=headers,
            )
            assert cash_ok.status_code == 200
            cash_tx = cash_ok.json()["transaction"]
            assert cash_tx["change_due"] == round(10.0 - cash_tx["total_charged"], 2)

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

    def test_rbac_roles_and_admin_user_management(
        self, app_container: AppContainer
    ) -> None:
        app = create_app(app_container)
        with TestClient(app) as client:
            driver_token = self._login(client, "taxista", "taxitech2025")
            passenger_token = self._login(client, "pasajero", "pasajero2025")
            admin_token = self._login(client, "admin", "admin2025")

            driver_headers = {"Authorization": f"Bearer {driver_token}"}
            passenger_headers = {"Authorization": f"Bearer {passenger_token}"}
            admin_headers = {"Authorization": f"Bearer {admin_token}"}

            # Driver creates and finishes a ride for passenger read/pay verification
            assert client.post("/api/v1/rides/start", headers=driver_headers).status_code == 201
            stopped = client.post("/api/v1/rides/stop", headers=driver_headers)
            assert stopped.status_code == 200
            ride_id = stopped.json()["ride_id"]

            # PASSENGER can read & pay, but receives 403 on driver/admin actions
            for path in (
                "/api/v1/rides/current",
                "/api/v1/rides/history",
                "/api/v1/rides/summary",
                f"/api/v1/rides/{ride_id}",
                "/api/v1/config/fares",
                "/api/v1/payments/sandbox-info",
                f"/api/v1/rides/{ride_id}/payments",
            ):
                assert client.get(path, headers=passenger_headers).status_code == 200

            for method, path, body in (
                ("POST", "/api/v1/rides/start", None),
                ("PUT", "/api/v1/rides/status", {"status": "MOVING"}),
                ("POST", "/api/v1/rides/stop", None),
                ("POST", "/api/v1/rides/finish", None),
                ("GET", "/api/v1/rides/history/export.csv", None),
                ("PUT", "/api/v1/config/fares", {"stopped_rate": 0.03, "moving_rate": 0.06}),
                ("GET", "/api/v1/admin/users", None),
                (
                    "POST",
                    "/api/v1/admin/users",
                    {"username": "hacker", "password": "Password123", "role": "ADMIN"},
                ),
            ):
                resp = client.request(method, path, json=body, headers=passenger_headers)
                assert resp.status_code == 403, f"Expected 403 for PASSENGER {method} {path}, got {resp.status_code}"

            # Passenger can pay the finished ride from mobile
            pay_resp = client.post(
                f"/api/v1/rides/{ride_id}/pay",
                json={"method": "BIZUM", "tip_amount": 1.0, "bizum_phone": "612345678"},
                headers=passenger_headers,
            )
            assert pay_resp.status_code == 200
            assert pay_resp.json()["ride"]["payment_status"] == "PAID"

            # DRIVER receives 403 on admin-only routes
            for method, path, body in (
                ("PUT", "/api/v1/config/fares", {"stopped_rate": 0.03, "moving_rate": 0.06}),
                ("GET", "/api/v1/admin/users", None),
                (
                    "POST",
                    "/api/v1/admin/users",
                    {"username": "nuevo", "password": "Password123", "role": "DRIVER"},
                ),
            ):
                resp = client.request(method, path, json=body, headers=driver_headers)
                assert resp.status_code == 403, f"Expected 403 for DRIVER {method} {path}, got {resp.status_code}"

            # ADMIN lists users with ZERO password_hash leak
            users_resp = client.get("/api/v1/admin/users", headers=admin_headers)
            assert users_resp.status_code == 200
            assert "password_hash" not in users_resp.text
            assert "argon2" not in users_resp.text.lower()
            users_body = users_resp.json()
            assert users_body["count"] >= 3
            assert {"taxista", "pasajero", "admin"}.issubset(
                {u["username"] for u in users_body["items"]}
            )

            # ADMIN creates a new user (201, no password_hash leak)
            create_resp = client.post(
                "/api/v1/admin/users",
                json={
                    "username": "conductor2",
                    "password": "ClaveConductor2",
                    "role": "DRIVER",
                    "full_name": "Elena Conductora",
                },
                headers=admin_headers,
            )
            assert create_resp.status_code == 201
            assert "password_hash" not in create_resp.text
            assert "ClaveConductor2" not in create_resp.text
            created = create_resp.json()
            assert created["username"] == "conductor2"
            assert created["role"] == "DRIVER"
            assert created["full_name"] == "Elena Conductora"

            # Duplicate username -> 409
            dup_resp = client.post(
                "/api/v1/admin/users",
                json={
                    "username": "conductor2",
                    "password": "OtraPassword123",
                    "role": "PASSENGER",
                },
                headers=admin_headers,
            )
            assert dup_resp.status_code == 409

            # Invalid payloads -> 400 or 422
            bad_user = client.post(
                "/api/v1/admin/users",
                json={"username": "x", "password": "123", "role": "DRIVER"},
                headers=admin_headers,
            )
            assert bad_user.status_code in (400, 422)

            # Newly created user can log in immediately
            new_token = self._login(client, "conductor2", "ClaveConductor2")
            assert new_token

    def test_passenger_receives_pending_payment_in_current_poll_and_pays(
        self, app_container: AppContainer
    ) -> None:
        app = create_app(app_container)
        with TestClient(app) as client:
            driver_token = self._login(client, "taxista", "taxitech2025")
            passenger_token = self._login(client, "pasajero", "pasajero2025")
            driver_headers = {"Authorization": f"Bearer {driver_token}"}
            passenger_headers = {"Authorization": f"Bearer {passenger_token}"}

            # 1. Driver starts, moves, and finishes a ride
            started = client.post("/api/v1/rides/start", headers=driver_headers)
            assert started.status_code == 201
            moved = client.put(
                "/api/v1/rides/status",
                json={"status": "MOVING"},
                headers=driver_headers,
            )
            assert moved.status_code == 200
            stopped = client.post("/api/v1/rides/stop", headers=driver_headers)
            assert stopped.status_code == 200
            ride_id = stopped.json()["ride_id"]

            # 2. Passenger polls /current and immediately receives pending_payment_ride
            poll = client.get("/api/v1/rides/current", headers=passenger_headers)
            assert poll.status_code == 200
            poll_data = poll.json()
            assert poll_data["active"] is False
            assert poll_data["pending_payment_ride"] is not None
            assert poll_data["pending_payment_ride"]["ride_id"] == ride_id
            assert poll_data["pending_payment_ride"]["payment_status"] == "PENDING"
            assert poll_data["last_finished_ride"] is not None
            assert poll_data["last_finished_ride"]["ride_id"] == ride_id

            # 3. Passenger fetches timezone-free history without target_date
            history = client.get("/api/v1/rides/history?limit=15", headers=passenger_headers)
            assert history.status_code == 200
            assert ride_id in [item["ride_id"] for item in history.json()["items"]]

            # 4. Passenger pays via Bizum
            paid = client.post(
                f"/api/v1/rides/{ride_id}/pay",
                json={"method": "BIZUM", "bizum_phone": "612345678"},
                headers=passenger_headers,
            )
            assert paid.status_code == 200
            assert paid.json()["ride"]["payment_status"] == "PAID"

            # 5. Both Driver and Passenger see cleared pending_payment_ride and PAID last_finished_ride
            for headers in (driver_headers, passenger_headers):
                after = client.get("/api/v1/rides/current", headers=headers)
                assert after.status_code == 200
                after_data = after.json()
                assert after_data["pending_payment_ride"] is None
                assert after_data["last_finished_ride"] is not None
                assert after_data["last_finished_ride"]["ride_id"] == ride_id
                assert after_data["last_finished_ride"]["payment_status"] == "PAID"
