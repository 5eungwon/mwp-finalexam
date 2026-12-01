from django.contrib import admin
from .models import Event, Post

@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ['id', 'title', 'owner', 'class_name', 'zone_id', 'review_status', 'captured_at']
    list_filter = ['class_name', 'review_status', 'zone_id']
    search_fields = ['title', 'owner__username']

admin.site.register(Post)
