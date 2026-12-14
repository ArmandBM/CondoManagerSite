from django.contrib.auth import get_user_model
from django.contrib import admin
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import RequestFactory, TestCase, TransactionTestCase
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
            apartment=self.apartment,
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
            apartment=self.apartment,
            package_name="Own parcel",
        )
        Package.objects.create(
            apartment=self.other_apartment,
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


class ModelTests(TestCase):
    def test_apartment_string_is_name(self):
        apartment = Apartment.objects.create(name="A101")

        self.assertEqual(str(apartment), "A101")

    def test_package_string_includes_name_and_apartment(self):
        apartment = Apartment.objects.create(name="A101")
        package = Package.objects.create(
            apartment=apartment,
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
            apartment=apartment,
        )

        self.assertEqual(str(user), "resident - Apartment: A101")


class ApartmentAdminTests(TestCase):
    def test_apartment_is_available_in_admin_forms(self):
        apartment = Apartment.objects.create(name="A101")
        user = get_user_model()(username="admin", is_staff=True, is_superuser=True)
        request = RequestFactory().get("/admin/")
        request.user = user

        for model, obj in (
            (get_user_model(), None),
            (get_user_model(), user),
            (Package, None),
        ):
            with self.subTest(model=model.__name__, adding=obj is None):
                form = admin.site._registry[model].get_form(request, obj)
                self.assertIn("apartment", form.base_fields)
                self.assertNotIn("apartament", form.base_fields)
                self.assertEqual(
                    form.base_fields["apartment"].clean(str(apartment.pk)),
                    apartment,
                )


class ApartmentFieldMigrationTests(TransactionTestCase):
    migrate_from = ("apartments", "0005_complains_received_at")
    migrate_to = ("apartments", "0006_rename_apartament_apartment")

    def test_rename_preserves_existing_relationships(self):
        executor = MigrationExecutor(connection)
        self.addCleanup(self.restore_latest_schema)
        executor.migrate([self.migrate_from])
        old_apps = executor.loader.project_state([self.migrate_from]).apps
        apartment = old_apps.get_model("apartments", "Apartment").objects.create(
            name="A101"
        )
        old_user = old_apps.get_model("apartments", "User")
        resident = old_user.objects.create(username="resident", apartament=apartment)
        unassigned = old_user.objects.create(username="unassigned")
        package = old_apps.get_model("apartments", "Package").objects.create(
            apartament=apartment, package_name="Letter"
        )

        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_to])

        resident = get_user_model().objects.get(pk=resident.pk)
        self.assertEqual(resident.apartment_id, apartment.pk)
        self.assertIsNone(get_user_model().objects.get(pk=unassigned.pk).apartment)
        self.assertEqual(Package.objects.get(pk=package.pk).apartment_id, apartment.pk)
        self.assertEqual(
            list(Package.objects.filter(apartment=resident.apartment).values_list("pk", flat=True)),
            [package.pk],
        )

    def restore_latest_schema(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
