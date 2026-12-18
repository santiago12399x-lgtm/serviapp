import json

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone
from .models import (
    Notificacion,
    Conversacion,
    CasoSolicitud,
    MensajeChat,
    PuntuacionArcade,
    PerfilProfesional,
    OficioSecundario,
    Resena,
    SolicitudServicio,
    TrabajoProfesional,
    Usuario,
    ValoracionProfesional,
)


class PuntuacionArcadeSerializer(serializers.ModelSerializer):
    puntuacion = serializers.IntegerField(min_value=0, max_value=100000)
    servicios_completados = serializers.IntegerField(min_value=0, max_value=50)
    duracion_segundos = serializers.IntegerField(min_value=1, max_value=180)

    class Meta:
        model = PuntuacionArcade
        fields = ['puntuacion', 'servicios_completados', 'duracion_segundos', 'modo']

    def validate(self, attrs):
        puntaje_maximo_razonable = min(
            25000,
            attrs['duracion_segundos'] * 130,
            attrs['servicios_completados'] * 1200,
        )
        if attrs['puntuacion'] > puntaje_maximo_razonable:
            raise serializers.ValidationError({
                'puntuacion': 'El puntaje supera el máximo razonable para la duración y los servicios reportados.'
            })
        return attrs


class RegistroUsuarioSerializer(serializers.ModelSerializer):

    password = serializers.CharField(write_only=True)

    class Meta:
        model = Usuario
        fields = [
            'id',
            'email',
            'password',
            'first_name',
            'last_name',
            'telefono',
            'es_trabajador'
        ]

    def create(self, validated_data):
        return Usuario.objects.create_user(**validated_data)


class UsuarioSerializer(serializers.ModelSerializer):
    foto_perfil = serializers.ImageField(required=False, allow_null=True)

    class Meta:
        model = Usuario
        fields = ['id', 'email', 'first_name', 'last_name', 'telefono', 'es_trabajador', 'foto_perfil', 'is_staff', 'is_active']
        read_only_fields = ['id', 'email', 'es_trabajador', 'is_staff', 'is_active']

    def validate_foto_perfil(self, value):
        if value and value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('La foto no puede superar 5 MB.')
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        url = data.get('foto_perfil')
        request = self.context.get('request')
        if url and request:
            data['foto_perfil'] = request.build_absolute_uri(url)
        return data

    def validate_foto_perfil(self, value):
        if value and value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('La foto no puede superar 5 MB.')
        return value


class LoginTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data['usuario'] = UsuarioSerializer(self.user).data
        return data


class OficioSecundarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = OficioSecundario
        fields = ['id', 'categoria', 'oficio', 'servicios']
        read_only_fields = ['id']


class PerfilProfesionalSerializer(serializers.ModelSerializer):
    oficios_secundarios = OficioSecundarioSerializer(many=True, required=False)
    tarifa_desde = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )
    latitud = serializers.DecimalField(
        max_digits=8,
        decimal_places=5,
        min_value=-90,
        max_value=90,
        required=False,
        allow_null=True,
    )
    longitud = serializers.DecimalField(
        max_digits=8,
        decimal_places=5,
        min_value=-180,
        max_value=180,
        required=False,
        allow_null=True,
    )

    class Meta:
        model = PerfilProfesional
        fields = [
            'id',
            'categoria',
            'oficio',
            'oficios_secundarios',
            'servicios',
            'oficios_secundarios',
            'descripcion',
            'experiencia_anios',
            'ubicacion',
            'latitud',
            'longitud',
            'disponibilidad',
            'tarifa_desde',
            'telefono_publico',
            'foto_perfil',
            'creado',
            'actualizado',
        ]
        read_only_fields = ['id', 'creado', 'actualizado']

    def to_internal_value(self, data):
        data = data.copy()
        secundarios = data.get('oficios_secundarios')
        if isinstance(secundarios, str):
            try:
                data['oficios_secundarios'] = json.loads(secundarios or '[]')
            except (TypeError, ValueError):
                raise serializers.ValidationError({'oficios_secundarios': 'La lista de oficios secundarios no tiene un formato válido.'})
        # The profile form submits blank hidden inputs when the user removes
        # their map location. Normalize them to null before DecimalField parses.
        data = data.copy()
        for campo in ('latitud', 'longitud'):
            if data.get(campo) == '':
                data[campo] = None
        return super().to_internal_value(data)

    def validate_oficios_secundarios(self, value):
        if len(value) > 3:
            raise serializers.ValidationError('Puedes agregar máximo 3 oficios secundarios.')
        vistos = set()
        for item in value:
            clave = (item['categoria'], item['oficio'].strip().casefold())
            if clave in vistos:
                raise serializers.ValidationError('No repitas el mismo oficio secundario.')
            vistos.add(clave)
        return value

    def create(self, validated_data):
        secundarios = validated_data.pop('oficios_secundarios', [])
        perfil = super().create(validated_data)
        OficioSecundario.objects.bulk_create([OficioSecundario(perfil=perfil, **item) for item in secundarios])
        return perfil

    def update(self, instance, validated_data):
        secundarios = validated_data.pop('oficios_secundarios', None)
        perfil = super().update(instance, validated_data)
        if secundarios is not None:
            perfil.oficios_secundarios.all().delete()
            OficioSecundario.objects.bulk_create([OficioSecundario(perfil=perfil, **item) for item in secundarios])
        return perfil

    def validate_foto_perfil(self, value):
        if value and value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('La foto no puede superar 5 MB.')
        return value

    def validate(self, attrs):
        latitud = attrs.get('latitud', getattr(self.instance, 'latitud', None))
        longitud = attrs.get('longitud', getattr(self.instance, 'longitud', None))
        if (latitud is None) != (longitud is None):
            raise serializers.ValidationError('Selecciona ambas coordenadas de la ubicación aproximada.')
        for campo in ('latitud', 'longitud'):
            if attrs.get(campo) is not None:
                attrs[campo] = attrs[campo].quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        return attrs


class TrabajoProfesionalSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrabajoProfesional
        fields = ['id', 'titulo', 'descripcion', 'foto', 'creado']
        read_only_fields = ['id', 'creado']

    def validate_foto(self, value):
        if value and value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('La foto no puede superar 5 MB.')
        return value


class ResenaPublicaSerializer(serializers.ModelSerializer):
    cliente = serializers.SerializerMethodField()

    class Meta:
        model = Resena
        fields = ['id', 'cliente', 'calificacion', 'comentario', 'creado']

    def get_cliente(self, obj):
        nombre = f'{obj.solicitud.cliente.first_name} {obj.solicitud.cliente.last_name}'.strip()
        return nombre or 'Cliente ServiApp'


class ValoracionProfesionalPublicaSerializer(serializers.ModelSerializer):
    cliente = serializers.SerializerMethodField()

    class Meta:
        model = ValoracionProfesional
        fields = ['id', 'cliente', 'calificacion', 'comentario', 'creado']

    def get_cliente(self, obj):
        nombre = f'{obj.cliente.first_name} {obj.cliente.last_name}'.strip()
        return nombre or 'Cliente ServiApp'


class SolicitudServicioSerializer(serializers.ModelSerializer):
    cliente_nombre = serializers.SerializerMethodField()
    profesional_nombre = serializers.SerializerMethodField()
    estado_nombre = serializers.CharField(source='get_estado_display', read_only=True)
    resena_publicada = serializers.SerializerMethodField()

    class Meta:
        model = SolicitudServicio
        fields = [
            'id', 'cliente_nombre', 'profesional', 'profesional_nombre',
            'servicio', 'descripcion', 'ubicacion', 'fecha_solicitada',
            'estado', 'estado_nombre', 'creado', 'actualizado',
            'resena_publicada',
        ]
        read_only_fields = [
            'id', 'cliente_nombre', 'profesional_nombre', 'estado',
            'estado_nombre', 'creado', 'actualizado',
        ]

    def get_cliente_nombre(self, obj):
        nombre = f'{obj.cliente.first_name} {obj.cliente.last_name}'.strip()
        return nombre or 'Cliente ServiApp'

    def get_profesional_nombre(self, obj):
        nombre = f'{obj.profesional.usuario.first_name} {obj.profesional.usuario.last_name}'.strip()
        return nombre or 'Profesional ServiApp'

    def get_resena_publicada(self, obj):
        return Resena.objects.filter(
            solicitud__cliente=obj.cliente, solicitud__profesional=obj.profesional,
        ).exists() or ValoracionProfesional.objects.filter(
            cliente=obj.cliente, profesional=obj.profesional,
        ).exists()

    def validate_fecha_solicitada(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError('Elige una fecha y hora futuras.')
        return value


class CasoSolicitudSerializer(serializers.ModelSerializer):
    solicitud_servicio = serializers.CharField(source='solicitud.servicio', read_only=True)
    creado_por_nombre = serializers.SerializerMethodField()
    historial = serializers.SerializerMethodField()

    class Meta:
        model = CasoSolicitud
        fields = [
            'id', 'solicitud', 'solicitud_servicio', 'creado_por_nombre',
            'tipo', 'motivo', 'descripcion', 'evidencia', 'estado',
            'resolucion', 'creado', 'actualizado', 'historial',
        ]
        read_only_fields = ['id', 'creado_por_nombre', 'estado', 'resolucion', 'creado', 'actualizado', 'historial']

    def get_creado_por_nombre(self, obj):
        nombre = f'{obj.creado_por.first_name} {obj.creado_por.last_name}'.strip()
        return nombre or obj.creado_por.email

    def get_historial(self, obj):
        return [{
            'estado_anterior': item.estado_anterior,
            'estado_nuevo': item.estado_nuevo,
            'nota': item.nota,
            'actor': item.actor.email if item.actor_id else 'Cuenta eliminada',
            'creado': item.creado,
        } for item in obj.historial.select_related('actor').all()]

    def validate_evidencia(self, value):
        if value and value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('La evidencia no puede superar 5 MB.')
        return value

    def validate(self, attrs):
        if self.instance is None:
            solicitud = attrs['solicitud']
            user = self.context['request'].user
            if user.pk not in (solicitud.cliente_id, solicitud.profesional.usuario_id):
                raise serializers.ValidationError({'solicitud': 'Solo quienes participaron en la solicitud pueden reportarla.'})
        return attrs


class GestionCasoSolicitudSerializer(serializers.ModelSerializer):
    class Meta:
        model = CasoSolicitud
        fields = ['estado', 'resolucion']

    def validate(self, attrs):
        estado = attrs.get('estado', self.instance.estado)
        resolucion = attrs.get('resolucion', self.instance.resolucion).strip()
        if estado in (CasoSolicitud.Estado.RESUELTO, CasoSolicitud.Estado.RECHAZADO) and not resolucion:
            raise serializers.ValidationError({'resolucion': 'Escribe una explicación para cerrar el caso.'})
        return attrs


class CrearResenaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resena
        fields = ['id', 'solicitud', 'calificacion', 'comentario', 'creado']
        read_only_fields = ['id', 'creado']

    def validate_calificacion(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError('La calificación debe estar entre 1 y 5 estrellas.')
        return value


class CrearValoracionProfesionalSerializer(serializers.ModelSerializer):
    profesional = serializers.PrimaryKeyRelatedField(queryset=PerfilProfesional.objects.all())

    class Meta:
        model = ValoracionProfesional
        fields = ['id', 'profesional', 'calificacion', 'comentario', 'creado']
        read_only_fields = ['id', 'creado']

    def validate_calificacion(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError('La calificación debe estar entre 1 y 5 estrellas.')
        return value


class NotificacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notificacion
        fields = ['id', 'titulo', 'tipo', 'mensaje', 'destino', 'solicitud', 'conversacion', 'leida', 'creado']
        read_only_fields = fields


class ConversacionSerializer(serializers.ModelSerializer):
    profesional_nombre = serializers.SerializerMethodField()
    cliente_nombre = serializers.SerializerMethodField()
    perfil_id = serializers.IntegerField(source='profesional_id', read_only=True)
    foto_profesional = serializers.SerializerMethodField()
    foto_cliente = serializers.SerializerMethodField()

    class Meta:
        model = Conversacion
        fields = ['id', 'profesional', 'perfil_id', 'profesional_nombre', 'cliente_nombre', 'foto_profesional', 'foto_cliente', 'actualizada']
        read_only_fields = fields

    def get_profesional_nombre(self, obj):
        nombre = f'{obj.profesional.usuario.first_name} {obj.profesional.usuario.last_name}'.strip()
        return nombre or obj.profesional.oficio

    def get_cliente_nombre(self, obj):
        nombre = f'{obj.cliente.first_name} {obj.cliente.last_name}'.strip()
        return nombre or 'Cliente ServiApp'

    def _foto_url(self, archivo):
        if not archivo:
            return None
        try:
            url = archivo.url
        except (ValueError, OSError):
            return None
        request = self.context.get('request')
        return request.build_absolute_uri(url) if request else url

    def get_foto_profesional(self, obj):
        return self._foto_url(obj.profesional.foto_perfil)

    def get_foto_cliente(self, obj):
        return self._foto_url(obj.cliente.foto_perfil)


class MensajeChatSerializer(serializers.ModelSerializer):
    remitente_nombre = serializers.SerializerMethodField()
    remitente_foto = serializers.SerializerMethodField()

    class Meta:
        model = MensajeChat
        fields = ['id', 'remitente', 'remitente_nombre', 'remitente_foto', 'contenido', 'leido', 'creado']
        read_only_fields = ['id', 'remitente', 'remitente_nombre', 'leido', 'creado']

    def validate_contenido(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Escribe un mensaje antes de enviarlo.')
        return value

    def get_remitente_nombre(self, obj):
        nombre = f'{obj.remitente.first_name} {obj.remitente.last_name}'.strip()
        return nombre or 'Usuario ServiApp'

    def get_remitente_foto(self, obj):
        request = self.context.get('request')
        if obj.remitente.es_trabajador:
            perfil = getattr(obj.remitente, 'perfil_profesional', None)
            foto = perfil.foto_perfil if perfil else None
        else:
            foto = obj.remitente.foto_perfil
        if not foto:
            return None
        try:
            url = foto.url
        except (ValueError, OSError):
            return None
        return request.build_absolute_uri(url) if request else url


class PerfilProfesionalPublicoSerializer(serializers.ModelSerializer):
    oficios_secundarios = OficioSecundarioSerializer(many=True, read_only=True)
    nombre = serializers.SerializerMethodField()
    telefono = serializers.SerializerMethodField()
    categoria_nombre = serializers.CharField(source='get_categoria_display', read_only=True)
    resenas = serializers.SerializerMethodField()
    trabajos = TrabajoProfesionalSerializer(many=True, read_only=True)
    promedio_calificacion = serializers.SerializerMethodField()
    cantidad_resenas = serializers.SerializerMethodField()
    ya_califique = serializers.SerializerMethodField()

    class Meta:
        model = PerfilProfesional
        fields = [
            'id',
            'nombre',
            'categoria',
            'categoria_nombre',
            'oficio',
            'servicios',
            'descripcion',
            'experiencia_anios',
            'ubicacion',
            'latitud',
            'longitud',
            'disponibilidad',
            'tarifa_desde',
            'telefono',
            'foto_perfil',
            'trabajos',
            'resenas',
            'promedio_calificacion',
            'cantidad_resenas',
            'ya_califique',
        ]

    def get_nombre(self, obj):
        nombre = f'{obj.usuario.first_name} {obj.usuario.last_name}'.strip()
        return nombre or 'Profesional ServiApp'

    def get_telefono(self, obj):
        if not obj.telefono_publico:
            return ''
        return obj.usuario.telefono

    def _resenas_queryset(self, obj):
        return Resena.objects.filter(
            solicitud__profesional=obj,
            solicitud__estado=SolicitudServicio.Estado.COMPLETADA,
        ).select_related('solicitud__cliente').order_by('-creado')

    def get_resenas(self, obj):
        resenas_servicio = list(ResenaPublicaSerializer(
            self._resenas_queryset(obj)[:10], many=True, context=self.context,
        ).data)
        valoraciones_directas = list(ValoracionProfesionalPublicaSerializer(
            ValoracionProfesional.objects.filter(profesional=obj).select_related('cliente')[:10],
            many=True, context=self.context,
        ).data)
        return sorted(resenas_servicio + valoraciones_directas, key=lambda item: item['creado'], reverse=True)[:10]

    def get_promedio_calificacion(self, obj):
        from django.db.models import Sum
        servicio = self._resenas_queryset(obj).aggregate(suma=Sum('calificacion'))['suma'] or 0
        directa = ValoracionProfesional.objects.filter(profesional=obj).aggregate(suma=Sum('calificacion'))['suma'] or 0
        cantidad = self.get_cantidad_resenas(obj)
        return round((servicio + directa) / cantidad, 1) if cantidad else None

    def get_cantidad_resenas(self, obj):
        return self._resenas_queryset(obj).count() + ValoracionProfesional.objects.filter(profesional=obj).count()

    def get_ya_califique(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated or request.user.es_trabajador:
            return False
        return ValoracionProfesional.objects.filter(
            cliente=request.user, profesional=obj,
        ).exists() or Resena.objects.filter(
            solicitud__cliente=request.user, solicitud__profesional=obj,
        ).exists()
