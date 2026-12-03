from django.contrib import admin
from django.utils.html import format_html
from .models import Service, Project, ProjectEnquiry


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("number", "title", "slug", "is_active", "order")
    list_editable = ("is_active", "order")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "summary")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("thumbnail_preview", "title", "category", "live_url", "status", "is_featured", "order")
    list_filter = ("category", "is_featured")
    list_editable = ("is_featured", "order")
    search_fields = ("title", "subtitle", "description", "technologies", "live_url")
    readonly_fields = ("thumbnail_preview",)

    def thumbnail_preview(self, obj):
        return format_html(
            '<img src="{}" style="width:72px; height:46px; object-fit:cover; border-radius:4px; border:1px solid #ddd;" />',
            obj.get_image_url,
        )
    thumbnail_preview.short_description = "Preview"





@admin.register(ProjectEnquiry)
class ProjectEnquiryAdmin(admin.ModelAdmin):
    list_display = ("id", "full_name", "organization", "phone", "service_type", "status", "created_at")
    list_filter = ("status", "service_type", "created_at")
    list_editable = ("status",)
    search_fields = ("full_name", "organization", "email", "phone", "project_details")
    readonly_fields = ("created_at",)
