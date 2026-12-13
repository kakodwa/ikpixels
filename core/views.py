import json
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST
from .models import Project, Service
from .forms import ProjectEnquiryForm


def _ensure_initial_projects():
    """Populate default IKPixels portfolio projects on first run if database is empty."""
    if Project.objects.exists():
        return
    defaults = [
        Project(
            title="aretéEDU",
            category="education",
            subtitle="Centralized Private School Admissions, Examinations, Payment & Gradebook Hub",
            status="Flagship Education System • Active",
            tagline="Developed for the Malawian Private Education Ecosystem.",
            description=(
                "aretéEDU is a centralized private school management hub engineered specifically for the Malawian "
                "private education ecosystem. It unifies student admissions, examination scheduling and grading, "
                "digital fee payments, and automated academic gradebooks into a single secure platform."
            ),
            features=(
                "End-to-end online & administrative student admissions management | "
                "Automated examinations, continuous assessment & digital gradebook hub | "
                "Integrated school fee invoicing, payment tracking & receipts | "
                "Parent, teacher & administrator portals tailored for Malawian private schools"
            ),
            technologies="Python, Django, PostgreSQL, HTML / CSS / JS, Payment Integration",
            default_placeholder="img/project-areteedu.svg",
            banner_class="banner-malatrade",
            order=1,
        ),
        Project(
            title="MalaTrade",
            category="ecommerce",
            subtitle="E-Commerce & Digital Marketplace",
            status="Active Platform • Ongoing Enhancements",
            tagline="Connecting buyers and sellers across Malawi through a structured digital commerce ecosystem.",
            description=(
                "MalaTrade is a comprehensive e-commerce and digital marketplace platform engineered to simplify "
                "online trade for Malawian merchants and consumers. The platform supports structured product "
                "catalogues, vendor storefronts, order tracking, and integrated digital payment workflows."
            ),
            features=(
                "Multi-category product catalog with search and filtering | "
                "Vendor onboarding, inventory management & order dashboard | "
                "Checkout flow prepared for local payment gateway integration | "
                "Mobile-responsive storefront optimized for low-bandwidth browsing"
            ),
            technologies="Python, Django, PostgreSQL, HTML / CSS / JS, Payment Integration",
            default_placeholder="img/project-malatrade.svg",
            banner_class="banner-platform",
            order=2,
        ),
        Project(
            title="MalaTrade SMS Gateway App",
            category="mobile",
            subtitle="SMS Gateway & Automated Notification App",
            status="Deployed • Active Companion App",
            tagline="Reliable mobile SMS gateway bridging web applications with instant mobile notifications.",
            description=(
                "The MalaTrade SMS Gateway App is a dedicated mobile messaging gateway application built to automate "
                "transactional SMS alerts, order status updates, one-time passwords (OTPs), and customer notifications "
                "directly from web platforms and business systems."
            ),
            features=(
                "Automated REST API queue processing for outgoing transactional SMS | "
                "Real-time delivery status tracking & retry handling | "
                "Supports order confirmations, payment alerts & OTP verification | "
                "Lightweight Android background service with secure API key authentication"
            ),
            technologies="Flutter, Dart, Android SMS API, REST API, Python / Django",
            default_placeholder="img/project-malatrade-sms.svg",
            banner_class="banner-nyimbo",
            order=3,
        ),
        Project(
            title="Nyimbo Za Kuunika",
            category="mobile",
            subtitle="Mobile Application",
            status="Deployed & Active",
            tagline="Accessible, offline-capable digital hymnal mobile application for congregations and individuals.",
            description=(
                "Nyimbo Za Kuunika is a purpose-built church hymnal mobile application designed to provide fast, "
                "distraction-free access to hymns anytime, anywhere—without requiring an active internet connection during worship services."
            ),
            features=(
                "Instant hymn lookup by hymn number, title, or lyrical keywords | "
                "100% offline local database for reliable use in any location | "
                "Bookmarking / favourites list and adjustable reading typography | "
                "Clean, lightweight cross-platform UI engineered with Flutter"
            ),
            technologies="Flutter, Dart, Local SQLite / Storage, UI/UX Design",
            default_placeholder="img/project-nyimbo.svg",
            banner_class="banner-nyimbo",
            order=4,
        ),
        Project(
            title="IKPixels Digital Platform",
            category="corporate",
            subtitle="Web-Based Digital Platform",
            status="Live Corporate Platform",
            tagline="Corporate digital hub, capability showcase, and client project enquiry system.",
            description=(
                "The IKPixels Digital Platform serves as our primary corporate web presence and client engagement "
                "portal—presenting our software engineering services, verified company profile, technical stack, "
                "and structured project onboarding channels."
            ),
            features=(
                "Institutional-grade presentation of capabilities and corporate credentials | "
                "Structured project portfolio and technology stack documentation | "
                "Integrated client enquiry and tender consultation workflow | "
                "SEO-optimized, fast-loading responsive architecture"
            ),
            technologies="Python, Django, HTML5 & CSS3, JavaScript, PostgreSQL, REST API",
            default_placeholder="img/project-platform.svg",
            banner_class="banner-platform",
            order=5,
        ),
    ]
    Project.objects.bulk_create(defaults)


