from django.db import migrations


def rename_permissions(apps, schema_editor, old_name, new_name):
    Permission = apps.get_model("auth", "Permission")
    permissions = Permission.objects.using(schema_editor.connection.alias).filter(
        content_type__app_label="apartments",
        content_type__model="complaint",
    )
    for action in ("add", "change", "delete", "view"):
        permissions.filter(codename=f"{action}_{old_name}").update(
            codename=f"{action}_{new_name}",
            name=f"Can {action} {new_name}",
        )


def forwards(apps, schema_editor):
    rename_permissions(apps, schema_editor, "complains", "complaint")


def backwards(apps, schema_editor):
    rename_permissions(apps, schema_editor, "complaint", "complains")


class Migration(migrations.Migration):
    dependencies = [
        ("apartments", "0005_complains_received_at"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RenameModel(old_name="Complains", new_name="Complaint"),
        migrations.RunPython(forwards, backwards),
    ]
