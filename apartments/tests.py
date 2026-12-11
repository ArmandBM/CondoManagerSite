from django.contrib.auth import get_user_model
from django.apps import apps as global_apps
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.loader import MigrationLoader
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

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
        self.other_apartment = Apartment.objects.create(name="B202")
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

    def test_user_without_apartment_cannot_create_complain(self):
        user = get_user_model().objects.create_user(
            username="no-apartment",
            password=self.password,
        )
        self.client.login(username=user.username, password=self.password)

        response = self.client.post(
            reverse("complains"),
            {"complain": "The lobby light is off."},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "You are not associated with any apartment.",
        )
        self.assertFalse(Complains.objects.exists())

    def test_user_sees_only_complains_for_their_apartment(self):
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
        apartment = Apartment.objects.create(name="A101")
        user = get_user_model().objects.create_user(
            username="resident",
            apartament=apartment,
        )
        complain = Complains.objects.create(
            user=user,
            apartment=apartment,
            complain_text="Noisy hallway",
        )

        self.assertEqual(complain.status, "Pending")

    def test_complain_is_preserved_when_user_is_deleted(self):
        apartment = Apartment.objects.create(name="A101")
        user = get_user_model().objects.create_user(
            username="former-resident",
            apartament=apartment,
        )
        complaint = Complains.objects.create(
            user=user,
            apartment=apartment,
            complain_text="Historical complaint",
        )

        user.delete()

        complaint.refresh_from_db()
        self.assertIsNone(complaint.user)
        self.assertEqual(complaint.apartment, apartment)
        self.assertEqual(complaint.complain_text, "Historical complaint")

    def test_user_string_includes_username_and_apartment(self):
        apartment = Apartment.objects.create(name="A101")
        user = get_user_model().objects.create_user(
            username="resident",
            apartament=apartment,
        )

        self.assertEqual(str(user), "resident - Apartment: A101")


class ComplaintApartmentMigrationTests(TransactionTestCase):
    def test_backfill_preserves_author_and_complaint_history(self):
        executor = MigrationExecutor(connection)
        old_state = ("apartments", "0005_complains_received_at")
        new_state = ("apartments", "0006_complains_apartment")
        executor.migrate([old_state])

        try:
            old_apps = MigrationLoader(None).project_state(old_state).apps
            OldApartment = old_apps.get_model("apartments", "Apartment")
            OldUser = old_apps.get_model("apartments", "User")
            OldComplains = old_apps.get_model("apartments", "Complains")

            apartment = OldApartment.objects.create(name="A101")
            resident = OldUser.objects.create(
                username="resident",
                apartament=apartment,
            )
            resident_complaint = OldComplains.objects.create(
                user=resident,
                complain_text="Complaint with an apartment",
                status="Pending",
            )
            visitor = OldUser.objects.create(username="visitor")
            visitor_complaint = OldComplains.objects.create(
                user=visitor,
                complain_text="Historical complaint without an apartment",
                status="Pending",
            )

            MigrationExecutor(connection).migrate([new_state])

            Complains = global_apps.get_model("apartments", "Complains")
            migrated_resident_complaint = Complains.objects.get(
                pk=resident_complaint.pk,
            )
            migrated_visitor_complaint = Complains.objects.get(
                pk=visitor_complaint.pk,
            )

            self.assertEqual(migrated_resident_complaint.user_id, resident.pk)
            self.assertEqual(migrated_resident_complaint.apartment_id, apartment.pk)
            self.assertEqual(
                migrated_resident_complaint.complain_text,
                "Complaint with an apartment",
            )
            self.assertEqual(migrated_visitor_complaint.user_id, visitor.pk)
            self.assertIsNone(migrated_visitor_complaint.apartment_id)
            self.assertEqual(
                migrated_visitor_complaint.complain_text,
                "Historical complaint without an apartment",
            )
        finally:
            MigrationExecutor(connection).migrate([new_state])
