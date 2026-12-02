from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import usuarios.models


class Migration(migrations.Migration):
    dependencies = [
        ('usuarios', '0009_foto_cliente_notificacion_chat'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='notificacion',
            name='tipo',
            field=models.CharField(max_length=24, choices=[
                ('nueva_solicitud', 'Nueva solicitud'),
                ('solicitud_aceptada', 'Solicitud aceptada'),
                ('solicitud_rechazada', 'Solicitud rechazada'),
                ('solicitud_completada', 'Solicitud completada'),
                ('solicitud_cancelada', 'Solicitud cancelada'),
                ('nueva_resena', 'Nueva reseña'),
                ('contrato_generado', 'Contrato generado'),
                ('mensaje_nuevo', 'Mensaje nuevo'),
                ('recordatorio_servicio', 'Recordatorio de servicio'),
                ('reporte_gestionado', 'Reporte gestionado'),
                ('disputa_resuelta', 'Disputa resuelta'),
                ('caso_actualizado', 'Caso actualizado'),
            ]),
        ),
        migrations.CreateModel(
            name='CasoSolicitud',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('tipo', models.CharField(choices=[('reporte', 'Reporte'), ('disputa', 'Disputa')], max_length=10)),
                ('motivo', models.CharField(max_length=120)),
                ('descripcion', models.TextField(max_length=3000)),
                ('evidencia', models.ImageField(blank=True, null=True, upload_to='casos/', validators=[usuarios.models.VALIDAR_FOTO])),
                ('estado', models.CharField(choices=[('abierto', 'Abierto'), ('en_revision', 'En revisión'), ('resuelto', 'Resuelto'), ('rechazado', 'Rechazado')], default='abierto', max_length=12)),
                ('resolucion', models.TextField(blank=True, max_length=2000)),
                ('creado', models.DateTimeField(auto_now_add=True)),
                ('actualizado', models.DateTimeField(auto_now=True)),
                ('creado_por', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='casos_reportados', to=settings.AUTH_USER_MODEL)),
                ('gestionado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='casos_gestionados', to=settings.AUTH_USER_MODEL)),
                ('solicitud', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='casos', to='usuarios.solicitudservicio')),
            ],
            options={'ordering': ['-actualizado', '-id']},
        ),
        migrations.CreateModel(
            name='HistorialCasoSolicitud',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('estado_anterior', models.CharField(blank=True, max_length=12)),
                ('estado_nuevo', models.CharField(max_length=12)),
                ('nota', models.CharField(blank=True, max_length=500)),
                ('creado', models.DateTimeField(auto_now_add=True)),
                ('actor', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='historial_casos', to=settings.AUTH_USER_MODEL)),
                ('caso', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='historial', to='usuarios.casosolicitud')),
            ],
            options={'ordering': ['creado', 'id']},
        ),
    ]
