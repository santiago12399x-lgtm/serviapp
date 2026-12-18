from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('usuarios', '0011_valoracion_profesional'),
    ]

    operations = [
        migrations.CreateModel(
            name='OficioSecundario',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('categoria', models.CharField(choices=[('hogar', 'Hogar'), ('limpieza', 'Limpieza'), ('tecnologia', 'Tecnología'), ('belleza', 'Belleza'), ('automovil', 'Automóvil'), ('educacion', 'Educación'), ('otros', 'Otros')], max_length=20)),
                ('oficio', models.CharField(max_length=100)),
                ('servicios', models.CharField(blank=True, max_length=300)),
                ('perfil', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='oficios_secundarios', to='usuarios.perfilprofesional')),
            ],
            options={'ordering': ['id']},
        ),
    ]
