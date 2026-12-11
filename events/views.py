import csv
from datetime import date
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import EventForm, FieldForm, RegistrationForm, SectionForm, SignupForm, TicketForm
from .models import Event, FormField, Registration, Section, TicketCategory

CHILDREN = {  # kind in URL -> (model, form, title)
    "section": (Section, SectionForm, "Landing page section"),
    "field": (FormField, FieldForm, "Registration form field"),
    "ticket": (TicketCategory, TicketForm, "Ticket category"),
}


# ---------- helpers ----------
def org_required(view):
    """Login required AND the user must own an organization."""
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not hasattr(request.user, "organization"):
            messages.error(request, "This account is not an organization.")
            return redirect("login")
        return view(request, *args, **kwargs)
    return wrapper


def own_event(request, pk):
    """Access control: another organization's event simply returns 404."""
    return get_object_or_404(Event, pk=pk, org=request.user.organization)


def child_model(kind):
    if kind not in CHILDREN:
        raise Http404
    return CHILDREN[kind]


def page(request, form, title, button="Save"):
    return render(request, "form.html", {"form": form, "title": title, "button": button})


# ---------- organization ----------
def signup(request):
    form = SignupForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        org = form.save()
        login(request, org.user)
        return redirect("dashboard")
    return page(request, form, "Organization sign-up", "Create account")


@org_required
def dashboard(request):
    org = request.user.organization
    events = org.events.all()
    regs = Registration.objects.filter(event__org=org)
    stats = [("Total events", events.count()),
             ("Active events", events.filter(status="published").count()),
             ("Total registrations", regs.count())]
    return render(request, "dashboard.html", {
        "stats": stats,
        "upcoming": events.filter(date__gte=date.today()).order_by("date"),
        "past": events.filter(date__lt=date.today()),
        "recent": regs.select_related("event", "ticket")[:5],
    })


# ---------- events ----------
@org_required
def event_save(request, pk=None):
    event = own_event(request, pk) if pk else None
    form = EventForm(request.POST or None, request.FILES or None, instance=event)
    if form.is_valid():
        obj = form.save(commit=False)
        obj.org = request.user.organization
        obj.save()
        messages.success(request, "Event saved.")
        return redirect("manage", obj.pk)
    return page(request, form, "Edit event" if event else "Create event")


@org_required
def manage(request, pk):
    event = own_event(request, pk)
    return render(request, "manage.html", {
        "event": event,
        "tickets": event.tickets.annotate(n=Count("registrations")),
        "sections": event.sections.all(),
        "fields": event.fields.all(),
    })


@org_required
@require_POST
def set_status(request, pk):
    event = own_event(request, pk)
    status = request.POST.get("status")
    if status in dict(Event.STATUS):
        event.status = status
        event.save(update_fields=["status"])
        messages.success(request, f"Event is now: {event.get_status_display()}.")
    return redirect("manage", pk)


@org_required
@require_POST
def event_delete(request, pk):
    own_event(request, pk).delete()
    messages.success(request, "Event deleted.")
    return redirect("dashboard")


# ---------- sections / form fields / tickets (one generic set of views) ----------
@org_required
def child_edit(request, pk, kind, obj_id=None):
    event = own_event(request, pk)
    Model, Form, title = child_model(kind)
    obj = get_object_or_404(Model, pk=obj_id, event=event) if obj_id else None
    form = Form(request.POST or None, request.FILES or None, instance=obj)
    if form.is_valid():
        item = form.save(commit=False)
        item.event = event
        if not obj and hasattr(item, "order"):
            item.order = Model.objects.filter(event=event).count()
        item.save()
        return redirect("manage", pk)
    return page(request, form, title)


@org_required
@require_POST
def child_delete(request, pk, kind, obj_id):
    event = own_event(request, pk)
    Model = child_model(kind)[0]
    get_object_or_404(Model, pk=obj_id, event=event).delete()
    return redirect("manage", pk)


@org_required
@require_POST
def child_move(request, pk, kind, obj_id, direction):
    event = own_event(request, pk)
    Model = child_model(kind)[0]
    items = list(Model.objects.filter(event=event))
    i = next((n for n, x in enumerate(items) if x.pk == obj_id), None)
    j = None if i is None else (i - 1 if direction == "up" else i + 1)
    if j is not None and 0 <= j < len(items):
        items[i], items[j] = items[j], items[i]
        for n, item in enumerate(items):
            item.order = n
        Model.objects.bulk_update(items, ["order"])
    return redirect("manage", pk)


# ---------- participants ----------
@org_required
def participants(request, pk):
    event = own_event(request, pk)
    g = request.GET
    qs = event.registrations.select_related("ticket")
    if g.get("q"):
        qs = qs.filter(Q(name__icontains=g["q"]) | Q(email__icontains=g["q"]) | Q(phone__icontains=g["q"]))
    if g.get("ticket"):
        qs = qs.filter(ticket_id=g["ticket"])
    if g.get("from"):
        qs = qs.filter(created_at__date__gte=g["from"])
    if g.get("to"):
        qs = qs.filter(created_at__date__lte=g["to"])

    if "export" in g:
        labels = [f.label for f in event.fields.all()]
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{event.slug}-participants.csv"'
        w = csv.writer(resp)
        w.writerow(["Registration ID", "Name", "Email", "Phone", "Ticket", "Registered at"] + labels)
        for r in qs:
            extra = [", ".join(v) if isinstance(v, list) else v for v in (r.data.get(l, "") for l in labels)]
            w.writerow([r.reg_id, r.name, r.email, r.phone, r.ticket.name,
                        r.created_at.strftime("%Y-%m-%d %H:%M")] + extra)
        return resp
    return render(request, "participants.html", {"event": event, "regs": qs, "tickets": event.tickets.all()})


# ---------- public pages (no login) ----------
def public_event(request, slug):
    event = get_object_or_404(Event, slug=slug, status__in=["published", "closed"])
    return landing(request, event)


@org_required
def preview(request, pk):
    return landing(request, own_event(request, pk), preview=True)


def landing(request, event, preview=False):
    form = RegistrationForm(event, request.POST or None)
    if request.method == "POST" and not preview and form.is_valid():
        reg = register(event, form)
        if reg:
            return redirect("confirmation", reg.reg_id)
        messages.error(request, "Sorry, registrations are closed or sold out.")
    return render(request, "public.html", {"event": event, "form": form, "preview": preview})


def register(event, form):
    d = form.cleaned_data
    with transaction.atomic():
        locked = Event.objects.select_for_update().get(pk=event.pk)  # re-check seats safely
        if not locked.is_open or d["ticket"].seats_left <= 0:
            return None
        extra = {}
        for f in event.fields.all():
            v = d[f"f_{f.id}"]
            extra[f.label] = v.isoformat() if hasattr(v, "isoformat") else v
        reg = Registration.objects.create(event=event, ticket=d["ticket"], name=d["name"],
                                          email=d["email"], phone=d["phone"], data=extra)
    send_mail(
        f"Registration confirmed: {event.name}",
        f"Hi {reg.name},\n\nYou are registered for {event.name} on {event.date}.\n"
        f"Ticket: {reg.ticket.name}\nRegistration ID: {reg.reg_id}\n",
        None, [reg.email], fail_silently=True)
    return reg


def confirmation(request, reg_id):
    reg = get_object_or_404(Registration, reg_id=reg_id)
    return render(request, "confirmation.html", {"reg": reg, "event": reg.event})
