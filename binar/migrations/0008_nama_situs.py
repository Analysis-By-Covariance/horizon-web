from django.db import migrations


def isi(apps, schema_editor):
    situs = apps.get_model("sites", "Site").objects
    data = {"domain": "binar-id.vercel.app", "name": "BINAR"}
    if not situs.filter(domain="example.com").update(**data) and not situs.exists():
        situs.create(**data)


class Migration(migrations.Migration):

    dependencies = [
        ("binar", "0007_rekomendasi"),
        ("sites", "0002_alter_domain_unique"),
    ]

    operations = [
        migrations.RunPython(isi, migrations.RunPython.noop),
    ]
