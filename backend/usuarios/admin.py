from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    CasoSolicitud,
    HistorialCasoSolicitud,
    Notificacion,
    Conversacion,
    MensajeChat,
    PreferenciaNotificacion,
    PuntuacionArcade,
    PerfilProfesional,
    Resena,
    SolicitudServicio,
    TrabajoProfesional,
    Usuario,
    ValoracionProfesional,
)


@admin.register(PuntuacionArcade)
class PuntuacionArcadeAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'puntuacion', 'servicios_completados', 'duracion_segundos', 'modo', 'creado')
    list_filter = ('modo', 'creado')
    search_fields = ('usuario__email', 'usuario__first_name')
    readonly_fields = ('usuario', 'puntuacion', 'servicios_completados', 'duracion_segundos', 'modo', 'creado')


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):

    model = Usuario

    ordering = ('email',)

    list_display = ('email', 'first_name', 'last_name', 'es_trabajador', 'is_staff')

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Información personal', {'fields': ('first_name', 'last_name', 'telefono')}),
        ('Permisos', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Tipo de usuario', {'fields': ('es_trabajador',)}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'password1', 'password2'),
        }),
    )


@admin.register(PerfilProfesional)
class PerfilProfesionalAdmin(admin.ModelAdmin):
    list_display = ('oficio', 'categoria', 'ubicacion', 'usuario', 'actualizado')
    list_filter = ('categoria', 'telefono_publico')
    search_fields = ('oficio', 'servicios', 'ubicacion', 'usuario__email')


@admin.register(TrabajoProfesional)
class TrabajoProfesionalAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'perfil', 'creado')
    search_fields = ('titulo', 'perfil__oficio', 'perfil__usuario__email')


@admin.register(SolicitudServicio)
class SolicitudServicioAdmin(admin.ModelAdmin):
    list_display = ('servicio', 'cliente', 'profesional', 'estado', 'fecha_solicitada')
    list_filter = ('estado',)
    search_fields = ('servicio', 'cliente__email', 'profesional__usuario__email')


@admin.register(Resena)
class ResenaAdmin(admin.ModelAdmin):
    list_display = ('solicitud', 'calificacion', 'creado')
    list_filter = ('calificacion',)


@admin.register(ValoracionProfesional)
class ValoracionProfesionalAdmin(admin.ModelAdmin):
    list_display = ('profesional', 'cliente', 'calificacion', 'creado')
    list_filter = ('calificacion', 'creado')
    search_fields = ('profesional__oficio', 'profesional__usuario__email', 'cliente__email', 'comentario')


@admin.register(Notificacion)
class NotificacionAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'titulo', 'tipo', 'leida', 'creado')
    list_filter = ('tipo', 'leida')
    search_fields = ('usuario__email', 'mensaje')


@admin.register(PreferenciaNotificacion)
class PreferenciaNotificacionAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'tipo', 'activada')
    list_filter = ('tipo', 'activada')
    search_fields = ('usuario__email',)


admin.site.register(Conversacion)
admin.site.register(MensajeChat)


@admin.register(CasoSolicitud)
class CasoSolicitudAdmin(admin.ModelAdmin):
    list_display = ('id', 'tipo', 'solicitud', 'creado_por', 'estado', 'actualizado')
    list_filter = ('tipo', 'estado')
    search_fields = ('motivo', 'descripcion', 'solicitud__servicio', 'creado_por__email')
    readonly_fields = ('creado', 'actualizado', 'gestionado_por')


@admin.register(HistorialCasoSolicitud)
class HistorialCasoSolicitudAdmin(admin.ModelAdmin):
    list_display = ('caso', 'estado_anterior', 'estado_nuevo', 'actor', 'creado')
    readonly_fields = ('caso', 'estado_anterior', 'estado_nuevo', 'actor', 'nota', 'creado')
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
