from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from .models import Apartment, Complaint, Package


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
        complain = Complaint.objects.get()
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
        self.assertFalse(Complaint.objects.exists())

    def test_user_sees_only_their_own_complains(self):
        own_complain = Complaint.objects.create(
            user=self.user,
            complain_text="My complaint",
        )
        Complaint.objects.create(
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
            apartament=apartment,
            package_name="Letter",
        )

        self.assertIn("Letter", str(package))
        self.assertIn("A101", str(package))

    def test_complain_defaults_to_pending(self):
        user = get_user_model().objects.create_user(username="resident")
        complain = Complaint.objects.create(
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


class ComplaintRenameMigrationTests(TransactionTestCase):
    old_migration = "0005_complains_received_at"
    new_migration = "0006_rename_complains_complaint"

    def migrate(self, target):
        call_command("migrate", "apartments", target, verbosity=0)
        return MigrationExecutor(connection).loader.project_state(
            [("apartments", target)]
        ).apps

    def test_rename_preserves_data_identity_permissions_and_admin_access(self):
        self.addCleanup(self.migrate, self.new_migration)
        old_apps = self.migrate(self.old_migration)
        user = get_user_model().objects.create_user(
            username="complaint-manager", is_staff=True
        )
        complaint = old_apps.get_model("apartments", "Complains").objects.create(
            user_id=user.pk, complain_text="Noisy hallway", status="RESOLVED"
        )
        content_type = ContentType.objects.get(
            app_label="apartments", model="complains"
        )
        permissions = {
            action: Permission.objects.get(
                content_type=content_type, codename=f"{action}_complains"
            ).pk
            for action in ("add", "change", "delete", "view")
        }
        user.user_permissions.add(permissions["view"])
        group = Group.objects.create(name="Complaint managers")
        group.permissions.add(
            *(pk for action, pk in permissions.items() if action != "view")
        )
        user.groups.add(group)

        self.migrate(self.new_migration)

        renamed = Complaint.objects.get(pk=complaint.pk)
        self.assertEqual(Complaint.objects.count(), 1)
        self.assertEqual(renamed.user_id, user.pk)
        self.assertEqual(renamed.complain_text, complaint.complain_text)
        self.assertEqual(renamed.status, complaint.status)
        self.assertEqual(renamed.received_at, complaint.received_at)
        content_type.refresh_from_db()
        self.assertEqual(content_type.model, "complaint")
        self.assertEqual(ContentType.objects.get_for_model(Complaint).pk, content_type.pk)
        self.assertFalse(ContentType.objects.filter(
            app_label="apartments", model="complains"
        ).exists())
        for action, pk in permissions.items():
            permission = Permission.objects.get(pk=pk)
            self.assertEqual(permission.content_type_id, content_type.pk)
            self.assertEqual(permission.codename, f"{action}_complaint")
            self.assertEqual(permission.name, f"Can {action} complaint")
            self.assertTrue(user.has_perm(f"apartments.{action}_complaint"))
        self.assertEqual(set(user.user_permissions.values_list("pk", flat=True)),
                         {permissions["view"]})
        self.assertEqual(set(group.permissions.values_list("pk", flat=True)),
                         set(permissions.values()) - {permissions["view"]})
        self.assertEqual(Permission.objects.filter(content_type=content_type).count(), 4)
        self.client.force_login(user)
        response = self.client.get(reverse("admin:apartments_complaint_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, complaint.complain_text)
        response = self.client.get(
            reverse("admin:apartments_complaint_change", args=[complaint.pk])
        )
        self.assertEqual(response.status_code, 200)

        old_apps = self.migrate(self.old_migration)
        self.assertTrue(old_apps.get_model("apartments", "Complains").objects.filter(
            pk=complaint.pk, user_id=user.pk, complain_text=complaint.complain_text
        ).exists())
        content_type.refresh_from_db()
        self.assertEqual(content_type.model, "complains")
        for action, pk in permissions.items():
            self.assertEqual(Permission.objects.get(pk=pk).codename, f"{action}_complains")
