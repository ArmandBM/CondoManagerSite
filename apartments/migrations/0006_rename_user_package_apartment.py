from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('apartments', '0005_complains_received_at'),
    ]

    operations = [
        migrations.RenameField(
            model_name='user',
            old_name='apartament',
            new_name='apartment',
        ),
        migrations.RenameField(
            model_name='package',
            old_name='apartament',
            new_name='apartment',
        ),
    ]
