from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_remove_follow_unique_account_follow_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="language",
            field=models.CharField(
                choices=[
                    ("ru", "Русский"),
                    ("en", "English"),
                    ("tg", "Тоҷикӣ"),
                    ("fa", "فارسی"),
                ],
                default="ru",
                max_length=2,
                verbose_name="Язык интерфейса",
            ),
        ),
    ]
