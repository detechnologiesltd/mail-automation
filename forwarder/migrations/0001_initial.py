from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='ProcessedMessage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('account_id', models.CharField(db_index=True, max_length=64)),
                ('message_id', models.CharField(max_length=512)),
                ('uid', models.PositiveIntegerField(blank=True, null=True)),
                ('mailbox', models.CharField(blank=True, default='', max_length=128)),
                ('subject', models.CharField(blank=True, default='', max_length=998)),
                ('forwarded_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'indexes': [
                    models.Index(fields=['account_id', 'mailbox', 'uid'], name='forwarder_p_account_7ebea0_idx'),
                ],
                'constraints': [
                    models.UniqueConstraint(
                        fields=('account_id', 'message_id'),
                        name='unique_account_message_id',
                    ),
                ],
            },
        ),
    ]
