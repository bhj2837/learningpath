"""
throttle용 DatabaseCache 테이블을 migrate 시 함께 만든다.

`createcachetable`을 따로 실행하지 않아도 로컬·운영 모두 `migrate` 한 번이면 된다.
(테이블이 없으면 throttle이 걸린 로그인·회원가입이 500을 낸다)
"""

from django.core.management import call_command
from django.db import migrations


def create_cache_table(apps, schema_editor):
    call_command("createcachetable", database=schema_editor.connection.alias, verbosity=0)


class Migration(migrations.Migration):
    dependencies = []

    operations = [
        migrations.RunPython(create_cache_table, migrations.RunPython.noop),
    ]
