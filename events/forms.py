from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from .models import Event, FormField, Organization, Section, TicketCategory

User = get_user_model()
PHONE_RE = r"^\+?[0-9\s\-]{7,15}$"
PHONE_ERR = {"invalid": "Enter a valid phone number (7-15 digits)."}


class SignupForm(forms.Form):
    name = forms.CharField(max_length=150, label="Organization name")
    email = forms.EmailField()
    phone = forms.RegexField(PHONE_RE, error_messages=PHONE_ERR)
    password = forms.CharField(widget=forms.PasswordInput)
    logo = forms.ImageField(required=False)
    description = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), required=False)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(username=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_password(self):
        validate_password(self.cleaned_data["password"])
        return self.cleaned_data["password"]

    def save(self):
        d = self.cleaned_data
        user = User.objects.create_user(username=d["email"], email=d["email"], password=d["password"])
        return Organization.objects.create(user=user, name=d["name"], phone=d["phone"],
                                           logo=d.get("logo") or "", description=d["description"])


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        exclude = ["org", "slug", "status"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
            "reg_start": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "reg_end": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "theme_color": forms.TextInput(attrs={"type": "color"}),
        }

    def clean(self):
        c = super().clean()
        if c.get("start_time") and c.get("end_time") and c["end_time"] <= c["start_time"]:
            raise forms.ValidationError("End time must be after start time.")
        if c.get("reg_start") and c.get("reg_end") and c["reg_end"] <= c["reg_start"]:
            raise forms.ValidationError("Registration end must be after its start.")
        return c


class SectionForm(forms.ModelForm):
    class Meta:
        model = Section
        fields = ["kind", "heading", "content", "image"]
        widgets = {"content": forms.Textarea(attrs={"rows": 5})}


class FieldForm(forms.ModelForm):
    class Meta:
        model = FormField
        fields = ["label", "field_type", "required", "options"]
        widgets = {"options": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        c = super().clean()
        if c.get("field_type") in ("dropdown", "radio", "checkbox") and not (c.get("options") or "").strip():
            self.add_error("options", "Add at least one option for this field type.")
        return c


class TicketForm(forms.ModelForm):
    class Meta:
        model = TicketCategory
        fields = ["name", "quantity"]


class RegistrationForm(forms.Form):
    """Public form = 3 fixed fields + ticket + the organizer's custom fields."""
    name = forms.CharField(max_length=150, label="Full name")
    email = forms.EmailField()
    phone = forms.RegexField(PHONE_RE, error_messages=PHONE_ERR)

    def __init__(self, event, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ticket = forms.ModelChoiceField(event.tickets.all(), empty_label=None, label="Ticket category")
        ticket.label_from_instance = lambda t: f"{t.name} ({t.seats_left} left)"
        self.fields["ticket"] = ticket
        for f in event.fields.all():
            self.fields[f"f_{f.id}"] = f.as_form_field()

    def clean_ticket(self):
        ticket = self.cleaned_data["ticket"]
        if ticket.seats_left <= 0:
            raise forms.ValidationError("This ticket category is sold out.")
        return ticket
