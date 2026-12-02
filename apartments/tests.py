from contextlib import redirect_stdout
from io import StringIO

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .models import Apartment, Complains, Package
from .views import complains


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
        self.factory = RequestFactory()
        self.apartment = Apartment.objects.create(name="A101")
        self.user = get_user_model().objects.create_user(
            username="resident",
            password="CorrectHorseBatteryStaple123!",
            apartament=self.apartment,
        )
        Package.objects.create(apartament=self.apartment, package_name="Synthetic package")
        Complains.objects.create(user=self.user, complain_text="Synthetic complaint")

    def test_listings_do_not_write_private_data_to_stdout(self):
        stdout = StringIO()
        self.client.force_login(self.user)

        with redirect_stdout(stdout):
            for url_name in ("packages", "complains"):
                response = self.client.get(reverse(url_name))
                self.assertEqual(response.status_code, 200)

        self.assertEqual(stdout.getvalue(), "")

    def test_complains_query_count_does_not_scale_with_list_size(self):
        def query_count():
            request = self.factory.get("/complains")
            request.user = self.user
            with CaptureQueriesContext(connection) as queries:
                response = complains(request)
            self.assertEqual(response.status_code, 200)
            return len(queries.captured_queries)

        count_with_one_complaint = query_count()
        Complains.objects.bulk_create(
            Complains(user=self.user, complain_text=f"Synthetic complaint {number}")
            for number in range(2, 6)
        )
        count_with_five_complaints = query_count()

        self.assertEqual(count_with_one_complaint, 1)
        self.assertEqual(count_with_one_complaint, count_with_five_complaints)
