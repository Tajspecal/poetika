from supabase import Client, create_client
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def get_supabase_client() -> Client:
    if not settings.SUPABASE_URL or not settings.SUPABASE_PUBLISHABLE_KEY:
        raise ImproperlyConfigured(
            "Set NEXT_PUBLIC_SUPABASE_URL and "
            "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY to use Supabase."
        )

    return create_client(
        settings.SUPABASE_URL,
        settings.SUPABASE_PUBLISHABLE_KEY,
    )
