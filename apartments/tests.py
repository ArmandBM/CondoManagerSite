from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from .models import Complains


class LoginViewTests(TestCase):
    def setUp(self):
        self.password = "CorrectHorseBatteryStaple123!"
        self.user = get_user_model().objects.create_user(
            username="resident",
            password=self.password,
        )

    def test_valid_credentials_log_user_in(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.user.username, "password": self.password},
        )

        self.assertRedirects(
            response,
            reverse("index"),
            fetch_redirect_response=False,
        )
        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(self.user.pk),
        )

    def test_invalid_password_shows_error(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.user.username, "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["error"],
            "Invalid username or password.",
        )


class ComplainsViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="resident",
            password="CorrectHorseBatteryStaple123!",
        )

    def test_portal_complaint_is_created_with_pending_status_and_label(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("complains"), {"complain": "Water leak"})

        self.assertEqual(response.status_code, 200)
        complaint = Complains.objects.get(user=self.user)
        self.assertEqual(complaint.status, Complains.PENDING)
        self.assertContains(response, "Water leak", html=False)
        self.assertContains(response, "Pending", html=False)
        self.assertNotContains(response, "PENDING", html=False)


class ComplainsStatusMigrationTests(TransactionTestCase):
    def test_migration_converts_legacy_pending_and_preserves_other_statuses(self):
        executor = MigrationExecutor(connection)
        previous_target = ("apartments", "0005_complains_received_at")
        executor.migrate([previous_target])

        state = executor.loader.project_state(previous_target)
        User = state.apps.get_model("apartments", "User")
        Complains = state.apps.get_model("apartments", "Complains")
        user = User.objects.create(
            username="migration-resident",
            password="legacy-password",
        )
        Complains.objects.create(
            user=user,
            complain_text="legacy",
            received_at="2026-12-02T00:00:00Z",
            status="Pending",
        )
        Complains.objects.create(
            user=user,
            complain_text="resolved",
            received_at="2026-12-02T00:00:00Z",
            status="RESOLVED",
        )
        Complains.objects.create(
            user=user,
            complain_text="ignored",
            received_at="2026-12-02T00:00:00Z",
            status="IGNORED",
        )

        target = ("apartments", "0006_complains_pending_status")
        try:
            executor = MigrationExecutor(connection)
            executor.migrate([target])

            state = executor.loader.project_state(target)
            Complains = state.apps.get_model("apartments", "Complains")
            statuses = {
                complaint.complain_text: complaint.status
                for complaint in Complains.objects.filter(user_id=user.pk)
            }
        finally:
            executor.migrate(executor.loader.graph.leaf_nodes("apartments"))

        self.assertEqual(statuses["legacy"], "PENDING")
        self.assertEqual(statuses["resolved"], "RESOLVED")
        self.assertEqual(statuses["ignored"], "IGNORED")
