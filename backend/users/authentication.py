"""
만료 시간이 있는 토큰 인증.

DRF 기본 Token은 영구 유효해서, 브라우저 localStorage에서 한 번 유출되면
로그아웃하기 전까지 계속 쓸 수 있다. 발급 후 TOKEN_TTL이 지나면 폐기한다.
"""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import exceptions
from rest_framework.authentication import TokenAuthentication


def token_ttl() -> timedelta:
    return timedelta(days=settings.TOKEN_TTL_DAYS)


def is_token_expired(token) -> bool:
    return token.created < timezone.now() - token_ttl()


class ExpiringTokenAuthentication(TokenAuthentication):
    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if is_token_expired(token):
            token.delete()
            raise exceptions.AuthenticationFailed("로그인이 만료되었습니다. 다시 로그인해주세요.")
        return user, token
