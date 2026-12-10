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
        self.assertEqual(complain.apartament, self.apartment)
        self.assertEqual(complain.user, self.user)
        self.assertEqual(complain.complain_text, "The elevator is not working.")
        self.assertEqual(complain.status, "Pending")

    def test_user_without_apartment_cannot_create_complain(self):
        user = get_user_model().objects.create_user(
            username="no-apartment",
            password=self.password,
        )
        self.client.login(username=user.username, password=self.password)

        response = self.client.post(reverse("complains"), {"complain": "No unit"})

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

    def test_user_sees_only_complaints_for_their_apartment(self):
        neighbor = get_user_model().objects.create_user(
            username="same-unit-neighbor",
            password=self.password,
            apartament=self.apartment,
        )
        neighbor_complaint = Complains.objects.create(
            apartament=self.apartment,
            user=neighbor,
            complain_text="Neighbor complaint for my apartment",
        )
        Complains.objects.create(
            apartament=self.other_apartment,
            user=self.other_user,
            complain_text="Another apartment's complaint",
        )
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.get(reverse("complains"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, neighbor_complaint.complain_text)
        self.assertNotContains(response, "Another apartment's complaint")


class ComplaintMigrationTests(TransactionTestCase):
    def test_complaint_apartment_is_backfilled_and_author_is_preserved(self):
        executor = MigrationExecutor(connection)
        target_migration = "0006_complains_apartment_preserve_author"
        previous_migration = "0005_complains_received_at"
        executor.migrate([("apartments", previous_migration)])

        previous_state = executor.loader.project_state(
            ("apartments", previous_migration)
        )
        previous_apps = previous_state.apps
        PreviousApartment = previous_apps.get_model("apartments", "Apartment")
        PreviousUser = previous_apps.get_model("apartments", "User")
        PreviousComplains = previous_apps.get_model("apartments", "Complains")

        apartment = PreviousApartment.objects.create(name="A101")
        user = PreviousUser.objects.create_user(
            username="historical-resident",
            apartament=apartment,
        )
        complaint = PreviousComplains.objects.create(
            user=user,
            complain_text="Historical complaint",
            status="PENDING",
        )
        received_at = complaint.received_at

        executor.loader.build_graph()
        executor.migrate([("apartments", target_migration)])

        migrated_complaint = Complains.objects.select_related(
            "apartament",
            "user",
        ).get(pk=complaint.pk)
        self.assertEqual(migrated_complaint.apartament_id, apartment.pk)
        self.assertEqual(migrated_complaint.apartament.name, apartment.name)
        self.assertEqual(migrated_complaint.user_id, user.pk)
        self.assertEqual(migrated_complaint.user.username, user.username)
        self.assertEqual(migrated_complaint.complain_text, "Historical complaint")
        self.assertEqual(migrated_complaint.status, "PENDING")
        self.assertEqual(migrated_complaint.received_at, received_at)

        current_user = get_user_model().objects.get(pk=user.pk)
        current_user.delete()
        migrated_complaint.refresh_from_db()
        self.assertIsNone(migrated_complaint.user)
        self.assertEqual(migrated_complaint.apartament_id, apartment.pk)
        self.assertEqual(migrated_complaint.complain_text, "Historical complaint")
        self.assertEqual(migrated_complaint.status, "PENDING")
        self.assertEqual(migrated_complaint.received_at, received_at)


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
            apartament=apartment,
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
