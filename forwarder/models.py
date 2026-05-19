from django.db import models


class ProcessedMessage(models.Model):
    account_id = models.CharField(max_length=64, db_index=True)
    message_id = models.CharField(max_length=512)
    uid = models.PositiveIntegerField(null=True, blank=True)
    mailbox = models.CharField(max_length=128, blank=True, default='')
    subject = models.CharField(max_length=998, blank=True, default='')
    forwarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['account_id', 'message_id'],
                name='unique_account_message_id',
            )
        ]
        indexes = [
            models.Index(fields=['account_id', 'mailbox', 'uid']),
        ]

    def __str__(self):
        return f'{self.account_id}: {self.subject[:60]}'
