import os
from urllib.parse import urlparse, parse_qs, unquote
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
# Secrets hamesha environment se — code mein kabhi nahi
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'dev-only-change-me')
DEBUG = os.environ.get('DJANGO_DEBUG', '0') == '1'  # production mein DEBUG off
ALLOWED_HOSTS = [h.strip() for h in os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,techagha.com').split(',') if h.strip()]
if os.environ.get('RENDER_EXTERNAL_HOSTNAME'):
    ALLOWED_HOSTS.append(os.environ['RENDER_EXTERNAL_HOSTNAME'])
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS','').split(',') if o.strip()]
if os.environ.get('RENDER_EXTERNAL_URL'):
    CSRF_TRUSTED_ORIGINS.append(os.environ['RENDER_EXTERNAL_URL'].rstrip('/'))
INSTALLED_APPS = ['django.contrib.admin','django.contrib.auth','django.contrib.contenttypes',
 'django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles','store']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware','whitenoise.middleware.WhiteNoiseMiddleware','django.contrib.sessions.middleware.SessionMiddleware',
 'django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware',
 'django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware',
 'django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[BASE_DIR/'templates'],
 'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request',
 'django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION = 'config.wsgi.application'
# PostgreSQL jab env set ho; warna local dev/test ke liye SQLite
if os.environ.get('DATABASE_URL'):
    # Neon/Supabase/Render ek hi connection string dete hain
    _u = urlparse(os.environ['DATABASE_URL'])
    _q = parse_qs(_u.query)
    DATABASES = {'default':{'ENGINE':'django.db.backends.postgresql',
     'NAME':_u.path.lstrip('/'),'USER':unquote(_u.username or ''),
     'PASSWORD':unquote(_u.password or ''),'HOST':_u.hostname or 'localhost',
     'PORT':str(_u.port or 5432),
     'OPTIONS':{'sslmode':_q.get('sslmode',['require'])[0]}}}
elif os.environ.get('POSTGRES_DB'):
    DATABASES = {'default':{'ENGINE':'django.db.backends.postgresql','NAME':os.environ['POSTGRES_DB'],
     'USER':os.environ.get('POSTGRES_USER','postgres'),'PASSWORD':os.environ.get('POSTGRES_PASSWORD',''),
     'HOST':os.environ.get('POSTGRES_HOST','localhost'),'PORT':os.environ.get('POSTGRES_PORT','5432')}}
else:
    DATABASES = {'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE_DIR/'db.sqlite3'}}
AUTH_PASSWORD_VALIDATORS = [{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'}]
LANGUAGE_CODE='en-us'; TIME_ZONE='Asia/Karachi'; USE_I18N=True; USE_TZ=True
STATIC_URL='/static/'; STATIC_ROOT=BASE_DIR/'staticfiles'
STORAGES={'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},'staticfiles':{'BACKEND':'whitenoise.storage.CompressedStaticFilesStorage'}}
MEDIA_URL='media/'; MEDIA_ROOT=BASE_DIR/'media'
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
LOGIN_URL='/login/'
SESSION_COOKIE_HTTPONLY=True; CSRF_COOKIE_HTTPONLY=False
if not DEBUG:
    SESSION_COOKIE_SECURE=True; CSRF_COOKIE_SECURE=True
    SECURE_SSL_REDIRECT=os.environ.get('DJANGO_SSL_REDIRECT','0')=='1'
    SECURE_HSTS_SECONDS=31536000
DATA_UPLOAD_MAX_MEMORY_SIZE=5*1024*1024
