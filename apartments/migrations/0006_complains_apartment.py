from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings


def backfill_complaints_apartment(apps, schema_editor):
    Complains = apps.get_model("apartments", "Complains")
    complaints = Complains.objects.select_related("user").filter(
        apartment__isnull=True,
    )
    for complaint in complaints:
        complaint.apartment = complaint.user.apartament
        complaint.save(update_fields=["apartment"])


class Migration(migrations.Migration):

    dependencies = [
        ("apartments", "0005_complains_received_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="complains",
            name="apartment",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                to="apartments.apartment",
            ),
        ),
        migrations.RunPython(backfill_complaints_apartment, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="complains",
            name="user",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
