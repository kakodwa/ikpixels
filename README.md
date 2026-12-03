# IKPixels Investment — Full Django Website (Real ImageField Models + Official Logo)

Complete **Django** web application for **IKPixels Investment** (Mangochi, Malawi), integrated with your official uploaded logo (`static/img/ikpixels-logo.png`) and real Django `ImageField` uploads (`media/projects/`) for portfolio projects.

## Key Features
- **Real Django `Project` Model (`core/models.py`):** Uses `models.ImageField(upload_to="projects/")` so you can upload real project screenshots directly from `/admin/`, with automatic fallback to static SVG placeholders (`default_placeholder`) until an image is uploaded.
- **Official Uploaded Logo (`static/img/ikpixels-logo.png`):** Integrated into the navbar, footer, browser favicon (`static/img/favicon.png`), and printable corporate profile.
- **Dynamic Homepage & Portfolio:** Both the homepage (`Featured Software & Digital Platforms`, limited to 4) and `/projects/` pull directly from the `Project` database table.
- **Contact & WhatsApp:** Phone `0993 344 416`, Floating WhatsApp `0882 935 706`, Email `ikpixels.py@gmail.com`, Location `Mangochi, Malawi`.

## Quick Setup & Run
> **Important:** Because `Project` now uses a real `ImageField` (`image` + `default_placeholder`), delete any old `db.sqlite3` file from earlier versions before running `migrate`:

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Log into `http://127.0.0.1:8000/admin/core/project/` to upload your real project screenshots (`image` field), reorder projects, or toggle `is_featured`.

## Tool & Technology Image Placeholders (`static/img/`)
Replace these `160x160px` icon placeholders in `static/img/` with your own PNG/SVG tool logos (used on the Homepage and `/technologies/`):
- `static/img/tool-python-django.svg` — Python & Django
- `static/img/tool-html-css-js.svg` — HTML5, CSS3 & JavaScript
- `static/img/tool-flutter-dart.svg` — Flutter & Dart
- `static/img/tool-postgres-mysql.svg` — PostgreSQL & MySQL
- `static/img/tool-rest-payments.svg` — REST API & Payment Gateways
- `static/img/tool-design-canva.svg` — Adobe Photoshop & Canva
