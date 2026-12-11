# EventHub – Event Management & Registration Platform

Organizations sign up, create events, build a public landing page, design a registration form,
set free ticket categories, publish a public link and manage participants.

## Tech stack (and why)
- **Django 5** – batteries included: auth with hashed passwords, ORM, forms with server-side validation, CSRF, admin panel.
- **SQLite** – zero-setup for a take-home; the ORM lets you switch to PostgreSQL by changing `DATABASES`.
- **Bootstrap 5 (CDN)** – responsive UI without custom CSS.

## Setup
```bash
python -m venv venv
venv\Scripts\activate            # Windows   (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # Mac/Linux: cp .env.example .env
python manage.py makemigrations events
python manage.py migrate
python manage.py createsuperuser # platform admin -> /admin/
python manage.py runserver
```
Open http://127.0.0.1:8000 . Confirmation emails print in the terminal (console backend);
set SMTP values in `.env` for real mail (Mailtrap sandbox is fine).

## Test credentials
Sign up through `/signup/` (any email + password). Admin: the superuser you created at `/admin/`.
- Email: demoexample@gmail.com
- Password: Demo@123
Admin panel (bonus, `/admin/`): create your own admin with `python manage.py createsuperuser`.

## Flow
```mermaid
flowchart TD
  A[Org signs up / logs in] --> B[Dashboard]
  B --> C[Create event]
  C --> D[Add ticket categories]
  C --> E[Build landing page sections]
  C --> F[Build registration form fields]
  D & E & F --> G[Preview page]
  G --> H{Publish?}
  H -- Yes --> I[Public link /event/slug/]
  I --> J[Visitor fills form + picks ticket]
  J --> K{Seats left and dates OK?}
  K -- No --> L[Registration closed message]
  K -- Yes --> M[Save registration + unique ID]
  M --> N[Confirmation page + email]
  M --> O[Org views participants, search, filter, CSV]
```

## Database schema
```mermaid
erDiagram
  USER ||--|| ORGANIZATION : has
  ORGANIZATION ||--o{ EVENT : creates
  EVENT ||--o{ SECTION : has
  EVENT ||--o{ FORMFIELD : has
  EVENT ||--o{ TICKETCATEGORY : has
  EVENT ||--o{ REGISTRATION : receives
  TICKETCATEGORY ||--o{ REGISTRATION : chosen_in
```

## Features completed
Modules 1-9 (auth, dashboard, event CRUD with banner/logo, landing-page sections with up/down reorder,
colour + font customisation, preview, dynamic form builder with 9 field types, ticket categories & capacity,
registration window, publish/unpublish/close, public readable URL, registrations with unique ID, confirmation page + email,
per-event stats, participant search/filter/CSV export, delete event). Bonus: admin panel via Django admin.

## Skipped / known issues
QR tickets, drag-and-drop, extra templates, charts, file-upload fields, automated tests, custom min/max validation rules.

## Assumptions
- Name, email and phone are always collected (needed for search); other fields are fully dynamic.
- Custom answers are stored as JSON keyed by field label.
- One landing-page template; "Edit details & style" holds colours and fonts.
- Deactivate an organization via Admin -> Users -> uncheck *Active*.
