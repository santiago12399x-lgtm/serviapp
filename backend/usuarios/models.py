from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from .estados import EstadoSolicitud


VALIDAR_FOTO = FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'webp'])


class UsuarioManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('El correo es obligatorio')

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        return self.create_user(email, password, **extra_fields)


class Usuario(AbstractUser):

    username = None

    email = models.EmailField(unique=True)

    telefono = models.CharField(max_length=15, blank=True)

    foto_perfil = models.ImageField(upload_to='usuarios/', blank=True, null=True, validators=[VALIDAR_FOTO])

    es_trabajador = models.BooleanField(default=False)

    USERNAME_FIELD = 'email'

    REQUIRED_FIELDS = ['first_name', 'last_name']

    objects = UsuarioManager()


class PerfilProfesional(models.Model):
    CATEGORIAS = [
        ('hogar', 'Hogar'),
        ('limpieza', 'Limpieza'),
        ('tecnologia', 'Tecnología'),
        ('belleza', 'Belleza'),
        ('automovil', 'Automóvil'),
        ('educacion', 'Educación'),
        ('otros', 'Otros'),
    ]

    usuario = models.OneToOneField(
        Usuario,
        on_delete=models.CASCADE,
        related_name='perfil_profesional',
    )
    categoria = models.CharField(max_length=20, choices=CATEGORIAS)
    oficio = models.CharField(max_length=100)
    servicios = models.TextField(help_text='Describe los servicios que ofreces.')
    descripcion = models.TextField()
    experiencia_anios = models.PositiveSmallIntegerField(default=0)
    ubicacion = models.CharField(max_length=120)
    latitud = models.DecimalField(max_digits=8, decimal_places=5, null=True, blank=True)
    longitud = models.DecimalField(max_digits=8, decimal_places=5, null=True, blank=True)
    disponibilidad = models.CharField(max_length=180)
    tarifa_desde = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    telefono_publico = models.BooleanField(
        default=False,
        help_text='Permite mostrar al público el teléfono de la cuenta.',
    )
    foto_perfil = models.ImageField(
        upload_to='perfiles/',
        blank=True,
        null=True,
        validators=[VALIDAR_FOTO],
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['usuario__first_name', 'usuario__last_name', 'id']

    def __str__(self):
        return f'{self.oficio} - {self.usuario.email}'


class OficioSecundario(models.Model):
    perfil = models.ForeignKey(PerfilProfesional, on_delete=models.CASCADE, related_name='oficios_secundarios')
    categoria = models.CharField(max_length=20, choices=PerfilProfesional.CATEGORIAS)
    oficio = models.CharField(max_length=100)
    servicios = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.oficio} - {self.perfil.usuario.email}'


class TrabajoProfesional(models.Model):
    perfil = models.ForeignKey(
        PerfilProfesional,
        on_delete=models.CASCADE,
        related_name='trabajos',
    )
    titulo = models.CharField(max_length=100)
    descripcion = models.CharField(max_length=400, blank=True)
    foto = models.ImageField(upload_to='trabajos/', validators=[VALIDAR_FOTO])
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado', '-id']

    def __str__(self):
        return f'{self.titulo} - {self.perfil.oficio}'


class SolicitudServicio(models.Model):
    Estado = EstadoSolicitud

    cliente = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='solicitudes_enviadas',
    )
    profesional = models.ForeignKey(
        PerfilProfesional,
        on_delete=models.CASCADE,
        related_name='solicitudes_recibidas',
    )
    servicio = models.CharField(max_length=120)
    descripcion = models.TextField(max_length=2000)
    ubicacion = models.CharField(max_length=180)
    fecha_solicitada = models.DateTimeField()
    estado = models.CharField(
        max_length=12,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-creado', '-id']

    def __str__(self):
        return f'{self.servicio} ({self.get_estado_display()})'


class CasoSolicitud(models.Model):
    class Tipo(models.TextChoices):
        REPORTE = 'reporte', 'Reporte'
        DISPUTA = 'disputa', 'Disputa'

    class Estado(models.TextChoices):
        ABIERTO = 'abierto', 'Abierto'
        EN_REVISION = 'en_revision', 'En revisión'
        RESUELTO = 'resuelto', 'Resuelto'
        RECHAZADO = 'rechazado', 'Rechazado'

    solicitud = models.ForeignKey(SolicitudServicio, on_delete=models.CASCADE, related_name='casos')
    creado_por = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='casos_reportados')
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    motivo = models.CharField(max_length=120)
    descripcion = models.TextField(max_length=3000)
    evidencia = models.ImageField(upload_to='casos/', blank=True, null=True, validators=[VALIDAR_FOTO])
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.ABIERTO)
    resolucion = models.TextField(max_length=2000, blank=True)
    gestionado_por = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True, blank=True, related_name='casos_gestionados')
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-actualizado', '-id']


class HistorialCasoSolicitud(models.Model):
    caso = models.ForeignKey(CasoSolicitud, on_delete=models.CASCADE, related_name='historial')
    actor = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True, related_name='historial_casos')
    estado_anterior = models.CharField(max_length=12, blank=True)
    estado_nuevo = models.CharField(max_length=12)
    nota = models.CharField(max_length=500, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['creado', 'id']


class Conversacion(models.Model):
    cliente = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='conversaciones_cliente')
    profesional = models.ForeignKey(PerfilProfesional, on_delete=models.CASCADE, related_name='conversaciones')
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-actualizada', '-id']
        constraints = [models.UniqueConstraint(fields=['cliente', 'profesional'], name='conversacion_cliente_profesional_unica')]


