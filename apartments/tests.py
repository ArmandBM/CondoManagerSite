from importlib import import_module

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apartments.models import Complains

normalize_pending_status = import_module(
    "apartments.migrations.0006_normalize_complains_pending_status"
).normalize_pending_status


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


class ComplainsStatusTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="resident",
            password="CorrectHorseBatteryStaple123!",
        )

    def test_portal_creates_complaint_with_canonical_pending_status(self):
        self.client.force_login(self.user)

        self.client.post(reverse("complains"), {"complain": "Water leak"})
        complaint = Complains.objects.get(user=self.user)

        self.assertEqual(complaint.status, Complains.PENDING)

    def test_complaints_list_displays_status_label(self):
        Complains.objects.create(
            user=self.user,
            complain_text="Water leak",
            status=Complains.PENDING,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("complains"))

        self.assertContains(response, "Pending")
        self.assertNotContains(response, "PENDING")

    def test_pending_status_migration_converts_only_legacy_value(self):
        legacy_pending = Complains.objects.create(
            user=self.user,
            complain_text="Legacy pending",
            status="Pending",
        )
        canonical_pending = Complains.objects.create(
            user=self.user,
            complain_text="Canonical pending",
            status=Complains.PENDING,
        )
        resolved = Complains.objects.create(
            user=self.user,
            complain_text="Resolved complaint",
            status=Complains.RESOLVED,
        )
        ignored = Complains.objects.create(
            user=self.user,
            complain_text="Ignored complaint",
            status=Complains.IGNORED,
        )

        normalize_pending_status(django_apps, None)

        legacy_pending.refresh_from_db()
        canonical_pending.refresh_from_db()
        resolved.refresh_from_db()
        ignored.refresh_from_db()
        self.assertEqual(legacy_pending.status, Complains.PENDING)
        self.assertEqual(canonical_pending.status, Complains.PENDING)
        self.assertEqual(resolved.status, Complains.RESOLVED)
        self.assertEqual(ignored.status, Complains.IGNORED)
