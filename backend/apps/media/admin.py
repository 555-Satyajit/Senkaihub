from django.contrib import admin
from unfold.admin import ModelAdmin

from apps.media.models import MediaUpload


@admin.register(MediaUpload)
class MediaUploadAdmin(ModelAdmin):
    list_display = ("id", "owner", "kind", "status", "error_code", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("owner__username",)
    readonly_fields = [f.name for f in MediaUpload._meta.fields]
