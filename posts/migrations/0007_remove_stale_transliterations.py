from django.db import migrations


def remove_stale_transliterations(apps, schema_editor):
    table_name = "posts_post"
    with schema_editor.connection.cursor() as cursor:
        columns = schema_editor.connection.introspection.get_table_description(
            cursor,
            table_name,
        )
    if any(column.name == "transliterations" for column in columns):
        schema_editor.execute(
            f"ALTER TABLE {schema_editor.quote_name(table_name)} "
            f"DROP COLUMN {schema_editor.quote_name('transliterations')}"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("posts", "0006_alter_post_created_at_alter_post_post_type"),
    ]

    operations = [
        migrations.RunPython(remove_stale_transliterations),
    ]