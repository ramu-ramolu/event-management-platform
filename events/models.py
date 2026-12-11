import secrets

from django import forms
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Organization(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    logo = models.ImageField(upload_to="logos/", blank=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Event(models.Model):
    STATUS = [("draft", "Draft"), ("published", "Published"), ("closed", "Registrations closed")]
    FONTS = [("Arial, sans-serif", "Modern"), ("Georgia, serif", "Classic"),
             ("'Courier New', monospace", "Mono")]

    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="events")
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField()
    category = models.CharField(max_length=80)
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    venue = models.CharField("Venue / location", max_length=255)
    is_online = models.BooleanField("Online event", default=False)
    organizer = models.CharField(max_length=150)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=20, blank=True)
    banner = models.ImageField(upload_to="banners/", blank=True)
    logo = models.ImageField(upload_to="event_logos/", blank=True)
    # ticketing rules
    max_registrations = models.PositiveIntegerField(default=100)
    reg_start = models.DateTimeField("Registration opens", null=True, blank=True)
    reg_end = models.DateTimeField("Registration closes", null=True, blank=True)
    # landing-page look
    theme_color = models.CharField(max_length=7, default="#0d6efd",
                                   validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$")])
    font = models.CharField(max_length=60, choices=FONTS, default=FONTS[0][0])
    status = models.CharField(max_length=10, choices=STATUS, default="draft")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:  # readable, unique URL: techfest-2027, techfest-2027-2 ...
            base = slugify(self.name) or "event"
            self.slug, n = base, 2
            while Event.objects.filter(slug=self.slug).exists():
                self.slug, n = f"{base}-{n}", n + 1
        super().save(*args, **kwargs)

    @property
    def seats_left(self):
        by_event = self.max_registrations - self.registrations.count()
        by_tickets = sum(t.seats_left for t in self.tickets.all())
        return max(0, min(by_event, by_tickets))

    @property
    def is_open(self):
        now = timezone.now()
        return (self.status == "published" and self.seats_left > 0
                and (not self.reg_start or self.reg_start <= now)
                and (not self.reg_end or now <= self.reg_end))


class Section(models.Model):
    KINDS = [("about", "About the Event"), ("schedule", "Event Schedule"),
             ("speakers", "Speakers / Guests"), ("sponsors", "Sponsors"),
             ("venue", "Venue Details"), ("faqs", "FAQs"), ("contact", "Contact Information")]
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="sections")
    kind = models.CharField(max_length=20, choices=KINDS)
    heading = models.CharField(max_length=150, blank=True, help_text="Leave empty to use the default title")
    content = models.TextField(blank=True)
    image = models.ImageField(upload_to="sections/", blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class FormField(models.Model):
    TYPES = [("text", "Short text"), ("textarea", "Long text"), ("email", "Email"),
             ("phone", "Phone"), ("number", "Number"), ("dropdown", "Dropdown"),
             ("radio", "Radio"), ("checkbox", "Checkbox"), ("date", "Date")]
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="fields")
    label = models.CharField(max_length=100)
    field_type = models.CharField(max_length=10, choices=TYPES)
    required = models.BooleanField(default=True)
    options = models.TextField(blank=True, help_text="Dropdown/radio/checkbox only: one option per line")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def as_form_field(self):
        """Turn this DB row into a real Django form field (with validation)."""
        opts = [(o.strip(), o.strip()) for o in self.options.splitlines() if o.strip()]
        kw = {"label": self.label, "required": self.required}
        t = self.field_type
        if t == "textarea":
            return forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), **kw)
        if t == "email":
            return forms.EmailField(**kw)
        if t == "phone":
            return forms.RegexField(r"^\+?[0-9\s\-]{7,15}$",
                                    error_messages={"invalid": "Enter a valid phone number."}, **kw)
        if t == "number":
            return forms.IntegerField(**kw)
        if t == "dropdown":
            return forms.ChoiceField(choices=[("", "---------")] + opts, **kw)
        if t == "radio":
            return forms.ChoiceField(choices=opts, widget=forms.RadioSelect, **kw)
        if t == "checkbox":
            return forms.MultipleChoiceField(choices=opts, widget=forms.CheckboxSelectMultiple, **kw)
        if t == "date":
            return forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), **kw)
        return forms.CharField(max_length=255, **kw)


class TicketCategory(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="tickets")
    name = models.CharField(max_length=80)
    quantity = models.PositiveIntegerField(help_text="Seats in this category")

    def __str__(self):
        return self.name

    @property
    def seats_left(self):
        return max(0, self.quantity - self.registrations.count())


class Registration(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    ticket = models.ForeignKey(TicketCategory, on_delete=models.PROTECT, related_name="registrations")
    reg_id = models.CharField(max_length=14, unique=True, editable=False)
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    data = models.JSONField(default=dict)  # answers to the organizer's custom fields
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.reg_id:
            self.reg_id = "REG-" + secrets.token_hex(4).upper()
        super().save(*args, **kwargs)
