import django.db.models.deletion
from django.db import migrations, models


def backfill_complaint_apartments(apps, schema_editor):
    Complains = apps.get_model("apartments", "Complains")
    database_alias = schema_editor.connection.alias

    for complain in Complains.objects.using(database_alias).select_related("user"):
        complain.apartment = complain.user.apartament
        complain.save(update_fields=["apartment"])


def reset_complaint_apartments(apps, schema_editor):
    Complains = apps.get_model("apartments", "Complains")
    database_alias = schema_editor.connection.alias

    for complain in Complains.objects.using(database_alias):
        complain.apartment = None
        complain.save(update_fields=["apartment"])


class Migration(migrations.Migration):
    dependencies = [
        ("apartments", "0005_complains_received_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="complains",
            name="apartment",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                to="apartments.apartment",
            ),
        ),
        migrations.RunPython(backfill_complaint_apartments, reset_complaint_apartments),
        migrations.RemoveField(
            model_name="complains",
            name="user",
        ),
    ]
