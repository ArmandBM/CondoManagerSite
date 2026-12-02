from contextlib import redirect_stdout
from io import StringIO

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from . import views
from .models import Apartment, Complains, Package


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
        self.apartment = Apartment.objects.create(name="SYNTH-101")
        self.user = get_user_model().objects.create_user(
            username="synthetic-resident", apartament=self.apartment,
        )
        self.other_user = get_user_model().objects.create_user(
            username="synthetic-neighbor",
        )
        self.factory = RequestFactory()

    def render_listing(self, view, name):
        request = self.factory.get(reverse(name))
        request.user = get_user_model().objects.get(pk=self.user.pk)
        output = StringIO()
        with redirect_stdout(output), CaptureQueriesContext(connection) as queries:
            response = view(request)
        return response, output.getvalue(), len(queries)

    def test_complaints_remain_private_and_use_one_query_at_different_sizes(self):
        Complains.objects.create(
            user=self.other_user, complain_text="Other resident private complaint",
        )
        for count in (1, 5):
            with self.subTest(complaints=count):
                Complains.objects.filter(user=self.user).delete()
                for index in range(count):
                    Complains.objects.create(
                        user=self.user, complain_text=f"Synthetic private complaint {index}",
                    )
                response, output, query_count = self.render_listing(views.complains, "complains")
                self.assertEqual(response.status_code, 200)
                for index in range(count):
                    self.assertContains(response, f"Synthetic private complaint {index}")
                self.assertNotContains(response, "Other resident private complaint")
                self.assertEqual(query_count, 1)
                self.assertEqual(output, "")

    def test_packages_remain_private_and_filtered_by_apartment(self):
        Package.objects.create(apartament=self.apartment, package_name="Synthetic delivery")
        other_apartment = Apartment.objects.create(name="SYNTH-202")
        Package.objects.create(apartament=other_apartment, package_name="Other delivery")

        response, output, _ = self.render_listing(views.packages, "packages")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Synthetic delivery")
        self.assertNotContains(response, "Other delivery")
        self.assertEqual(output, "")
