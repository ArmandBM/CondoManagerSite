from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase


class ComplainsStatusMigrationTests(TransactionTestCase):
    def test_migration_converts_only_legacy_pending_status(self):
        user = get_user_model().objects.create_user(username="resident")
        statuses = ("Pending", "PENDING", "RESOLVED", "IGNORED")
        call_command("migrate", "apartments", "0005_complains_received_at")

        with connection.cursor() as cursor:
            for status in statuses:
                cursor.execute(
                    """
                    INSERT INTO apartments_complains
                        (user_id, complain_text, status, received_at)
                    VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
                    """,
                    [user.pk, f"Complaint {status}", status],
                )

        call_command("migrate", "apartments")

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT status FROM apartments_complains ORDER BY id"
            )
            migrated_statuses = [row[0] for row in cursor.fetchall()]

        self.assertEqual(migrated_statuses, ["PENDING", "PENDING", "RESOLVED", "IGNORED"])
