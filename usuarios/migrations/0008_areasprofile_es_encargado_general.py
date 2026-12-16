from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("usuarios", "0007_add_areasprofile_whatsapp"),
    ]

    operations = [
        migrations.AddField(
            model_name="areasprofile",
            name="es_encargado_general",
            field=models.BooleanField(
                default=False,
                help_text="Recibe el resumen del area, pero no es el encargado del area: las notificaciones de evidencia siguen mostrando y avisando al encargado del area.",
                verbose_name="Encargado general",
            ),
        ),
    ]
