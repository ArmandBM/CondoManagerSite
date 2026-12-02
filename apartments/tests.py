import io
from contextlib import redirect_stdout

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .models import Apartment, Complains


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


class ListingPrivacyTests(TestCase):
    def setUp(self):
        self.password = "CorrectHorseBatteryStaple123!"
        self.apartment = Apartment.objects.create(name="A-101")
        self.user = get_user_model().objects.create_user(
            username="resident",
            password=self.password,
            apartament=self.apartment,
        )
        self.complaint_text = "Private complaint content 8842"
        Complains.objects.create(
            user=self.user,
            complain_text=self.complaint_text,
        )
        self.client.force_login(self.user)

    def test_listings_do_not_write_personal_data_to_stdout(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            package_response = self.client.get(reverse("packages"))
            complaint_response = self.client.get(reverse("complains"))

        self.assertEqual(package_response.status_code, 200)
        self.assertEqual(complaint_response.status_code, 200)
        self.assertNotIn(self.user.username, stdout.getvalue())
        self.assertNotIn(self.apartment.name, stdout.getvalue())
        self.assertNotIn(self.complaint_text, stdout.getvalue())

    def test_complaint_listing_query_count_is_constant(self):
        with CaptureQueriesContext(connection) as single_complaint_queries:
            self.client.get(reverse("complains"))

        Complains.objects.bulk_create(
            [
                Complains(user=self.user, complain_text=f"Private complaint {number}")
                for number in range(4)
            ]
        )
        with CaptureQueriesContext(connection) as five_complaint_queries:
            self.client.get(reverse("complains"))

        self.assertEqual(
            len(single_complaint_queries),
            len(five_complaint_queries),
        )
