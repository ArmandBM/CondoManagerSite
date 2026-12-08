from django.db import migrations


def normalize_pending_status(apps, schema_editor):
    Complains = apps.get_model("apartments", "Complains")
    Complains.objects.using(schema_editor.connection.alias).filter(
        status="Pending"
    ).update(status="PENDING")


class Migration(migrations.Migration):
    dependencies = [
        ("apartments", "0006_alter_complains_status"),
    ]

    operations = [
        # The original legacy rows cannot be distinguished after normalization.
        migrations.RunPython(normalize_pending_status, migrations.RunPython.noop),
    ]
