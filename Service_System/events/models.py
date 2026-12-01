import uuid
from pathlib import Path
from django.conf import settings
from django.db import models


def private_image_path(instance, filename):
    # Never expose account names or accept a user-supplied path.
    return f'{instance.owner_id}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}'


class Event(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    client_event_id = models.UUIDField()
    title = models.CharField(max_length=120)
    captured_at = models.DateTimeField()
    class_name = models.CharField(max_length=32, choices=[('cat', '고양이'), ('dog', '강아지')])
    confidence = models.FloatField()
    zone_id = models.CharField(max_length=40)
    image = models.ImageField(upload_to=private_image_path)
    review_status = models.CharField(max_length=10, default='unread', choices=[('unread', '미확인'), ('reviewed', '확인 완료')])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-captured_at', '-id']
        constraints = [models.UniqueConstraint(fields=['owner', 'client_event_id'], name='unique_owner_client_event'),
                       models.CheckConstraint(condition=models.Q(confidence__gte=0, confidence__lte=1), name='confidence_range')]
        indexes = [models.Index(fields=['owner', 'captured_at']), models.Index(fields=['owner', 'review_status'])]


class Post(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    text = models.TextField(blank=True)
    image = models.ImageField(upload_to=private_image_path)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
