from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils.module_loading import import_string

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
        self.user = get_user_model().objects.create_user(
            username="resident",
            password=self.password,
        )
        self.other_user = get_user_model().objects.create_user(
            username="neighbor",
            password=self.password,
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
        self.assertEqual(complain.complain_text, "The elevator is not working.")
        self.assertEqual(complain.status, "PENDING")
        self.assertContains(response, "Pending")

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
            complain_text="My complaint",
        )
        Complains.objects.create(
            user=self.other_user,
            complain_text="Another resident's complaint",
        )
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.get(reverse("complains"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own_complain.complain_text)
        self.assertNotContains(response, "Another resident's complaint")

    def test_complain_status_displays_choice_label(self):
        complain = Complains.objects.create(
            user=self.user,
            complain_text="My complaint",
            status="PENDING",
        )
        self.client.login(username=self.user.username, password=self.password)

        response = self.client.get(reverse("complains"))

        self.assertContains(response, complain.get_status_display())
        self.assertNotContains(response, "PENDING")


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

        self.assertEqual(complain.status, "PENDING")
        complain.full_clean()

    def test_user_string_includes_username_and_apartment(self):
        apartment = Apartment.objects.create(name="A101")
        user = get_user_model().objects.create_user(
            username="resident",
            apartament=apartment,
        )

        self.assertEqual(str(user), "resident - Apartment: A101")


class ComplainsStatusMigrationTests(TestCase):
    def test_migration_converts_only_pending_label(self):
        user = get_user_model().objects.create_user(username="resident")
        pending_label = Complains.objects.create(
            user=user,
            complain_text="Pending label",
            status="Pending",
        )
        pending_key = Complains.objects.create(
            user=user,
            complain_text="Pending key",
            status="PENDING",
        )
        resolved = Complains.objects.create(
            user=user,
            complain_text="Resolved",
            status="RESOLVED",
        )
        ignored = Complains.objects.create(
            user=user,
            complain_text="Ignored",
            status="IGNORED",
        )
        custom = Complains.objects.create(
            user=user,
            complain_text="Custom",
            status="CUSTOM",
        )
        convert_pending_status = import_string(
            "apartments.migrations.0006_complains_status_pending.convert_pending_status"
        )

        convert_pending_status(apps, None)

        pending_label.refresh_from_db()
        pending_key.refresh_from_db()
        resolved.refresh_from_db()
        ignored.refresh_from_db()
        custom.refresh_from_db()
        self.assertEqual(pending_label.status, "PENDING")
        self.assertEqual(pending_key.status, "PENDING")
        self.assertEqual(resolved.status, "RESOLVED")
        self.assertEqual(ignored.status, "IGNORED")
        self.assertEqual(custom.status, "CUSTOM")
