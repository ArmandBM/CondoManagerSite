from django.db import migrations, models
import django.db.models.deletion


def backfill_complaint_apartment(apps, schema_editor):
    Complains = apps.get_model("apartments", "Complains")
    complaints = Complains.objects.select_related("user", "user__apartament").filter(
        apartament__isnull=True,
        user__isnull=False,
    )
    for complaint in complaints:
        complaint.apartament = complaint.user.apartament
        if complaint.apartament is not None:
            complaint.save(update_fields=["apartament"])


class Migration(migrations.Migration):

    dependencies = [
        ("apartments", "0005_complains_received_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="complains",
            name="apartament",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                to="apartments.apartment",
            ),
        ),
        migrations.RunPython(backfill_complaint_apartment, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="complains",
            name="user",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                to="apartments.user",
            ),
        ),
    ]
