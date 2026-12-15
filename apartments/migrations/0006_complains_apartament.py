import django.db.models.deletion
from django.db import migrations, models


def backfill_complaint_apartment(apps, schema_editor):
    Complains = apps.get_model("apartments", "Complains")
    complaints = Complains.objects.select_related("user__apartament").only(
        "id",
        "user__apartament_id",
    )

    for complaint in complaints.iterator():
        complaint.apartament_id = complaint.user.apartament_id
        complaint.save(update_fields=["apartament"])


def restore_complaint_user(apps, schema_editor):
    Complains = apps.get_model("apartments", "Complains")
    complaints = Complains.objects.select_related("apartament").only("id", "apartament_id")

    for complaint in complaints.iterator():
        user = complaint.apartament.user_set.order_by("pk").first()
        if user is not None:
            complaint.user = user
            complaint.save(update_fields=["user"])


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
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                to="apartments.user",
            ),
        ),
        migrations.RunPython(migrations.RunPython.noop, restore_complaint_user),
        migrations.RemoveField(
            model_name="complains",
            name="user",
        ),
    ]
