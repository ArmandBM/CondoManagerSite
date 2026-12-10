from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('apartments', '0005_complains_received_at'),
    ]

    operations = [
        migrations.RenameModel(
            old_name='Complains',
            new_name='Complaint',
        ),
    ]