def index(request):
    #_ensure_initial_projects()
    featured_projects = Project.objects.filter(is_featured=True)[:4]
    return render(request, "index.html", {"featured_projects": featured_projects})


def about(request):
    return render(request, "about.html")


def services(request):
    db_services = Service.objects.filter(is_active=True)
    return render(request, "services.html", {"db_services": db_services})


def projects(request):
    _ensure_initial_projects()
    all_projects = Project.objects.all()
    return render(request, "projects.html", {"projects": all_projects})


def technologies(request):
    return render(request, "technologies.html")


def company_profile(request):
    _ensure_initial_projects()
    all_projects = Project.objects.all()
    return render(request, "company-profile.html", {"projects": all_projects})


from django.shortcuts import render, redirect
from django.contrib import messages
from .models import Project  # plus your enquiry model if you save enquiries to DB


def pricing(request):
    return render(request, "pricing.html")


def contact(request):
    initial_subject = request.GET.get("subject", "").strip()

    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        organization = request.POST.get("organization", "").strip()
        email = request.POST.get("email", "").strip()
        phone = request.POST.get("phone", "").strip()
        subject = request.POST.get("subject", "").strip()
        service_type = request.POST.get("service_type", "").strip()
        project_details = request.POST.get("project_details", "").strip()

        if subject:
            project_details = f"Subject: {subject}\n\n{project_details}"

        ProjectEnquiry.objects.create(
            full_name=full_name,
            organization=organization,
            email=email,
            phone=phone,
            service_type=service_type,
            project_details=project_details,
        )

        messages.success(
            request,
            "Thank you! Your project enquiry has been received. Our team will respond shortly."
        )
        return redirect("contact")

    return render(
        request,
        "contact.html",
        {"initial_subject": initial_subject},
    )


@require_POST
def api_create_enquiry(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        payload = request.POST.dict()

    form = ProjectEnquiryForm(payload)
    if form.is_valid():
        enquiry = form.save()
        return JsonResponse(
            {
                "success": True,
                "enquiry_id": enquiry.id,
                "message": (
                    f"Thank you, {enquiry.full_name}. Your project enquiry has been saved in our "
                    "Django database and our technical team will respond shortly."
                ),
            },
            status=201,
        )

    first_error = next(iter(form.errors.values()))[0] if form.errors else "Invalid form submission."
    return JsonResponse({"success": False, "error": first_error, "errors": form.errors}, status=400)


@require_GET
def api_list_projects(request):
    _ensure_initial_projects()
    data = [
        {
            "id": p.id,
            "title": p.title,
            "category": p.category,
            "subtitle": p.subtitle,
            "status": p.status,
            "tagline": p.tagline,
            "description": p.description,
            "features": p.feature_list(),
            "technologies": p.tech_list(),
            "image_url": p.get_image_url,
        }
        for p in Project.objects.all()
    ]
    return JsonResponse({"projects": data})


