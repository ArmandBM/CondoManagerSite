from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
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

    def test_authenticated_user_can_create_complain(self):
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.post(
            reverse("complains"),
            {"complain": "The elevator is not working."},
        )

        self.assertEqual(response.status_code, 200)
        complain = Complains.objects.get()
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

    def test_user_sees_only_complains_for_their_apartment(self):
        own_complain = Complains.objects.create(
            apartment=self.apartment,
            complain_text="My complaint",
        )
        neighbor_complaint = Complains.objects.create(
            apartment=self.apartment,
            complain_text="Neighbor's complaint",
        )
        Complains.objects.create(
            apartment=self.other_apartment,
            complain_text="Another apartment's complaint",
        )
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.get(reverse("complains"))
        listed_complains = list(response.context["complains"])

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own_complain.complain_text)
        self.assertIn(neighbor_complaint, listed_complains)
        self.assertNotContains(response, "Another apartment's complaint")

    def test_user_without_apartment_cannot_view_or_create_complains(self):
        user = get_user_model().objects.create_user(
            username="no-apartment",
            password=self.password,
        )
        self.client.login(username=user.username, password=self.password)

        get_response = self.client.get(reverse("complains"))
        post_response = self.client.post(
            reverse("complains"),
            {"complain": "The elevator is not working."},
        )

        self.assertContains(
            get_response,
            "You are not associated with any apartment.",
        )
        self.assertContains(
            post_response,
            "You are not associated with any apartment.",
        )
        self.assertFalse(Complains.objects.exists())

    def test_deleting_user_preserves_complain_history(self):
        Complains.objects.create(
            apartment=self.apartment,
            complain_text="Noisy hallway",
        )

        self.user.delete()

        complain = Complains.objects.get()
        self.assertEqual(complain.apartment, self.apartment)
        self.assertEqual(complain.complain_text, "Noisy hallway")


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
        complain = Complains.objects.create(
            apartment=apartment,
            complain_text="Noisy hallway",
        )

        self.assertEqual(complain.status, "Pending")

    def test_complain_string_includes_apartment(self):
        apartment = Apartment.objects.create(name="A101")
        complain = Complains.objects.create(
            apartment=apartment,
            complain_text="Noisy hallway",
        )

        self.assertIn("A101", str(complain))


    def test_user_string_includes_username_and_apartment(self):
        apartment = Apartment.objects.create(name="A101")
        user = get_user_model().objects.create_user(
            username="resident",
            apartament=apartment,
        )

        self.assertEqual(str(user), "resident - Apartment: A101")

class ComplaintMigrationTests(TransactionTestCase):
    def migrate_apartments(self, target):
        target_state = ("apartments", target)
        executor = MigrationExecutor(connection)
        executor.migrate([target_state])
        return executor.loader.project_state([target_state]).apps

    def test_backfills_apartment_and_preserves_legacy_complains(self):
        historical_apps = self.migrate_apartments("0005_complains_received_at")

        HistoricalUser = historical_apps.get_model("apartments", "User")
        HistoricalApartment = historical_apps.get_model("apartments", "Apartment")
        HistoricalComplains = historical_apps.get_model("apartments", "Complains")
        apartment = HistoricalApartment.objects.create(name="A101")
        resident = HistoricalUser.objects.create(username="resident", apartament=apartment)
        unassigned_resident = HistoricalUser.objects.create(username="unassigned")
        assigned_complaint = HistoricalComplains.objects.create(
            user=resident,
            complain_text="Noisy hallway",
        )
        legacy_complaint = HistoricalComplains.objects.create(
            user=unassigned_resident,
            complain_text="Legacy complaint",
        )

        current_apps = self.migrate_apartments("0006_complains_apartment")

        CurrentComplains = current_apps.get_model("apartments", "Complains")
        assigned_complaint = CurrentComplains.objects.get(pk=assigned_complaint.pk)
        legacy_complaint = CurrentComplains.objects.get(pk=legacy_complaint.pk)

        self.assertEqual(assigned_complaint.apartment_id, apartment.pk)
        self.assertIsNone(legacy_complaint.apartment)

        get_user_model().objects.all().delete()

        self.assertEqual(CurrentComplains.objects.count(), 2)
        self.assertEqual(
            CurrentComplains.objects.get(pk=assigned_complaint.pk).apartment_id,
            apartment.pk,
        )
        self.assertIsNone(CurrentComplains.objects.get(pk=legacy_complaint.pk).apartment)

    def test_complaint_schema_migration_is_reversible(self):
        self.migrate_apartments("0005_complains_received_at")
        self.migrate_apartments("0006_complains_apartment")