class MensajeChat(models.Model):
    conversacion = models.ForeignKey(Conversacion, on_delete=models.CASCADE, related_name='mensajes')
    remitente = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='mensajes_chat')
    contenido = models.CharField(max_length=2000)
    leido = models.BooleanField(default=False)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['creado', 'id']


class Resena(models.Model):
    solicitud = models.OneToOneField(
        SolicitudServicio,
        on_delete=models.CASCADE,
        related_name='resena',
    )
    calificacion = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comentario = models.TextField(max_length=1000, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado', '-id']

    def __str__(self):
        return f'{self.calificacion}/5 - {self.solicitud.servicio}'


class ValoracionProfesional(models.Model):
    cliente = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='valoraciones_profesionales')
    profesional = models.ForeignKey(PerfilProfesional, on_delete=models.CASCADE, related_name='valoraciones')
    calificacion = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comentario = models.TextField(max_length=1000, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado', '-id']
        constraints = [
            models.UniqueConstraint(fields=['cliente', 'profesional'], name='valoracion_cliente_profesional_unica'),
        ]

    def __str__(self):
        return f'{self.calificacion}/5 - {self.profesional.oficio}'


class Notificacion(models.Model):
    class Tipo(models.TextChoices):
        NUEVA_SOLICITUD = 'nueva_solicitud', 'Nueva solicitud'
        SOLICITUD_ACEPTADA = 'solicitud_aceptada', 'Solicitud aceptada'
        SOLICITUD_RECHAZADA = 'solicitud_rechazada', 'Solicitud rechazada'
        SOLICITUD_COMPLETADA = 'solicitud_completada', 'Solicitud completada'
        SOLICITUD_CANCELADA = 'solicitud_cancelada', 'Solicitud cancelada'
        NUEVA_RESENA = 'nueva_resena', 'Nueva reseña'
        CONTRATO_GENERADO = 'contrato_generado', 'Contrato generado'
        MENSAJE_NUEVO = 'mensaje_nuevo', 'Mensaje nuevo'
        RECORDATORIO_SERVICIO = 'recordatorio_servicio', 'Recordatorio de servicio'
        REPORTE_GESTIONADO = 'reporte_gestionado', 'Reporte gestionado'
        DISPUTA_RESUELTA = 'disputa_resuelta', 'Disputa resuelta'
        CASO_ACTUALIZADO = 'caso_actualizado', 'Caso actualizado'

    class Destino(models.TextChoices):
        SOLICITUDES = 'solicitudes', 'Solicitudes'
        CHAT = 'chat', 'Chat'

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='notificaciones',
    )
    solicitud = models.ForeignKey(
        SolicitudServicio,
        on_delete=models.SET_NULL,
        related_name='notificaciones',
        blank=True,
        null=True,
    )
    conversacion = models.ForeignKey(
        Conversacion,
        on_delete=models.SET_NULL,
        related_name='notificaciones',
        blank=True,
        null=True,
    )
    titulo = models.CharField(max_length=120, default='Notificación')
    tipo = models.CharField(max_length=24, choices=Tipo.choices)
    mensaje = models.CharField(max_length=240)
    destino = models.CharField(max_length=32, choices=Destino.choices, default=Destino.SOLICITUDES)
    leida = models.BooleanField(default=False)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado', '-id']

    def __str__(self):
        return f'{self.usuario.email}: {self.titulo}'


class PreferenciaNotificacion(models.Model):
    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='preferencias_notificacion',
    )
    tipo = models.CharField(max_length=24, choices=Notificacion.Tipo.choices)
    activada = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'tipo'],
                name='notificacion_preferencia_usuario_tipo_unica',
            ),
        ]

    def __str__(self):
        return f'{self.usuario.email}: {self.tipo} ({self.activada})'


class PuntuacionArcade(models.Model):
    class Modo(models.TextChoices):
        NORMAL = 'normal', 'Turno normal'
        DIARIO = 'diario', 'Reto diario'

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name='puntuaciones_arcade',
    )
    puntuacion = models.PositiveIntegerField()
    servicios_completados = models.PositiveSmallIntegerField()
    duracion_segundos = models.PositiveSmallIntegerField()
    modo = models.CharField(max_length=8, choices=Modo.choices, default=Modo.NORMAL)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-puntuacion', 'creado']
        indexes = [
            models.Index(fields=['modo', '-creado'], name='arcade_modo_fecha_idx'),
            models.Index(fields=['usuario', 'modo', '-puntuacion'], name='arcade_usuario_modo_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(puntuacion__lte=100000),
                name='arcade_puntuacion_max_100k',
            ),
            models.CheckConstraint(
                condition=models.Q(servicios_completados__lte=50),
                name='arcade_servicios_max_50',
            ),
            models.CheckConstraint(
                condition=models.Q(duracion_segundos__gte=1, duracion_segundos__lte=180),
                name='arcade_duracion_1_a_180',
            ),
        ]

    def __str__(self):
        return f'{self.usuario_id}: {self.puntuacion} puntos ({self.modo})'
