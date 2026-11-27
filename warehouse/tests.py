import os
from unittest.mock import patch

from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase

from warehouse.models import Location, MovementLog, Pallet, Shuttle, User


class WarehouseApiTests(APITestCase):
    def setUp(self):
        env = {
            "EVAL_ADMIN_USERNAME": "test_admin",
            "EVAL_ADMIN_PASSWORD": "AdminPass12345!",
            "EVAL_AUDITOR_USERNAME": "test_auditor",
            "EVAL_AUDITOR_PASSWORD": "AuditorPass12345!",
            "EVAL_TECHNICIAN_USERNAME": "test_tech",
            "EVAL_TECHNICIAN_PASSWORD": "TechPass12345!",
        }
        with patch.dict(os.environ, env):
            call_command("seed_demo")

    def _login(self, username: str, password: str):
        res = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        return res.data["user"]

    def test_health_is_public(self):
        res = self.client.get("/health/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_seed_demo_is_idempotent(self):
        initial_pallets = Pallet.objects.count()
        initial_locations = Location.objects.count()
        self.assertEqual(initial_locations, 25)
        self.assertEqual(Shuttle.objects.count(), 1)
        call_command("seed_demo")
        self.assertEqual(Pallet.objects.count(), initial_pallets)
        self.assertEqual(Location.objects.count(), 25)

    def test_technician_load_and_unload_workflow(self):
        self._login("test_tech", "TechPass12345!")

        # Cannot load into A1
        res_a1 = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-9001",
                "barcode": "999001",
                "item_name": "Gears",
                "quantity": 10,
                "destination": "A1",
            },
            format="json",
        )
        self.assertEqual(res_a1.status_code, status.HTTP_400_BAD_REQUEST)

        # Load into free slot A2
        res_load = self.client.post(
            "/api/warehouse/load/",
            {
                "pallet_number": "PLT-9001",
                "barcode": "999001",
                "item_name": "Gears",
                "quantity": 10,
                "destination": "A2",
            },
            format="json",
        )
        self.assertEqual(res_load.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Pallet.objects.filter(location_id="A2").exists())

        # Unload A2
        res_unload = self.client.post(
            "/api/warehouse/unload/",
            {"location": "A2"},
            format="json",
        )
        self.assertEqual(res_unload.status_code, status.HTTP_200_OK)
        self.assertFalse(Pallet.objects.filter(location_id="A2").exists())
        self.assertEqual(
            MovementLog.objects.filter(pallet_number="PLT-9001").count(), 2
        )

    def test_rbac_enforcement(self):
        self._login("test_auditor", "AuditorPass12345!")
        # Auditor can read dashboard & shuttle
        self.assertEqual(
            self.client.get("/api/auditor/dashboard/").status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get("/api/shuttle/").status_code,
            status.HTTP_200_OK,
        )
        # Auditor cannot load, unload, or list users
        self.assertEqual(
            self.client.post(
                "/api/warehouse/load/",
                {
                    "pallet_number": "PLT-9002",
                    "barcode": "999002",
                    "item_name": "Bolts",
                    "quantity": 5,
                    "destination": "A3",
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/users/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_admin_user_management_and_self_guard(self):
        admin = self._login("test_admin", "AdminPass12345!")
        # Cannot delete self
        res_self = self.client.delete(f"/api/users/{admin['id']}/")
        self.assertEqual(res_self.status_code, status.HTTP_400_BAD_REQUEST)

        # Create and delete user
        res_create = self.client.post(
            "/api/users/",
            {
                "username": "temp_worker",
                "password": "TempPassword123!",
                "role": User.Role.TECHNICIAN,
            },
            format="json",
        )
        self.assertEqual(res_create.status_code, status.HTTP_201_CREATED)
        uid = res_create.data["id"]
        self.assertEqual(
            self.client.delete(f"/api/users/{uid}/").status_code,
            status.HTTP_204_NO_CONTENT,
        )
