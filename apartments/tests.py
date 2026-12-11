from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.db import connection
from django.utils import timezone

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


class IndexViewTests(TestCase):
    def setUp(self):
        self.password = "CorrectHorseBatteryStaple123!"
        self.user = get_user_model().objects.create_user(
            username="resident",
            password=self.password,
        )

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse("index"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('index')}",
            fetch_redirect_response=False,
        )

    def test_authenticated_user_can_view_index(self):
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.get(reverse("index"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "apartments/index.html")
        self.assertContains(response, self.user.username)


class PackageViewTests(TestCase):
    def setUp(self):
        self.password = "CorrectHorseBatteryStaple123!"
        self.apartment = Apartment.objects.create(name="A101")
        self.other_apartment = Apartment.objects.create(name="B202")
        self.user = get_user_model().objects.create_user(
            username="resident",
            password=self.password,
            apartament=self.apartment,
        )

    def test_user_without_apartment_sees_error(self):
        user = get_user_model().objects.create_user(
            username="no-apartment",
            password=self.password,
        )
        self.client.login(username=user.username, password=self.password)

        response = self.client.get(reverse("packages"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "apartments/packages.html")
        self.assertContains(
            response,
            "You are not associated with any apartment.",
        )

    def test_user_sees_only_packages_for_their_apartment(self):
        own_package = Package.objects.create(
            apartament=self.apartment,
            package_name="Own parcel",
        )
        Package.objects.create(
            apartament=self.other_apartment,
            package_name="Other parcel",
        )
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.get(reverse("packages"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "apartments/packages.html")
        self.assertContains(response, own_package.package_name)
        self.assertNotContains(response, "Other parcel")


class ComplaintViewTests(TestCase):
    def setUp(self):
        self.password = "CorrectHorseBatteryStaple123!"
        self.apartment = Apartment.objects.create(name="A101")
        self.other_apartment = Apartment.objects.create(name="B102")
        self.user = get_user_model().objects.create_user(
            username="resident",
            password=self.password,
            apartament=self.apartment,
        )
        self.other_user = get_user_model().objects.create_user(
            username="neighbor",
            password=self.password,
            apartament=self.other_apartment,
        )

    def test_authenticated_user_can_create_complain(self):
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.post(
            reverse("complains"),
            {"complain": "The elevator is not working."},
        )

        self.assertEqual(response.status_code, 200)
        complain = Complains.objects.get()
        self.assertEqual(complain.user, self.user)
        self.assertEqual(complain.apartment, self.apartment)
        self.assertEqual(complain.complain_text, "The elevator is not working.")
        self.assertEqual(complain.status, "Pending")

    def test_user_without_apartment_cannot_create_complain(self):
        user = get_user_model().objects.create_user(
            username="unassigned",
            password=self.password,
        )
        self.client.login(username=user.username, password=self.password)

        response = self.client.post(
            reverse("complains"),
            {"complain": "The hallway light is off."},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "You are not associated with any apartment.",
        )
        self.assertFalse(Complains.objects.exists())

    def test_empty_complain_shows_validation_error(self):
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.post(reverse("complains"), {"complain": ""})

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "apartments/complain.html")
        self.assertContains(
            response,
            "Please enter a complaint before submitting.",
        )
        self.assertFalse(Complains.objects.exists())

    def test_user_sees_only_their_own_complains(self):
        own_complain = Complains.objects.create(
            user=self.user,
            apartment=self.apartment,
            complain_text="My complaint",
        )
        Complains.objects.create(
            user=self.other_user,
            apartment=self.other_apartment,
            complain_text="Another resident's complaint",
        )
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.get(reverse("complains"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own_complain.complain_text)
        self.assertNotContains(response, "Another resident's complaint")

    def test_complains_are_isolated_by_apartment(self):
        own_complain = Complains.objects.create(
            user=self.user,
            apartment=self.apartment,
            complain_text="My complaint",
        )
        Complains.objects.create(
            user=self.other_user,
            apartment=self.other_apartment,
            complain_text="Another apartment complaint",
        )

        apartment_complains = Complains.objects.filter(apartment=self.apartment)

        self.assertEqual(list(apartment_complains), [own_complain])


class ComplaintMigrationTests(TransactionTestCase):
    def test_migration_backfills_apartment_and_preserves_history(self):
        call_command("migrate", "apartments", "0005", verbosity=0, interactive=False)
        apartment = Apartment.objects.create(name="A101")
        resident = get_user_model().objects.create_user(
            username="resident",
            apartament=apartment,
        )
        former_resident = get_user_model().objects.create_user(
            username="former_resident",
        )
        received_at = timezone.now()

        with connection.cursor() as cursor:
            for user_id, complaint_text in (
                (resident.id, "Noisy hallway"),
                (former_resident.id, "Historical complaint without apartment"),
            ):
                cursor.execute(
                    """
                    INSERT INTO apartments_complains
                        (complain_text, received_at, status, user_id)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (complaint_text, received_at, "Pending", user_id),
                )

        call_command("migrate", "apartments", verbosity=0, interactive=False)

        complaint = Complains.objects.get(complain_text="Noisy hallway")
        historical_complaint = Complains.objects.get(
            complain_text="Historical complaint without apartment"
        )

        self.assertEqual(complaint.user, resident)
        self.assertEqual(complaint.apartment, apartment)
        self.assertEqual(historical_complaint.user, former_resident)
        self.assertIsNone(historical_complaint.apartment)

        resident.delete()
        complaint.refresh_from_db()

        self.assertIsNone(complaint.user)
        self.assertEqual(complaint.apartment, apartment)


class ModelTests(TestCase):
    def test_apartment_string_is_name(self):
        apartment = Apartment.objects.create(name="A101")

        self.assertEqual(str(apartment), "A101")

    def test_package_string_includes_name_and_apartment(self):
        apartment = Apartment.objects.create(name="A101")
        package = Package.objects.create(
            apartament=apartment,
            package_name="Letter",
        )

        self.assertIn("Letter", str(package))
        self.assertIn("A101", str(package))

    def test_complain_defaults_to_pending(self):
        user = get_user_model().objects.create_user(username="resident")
        complain = Complains.objects.create(
            user=user,
            complain_text="Noisy hallway",
        )

        self.assertEqual(complain.status, "Pending")

    def test_user_string_includes_username_and_apartment(self):
        apartment = Apartment.objects.create(name="A101")
        user = get_user_model().objects.create_user(
            username="resident",
            apartament=apartment,
        )

        self.assertEqual(str(user), "resident - Apartment: A101")
