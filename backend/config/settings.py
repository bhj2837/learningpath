"""
Django settings for config project.

환경변수는 저장소 루트의 .env 파일에서 읽습니다(.env.example 참고).
⚠️ 설정값(특히 API 키)을 print()로 출력하지 마세요. 배포 로그에 남습니다.
"""

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# 저장소 루트(.env) → backend/.env 순으로 탐색. 이미 설정된 환경변수는 덮어쓰지 않음
for _candidate in (BASE_DIR.parent / ".env", BASE_DIR / ".env"):
    if _candidate.exists():
        load_dotenv(_candidate, override=False)


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _env_list(name: str, default: str) -> list:
    return [v.strip() for v in os.getenv(name, default).split(",") if v.strip()]


DEBUG = _env_bool("DJANGO_DEBUG", False)

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "django-insecure-dev-only-key-do-not-use-in-production"
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY 환경변수가 필요합니다. "
            "생성: python -c \"from django.core.management.utils import "
            'get_random_secret_key as k; print(k())"'
        )

ALLOWED_HOSTS = _env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
# low | medium | high — 로드맵 초안은 깊은 추론보다 형식 준수가 중요해 low로 비용을 아낀다
ANTHROPIC_EFFORT = os.getenv("ANTHROPIC_EFFORT", "low")

# 로그인 토큰 유효 기간(일). 지나면 다시 로그인해야 한다.
TOKEN_TTL_DAYS = int(os.getenv("TOKEN_TTL_DAYS", "14"))

# 사용자 1명이 하루에 생성할 수 있는 로드맵 수 (AI 비용 상한)
ROADMAP_DAILY_LIMIT = int(os.getenv("ROADMAP_DAILY_LIMIT", "5"))
# 로컬 데모·E2E 전용: Claude 대신 고정된 가짜 응답을 쓴다 (roadmaps/fake_ai.py)
ROADMAP_FAKE_AI = _env_bool("ROADMAP_FAKE_AI", False)
if ROADMAP_FAKE_AI and not DEBUG:
    raise ImproperlyConfigured("ROADMAP_FAKE_AI는 DJANGO_DEBUG=True일 때만 쓸 수 있습니다.")
# True면 백그라운드 스레드 대신 요청 안에서 바로 생성한다 (테스트용)
ROADMAP_GENERATION_INLINE = _env_bool("ROADMAP_GENERATION_INLINE", False)


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'corsheaders',
    'roadmaps',
    'users',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database

DATABASE_URL = os.getenv('DATABASE_URL')
if DATABASE_URL:
    DATABASES = {'default': dj_database_url.config(default=DATABASE_URL, conn_max_age=600)}
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization

LANGUAGE_CODE = 'ko-kr'

TIME_ZONE = 'Asia/Seoul'

USE_I18N = True

USE_TZ = True


# Static files

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# ⚠️ STATICFILES_STORAGE는 Django 5.1에서 제거되어 5.2에서는 조용히 무시된다. STORAGES를 쓸 것.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': (
            # 테스트·로컬에서는 collectstatic 없이도 동작하도록 Manifest를 쓰지 않는다
            'django.contrib.staticfiles.storage.StaticFilesStorage'
            if DEBUG
            else 'whitenoise.storage.CompressedManifestStaticFilesStorage'
        ),
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# throttle 카운터를 gunicorn worker 간에 공유하려면 프로세스 밖 캐시가 필요하다.
# (기본 LocMemCache는 worker마다 따로 세서 한도가 worker 수만큼 늘어나고 재시작 시 초기화된다)
# 테이블은 users/migrations/0001_create_cache_table.py 가 migrate 시 만든다.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'django_cache',
    }
}


REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'users.authentication.ExpiringTokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.ScopedRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        # AI 호출은 건당 비용이 발생하므로 별도로 강하게 제한
        'roadmap_generate': os.getenv('THROTTLE_GENERATE', '10/hour'),
        'auth': os.getenv('THROTTLE_AUTH', '20/hour'),
    },
    # 프론트(lib/api.js)는 배열과 {results: [...]} 양쪽을 모두 처리한다.
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}


# CORS / CSRF

CORS_ALLOWED_ORIGINS = _env_list(
    'CORS_ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000'
)
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = _env_list('CSRF_TRUSTED_ORIGINS', 'http://localhost:3000')


# 운영 환경 보안 설정 (DEBUG=False일 때만 적용)

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = _env_bool('SECURE_SSL_REDIRECT', True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'


LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {'format': '[{levelname}] {asctime} {name}: {message}', 'style': '{'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'simple'},
    },
    'root': {'handlers': ['console'], 'level': 'INFO'},
    'loggers': {
        'roadmaps': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
    },
}
