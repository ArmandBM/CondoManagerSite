from django.db import migrations, models


def normalize_statuses(apps, schema_editor):
    complaints = apps.get_model("apartments", "Complains")
    for label, key in (
        ("Pending", "PENDING"),
        ("Resolved", "RESOLVED"),
        ("Ignored", "IGNORED"),
    ):
        complaints.objects.using(schema_editor.connection.alias).filter(
            status=label
        ).update(status=key)


class Migration(migrations.Migration):
    dependencies = [
        ("apartments", "0005_complains_received_at"),
    ]

    operations = [
        migrations.AlterField(
            model_name="complains",
            name="status",
            field=models.CharField(
                choices=[
                    ("PENDING", "Pending"),
                    ("RESOLVED", "Resolved"),
                    ("IGNORED", "Ignored"),
                ],
                default="PENDING",
                max_length=10,
            ),
        ),
        migrations.RunPython(normalize_statuses, migrations.RunPython.noop),
    ]
