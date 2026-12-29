from types import SimpleNamespace

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.utils.crypto import salted_hmac

from config.supabase import (
    get_supabase_admin_client,
    select_rows,
    update_rows,
)


class SupabaseUser:
    is_authenticated = True
    is_anonymous = False

    def __init__(self, row):
        self.pk = int(row["id"])
        self.id = self.pk
        self.username = row["username"]
        self.first_name = row.get("first_name", "")
        self.last_name = row.get("last_name", "")
        self.email = row.get("email", "")
        self.password = row["password"]
        self.is_active = row.get("is_active", True)
        self.is_staff = row.get("is_staff", False)
        self.is_superuser = row.get("is_superuser", False)
        self._meta = SimpleNamespace(
            pk=SimpleNamespace(value_to_string=lambda user: str(user.pk))
        )

    def get_username(self):
        return self.username

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name

    def get_session_auth_hash(self):
        return salted_hmac(
            "django.contrib.auth.models.AbstractBaseUser.get_session_auth_hash",
            self.password,
            secret=settings.SECRET_KEY,
            algorithm="sha256",
        ).hexdigest()

    def check_password(self, raw_password):
        def update_password(password):
            self.password = make_password(password)
            update_rows(
                get_supabase_admin_client()
                .table("auth_user")
                .update({"password": self.password})
                .eq("id", self.pk)
                .select("id")
            )

        return check_password(raw_password, self.password, update_password)

    def has_perm(self, perm, obj=None):
        return self.is_active and self.is_superuser

    def has_module_perms(self, app_label):
        return self.is_active and self.is_superuser


class SupabaseAuthBackend:
    @staticmethod
    def _user_from_rows(rows):
        if len(rows) != 1 or not rows[0].get("is_active", True):
            return None
        return SupabaseUser(rows[0])

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = username or kwargs.get("email")
        if not identifier or password is None:
            return None

        client = get_supabase_admin_client()
        if "@" in identifier:
            rows = select_rows(
                client.table("auth_user")
                .select(
                    "id,password,username,first_name,last_name,email,is_active,"
                    "is_staff,is_superuser"
                )
                .ilike("email", identifier)
                .limit(2)
            )
            rows = [
                row for row in rows
                if row.get("email", "").casefold() == identifier.casefold()
            ]
        else:
            rows = select_rows(
                client.table("auth_user")
                .select(
                    "id,password,username,first_name,last_name,email,is_active,"
                    "is_staff,is_superuser"
                )
                .eq("username", identifier)
                .limit(2)
            )

        user = self._user_from_rows(rows)
        if user is not None and user.check_password(password):
            return user
        return None

    def get_user(self, user_id):
        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            return None

        rows = select_rows(
            get_supabase_admin_client()
            .table("auth_user")
            .select(
                "id,password,username,first_name,last_name,email,is_active,"
                "is_staff,is_superuser"
            )
            .eq("id", user_id)
            .limit(1)
        )
        return self._user_from_rows(rows)
