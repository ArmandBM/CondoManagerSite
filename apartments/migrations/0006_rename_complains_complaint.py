from django.db import migrations


PERMISSION_NAMES = {
    "add": ("add_complains", "add_complaint", "Can add complaint"),
    "change": ("change_complains", "change_complaint", "Can change complaint"),
    "delete": ("delete_complains", "delete_complaint", "Can delete complaint"),
    "view": ("view_complains", "view_complaint", "Can view complaint"),
}


def update_complaint_content_type(apps, schema_editor):
    content_type = apps.get_model("contenttypes", "ContentType")
    permission = apps.get_model("auth", "Permission")

    content_type.objects.filter(
        app_label="apartments",
        model="complains",
    ).update(model="complaint")

    for old_codename, new_codename, name in PERMISSION_NAMES.values():
        permission.objects.filter(
            content_type__app_label="apartments",
            content_type__model="complaint",
            codename=old_codename,
        ).update(codename=new_codename, name=name)


def update_complains_content_type(apps, schema_editor):
    content_type = apps.get_model("contenttypes", "ContentType")
    permission = apps.get_model("auth", "Permission")

    content_type.objects.filter(
        app_label="apartments",
        model="complaint",
    ).update(model="complains")

    for old_codename, new_codename, name in PERMISSION_NAMES.values():
        permission.objects.filter(
            content_type__app_label="apartments",
            content_type__model="complains",
            codename=new_codename,
        ).update(codename=old_codename, name=f"Can {old_codename.split('_')[0]} complains")


class Migration(migrations.Migration):

    dependencies = [
        ("apartments", "0005_complains_received_at"),
    ]

    operations = [
        migrations.RenameModel(old_name="Complains", new_name="Complaint"),
        migrations.RunPython(
            update_complaint_content_type,
            reverse_code=update_complains_content_type,
        ),
    ]
