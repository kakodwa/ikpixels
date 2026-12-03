from django.db import models
from django.templatetags.static import static


class Service(models.Model):
    number = models.CharField(max_length=10, help_text="Display order badge e.g. 01")
    title = models.CharField(max_length=150)
    slug = models.SlugField(unique=True)
    summary = models.TextField()
    highlights = models.TextField(help_text="Separate bullet points with a pipe character (|)")
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def highlight_list(self):
        return [item.strip() for item in self.highlights.split("|") if item.strip()]

    def __str__(self):
        return f"{self.number} - {self.title}"


class Project(models.Model):
  
    CATEGORY_CHOICES = [
    ("ecommerce", "E-Commerce & Web"),
    ("education", "Education & MIS"),
    ("mobile", "Mobile Applications"),
    ("corporate", "Digital Platforms"),
    ("design", "Graphic Design"),
]

    BANNER_CHOICES = [
        ("banner-malatrade", "Navy Teal Gradient"),
        ("banner-nyimbo", "Emerald Green Gradient"),
        ("banner-platform", "Corporate Deep Blue Gradient"),
    ]

    title = models.CharField(max_length=150)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default="corporate")
    subtitle = models.CharField(max_length=150, help_text="e.g. Centralized School Management Hub")
    status = models.CharField(max_length=120, default="Active")
    tagline = models.CharField(max_length=255)
    description = models.TextField()
    features = models.TextField(help_text="Separate key features with a pipe character (|)")
    technologies = models.CharField(
        max_length=255,
        help_text="Comma-separated technologies e.g. Python, Django, PostgreSQL"
    )

    live_url = models.URLField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Optional live project URL (e.g. https://malatrade.mw) for visitors to open directly."
    )
 
    image = models.ImageField(
        upload_to="projects/",
        blank=True,
        null=True,
        help_text="Upload project screenshot (PNG/JPG/WebP). Falls back to default placeholder if empty."
    )
    default_placeholder = models.CharField(
        max_length=255,
        default="img/project-platform.svg",
        help_text="Static placeholder path used when no image has been uploaded yet."
    )
    banner_class = models.CharField(max_length=40, choices=BANNER_CHOICES, default="banner-platform")
    is_featured = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]

    @property
    def get_image_url(self):
        if self.image and hasattr(self.image, "url"):
            return self.image.url
        return static(self.default_placeholder)

    def feature_list(self):
        return [f.strip() for f in self.features.split("|") if f.strip()]

    def tech_list(self):
        return [t.strip() for t in self.technologies.split(",") if t.strip()]

    def __str__(self):
        return self.title


class ProjectEnquiry(models.Model):
    STATUS_CHOICES = [
        ("new", "New Enquiry"),
        ("reviewing", "Under Review"),
        ("contacted", "Client Contacted"),
        ("proposal_sent", "Proposal Sent"),
        ("closed", "Closed"),
    ]

    full_name = models.CharField(max_length=150)
    organization = models.CharField(max_length=180, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=50)
    service_type = models.CharField(max_length=150)
    project_details = models.TextField()
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default="new")
    internal_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Project Enquiry"
        verbose_name_plural = "Project Enquiries"

    def __str__(self):
        org = f" ({self.organization})" if self.organization else ""
        return f"#{self.id} - {self.full_name}{org} [{self.service_type}]"
