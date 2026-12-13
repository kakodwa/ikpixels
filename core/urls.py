from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("about/", views.about, name="about"),
    path("services/", views.services, name="services"),
    path("projects/", views.projects, name="projects"),
    path("technologies/", views.technologies, name="technologies"),
    path("company-profile/", views.company_profile, name="company_profile"),
    path("contact/", views.contact, name="contact"),
    # REST API endpoints
    path("api/enquiries/", views.api_create_enquiry, name="api_create_enquiry"),
    path("api/projects/", views.api_list_projects, name="api_list_projects"),

    path("pricing/", views.pricing, name="pricing"),
]
