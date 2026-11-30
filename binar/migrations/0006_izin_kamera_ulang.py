from django.db import migrations


def minta_ulang(apps, schema_editor):
    apps.get_model("binar", "Murid").objects.filter(izin_kamera=True).update(izin_kamera=False)


class Migration(migrations.Migration):

    dependencies = [
        ("binar", "0005_alter_hasilaspek_aspek"),
    ]

    operations = [
        migrations.RunPython(minta_ulang, migrations.RunPython.noop),
    ]
