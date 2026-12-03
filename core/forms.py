from django import forms
from .models import ProjectEnquiry


class ProjectEnquiryForm(forms.ModelForm):
    class Meta:
        model = ProjectEnquiry
        fields = [
            "full_name",
            "organization",
            "email",
            "phone",
            "service_type",
            "project_details",
        ]
