from django.db import migrations


PERMISSIONS = {
    "add_complains": ("add_complaint", "Can add complaint"),
    "change_complains": ("change_complaint", "Can change complaint"),
    "delete_complains": ("delete_complaint", "Can delete complaint"),
    "view_complains": ("view_complaint", "Can view complaint"),
}


def rename_complains_permissions(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    for old_codename, (new_codename, new_name) in PERMISSIONS.items():
        Permission.objects.filter(
            content_type__app_label="apartments",
            content_type__model="complaint",
            codename=old_codename,
        ).update(
            codename=new_codename,
            name=new_name,
        )


def rename_complaint_permissions(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    for old_codename, (new_codename, _) in PERMISSIONS.items():
        Permission.objects.filter(
            content_type__app_label="apartments",
            content_type__model="complaint",
            codename=new_codename,
        ).update(
            codename=old_codename,
            name=f"Can {old_codename.split('_')[0]} complains",
        )


class Migration(migrations.Migration):

    dependencies = [
        ("apartments", "0005_complains_received_at"),
    ]

    operations = [
        migrations.RenameModel(
            old_name="Complains",
            new_name="Complaint",
        ),
        migrations.RunPython(
            rename_complains_permissions,
            rename_complaint_permissions,
        ),
    ]
