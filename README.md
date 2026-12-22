# TechAgha Shopify Theme Manager (Django + PostgreSQL)

Custom Shopify Online Store 2.0 theme ke content ko manage karne ka dynamic system.
Store owner apne products, collections, variants, sections, blocks, menus, theme
settings, pages aur blog posts manage karta hai. Customer sirf apna cart aur
apne reviews dekhta hai. Har list/total database se ginna jata hai.

## Modules
Products, Collections, Variants, Cart (+items), Sections, Blocks, Menus
(+items), Theme Settings, Pages, Blog Posts, Reviews, Contact Messages.
Har module: model (foreign keys, constraints, indexes), migration, JSON API
(Create, list with search/filter/sort/pagination, detail, Update, Delete),
server-side validation, role permission checks, AJAX screen (page reload nahi).

## Local chalana (beginner steps)
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
DJANGO_DEBUG=1 .venv/bin/python manage.py runserver
```
Browser: http://127.0.0.1:8000/
Demo logins: `demo_owner / DemoOwner@123`, `demo_customer / DemoCustomer@123`
Admin panel: http://127.0.0.1:8000/admin/ (pehle `createsuperuser` chalao)

Bina PostgreSQL env ke local SQLite chalta hai. PostgreSQL ke liye:
```bash
export POSTGRES_DB=shopify_theme POSTGRES_USER=postgres POSTGRES_PASSWORD=... POSTGRES_HOST=localhost
.venv/bin/python manage.py migrate
```

## Tests
```bash
.venv/bin/python manage.py test store
```
Har module ka CRUD, data isolation (doosra owner/customer nahi dekh sakta),
cart total = saved data, validation, login rate limit — sab covered.

## Security
Django password hashing, CSRF protection, login rate limit (5 tries / 5 min),
output escaping (frontend `esc()` + Django autoescape), image upload check
(type + 3MB), secrets environment variables mein, production mein DEBUG off,
secure cookies + HSTS jab DEBUG off ho.

## Go-live (Gunicorn + Nginx + HTTPS + backups)
1. Server par PostgreSQL banao: `createdb shopify_theme`
2. Env set karo: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=techagha.com`,
   `POSTGRES_DB/USER/PASSWORD/HOST`, `DJANGO_SSL_REDIRECT=1`
3. `pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic`
4. Gunicorn (systemd service): `gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3`
5. Nginx reverse proxy `127.0.0.1:8000` par, `/static/` aur `/media/` files serve karo.
6. HTTPS: `certbot --nginx -d techagha.com`
7. Daily backup (cron): `pg_dump shopify_theme > /backups/db-$(date +%F).sql`
   aur purane backups 14 din baad delete.
