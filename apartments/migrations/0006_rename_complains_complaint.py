from django.contrib.contenttypes.management import RenameContentType
from django.db import migrations


def rename_complaint_permissions(apps, schema_editor, old_model, new_model):
    Permission = apps.get_model("auth", "Permission")
    for action in ("add", "change", "delete", "view"):
        Permission.objects.filter(
            content_type__app_label="apartments",
            content_type__model=new_model,
            codename=f"{action}_{old_model}",
        ).update(
            codename=f"{action}_{new_model}",
            name=f"Can {action} {new_model}",
        )


def rename_permissions_forward(apps, schema_editor):
    rename_complaint_permissions(apps, schema_editor, "complains", "complaint")


def rename_permissions_backward(apps, schema_editor):
    rename_complaint_permissions(apps, schema_editor, "complaint", "complains")


class Migration(migrations.Migration):

    dependencies = [
        ("apartments", "0005_complains_received_at"),
    ]

    operations = [
        migrations.RenameModel(old_name="Complains", new_name="Complaint"),
        RenameContentType("apartments", "complains", "complaint"),
        migrations.RunPython(rename_permissions_forward, rename_permissions_backward),
    ]
