from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings


def set_apartment_from_user(apps, schema_editor):
    Complains = apps.get_model("apartments", "Complains")
    User = apps.get_model("apartments", "User")
    database_alias = schema_editor.connection.alias

    for complain in Complains.objects.using(database_alias).iterator():
        user = User.objects.using(database_alias).filter(
            pk=complain.user_id
        ).first()
        if user is not None and user.apartament_id is not None:
            complain.apartment_id = user.apartament_id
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
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                to="apartments.apartment",
            ),
        ),
        migrations.RunPython(
            set_apartment_from_user,
            migrations.RunPython.noop,
        ),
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
