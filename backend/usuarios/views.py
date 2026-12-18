from django.db import transaction
from django.db import IntegrityError
from django.db.models import Q, Count
from django.shortcuts import get_object_or_404
from django.db.models import Max
from datetime import timedelta
from django.contrib.admin.models import LogEntry, CHANGE
from django.contrib.contenttypes.models import ContentType
from django.db.models.functions import TruncMonth
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenObtainPairView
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
from .serializers import (
    CasoSolicitudSerializer,
    GestionCasoSolicitudSerializer,
    ConversacionSerializer,
    MensajeChatSerializer,
    CrearResenaSerializer,
    CrearValoracionProfesionalSerializer,
    LoginTokenObtainPairSerializer,
    NotificacionSerializer,
    PuntuacionArcadeSerializer,
    PerfilProfesionalPublicoSerializer,
    PerfilProfesionalSerializer,
    RegistroUsuarioSerializer,
    SolicitudServicioSerializer,
    TrabajoProfesionalSerializer,
    UsuarioSerializer,
)
from .estados import transiciones_solicitud_para
from .notificaciones import crear_notificacion


class PuntuacionesArcadeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'arcade_score'

    def post(self, request):
        serializer = PuntuacionArcadeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        puntuacion = serializer.save(usuario=request.user)
        return Response(
            {
                'id': puntuacion.id,
                'puntuacion': puntuacion.puntuacion,
                'modo': puntuacion.modo,
                'creado': puntuacion.creado,
            },
            status=status.HTTP_201_CREATED,
        )


class ClasificacionArcadeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        modo = request.query_params.get('modo', PuntuacionArcade.Modo.NORMAL)
        if modo not in PuntuacionArcade.Modo.values:
            return Response(
                {'modo': 'Usa "normal" o "diario".'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        desde = timezone.now() - timedelta(days=7)
        mejores = (
            PuntuacionArcade.objects
            .filter(modo=modo, creado__gte=desde)
            .values('usuario_id', 'usuario__first_name')
            .annotate(mejor_puntaje=Max('puntuacion'))
            .order_by('-mejor_puntaje', 'usuario_id')[:10]
        )
        resultados = [
            {
                'puesto': puesto,
                'nombre': fila['usuario__first_name'] or 'Jugador ServiApp',
                'puntuacion': fila['mejor_puntaje'],
            }
            for puesto, fila in enumerate(mejores, start=1)
        ]
        return Response({'modo': modo, 'clasificacion': resultados})


class RegistroUsuarioView(generics.CreateAPIView):

    queryset = Usuario.objects.all()
    serializer_class = RegistroUsuarioSerializer


class LoginView(TokenObtainPairView):
    serializer_class = LoginTokenObtainPairSerializer


class PerfilUsuarioView(generics.RetrieveUpdateAPIView):
    serializer_class = UsuarioSerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), 'request': self.request}

    def get_object(self):
        return self.request.user


class PanelAdministracionView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        usuarios = Usuario.objects.order_by('-date_joined').values(
            'id', 'email', 'first_name', 'last_name', 'telefono', 'es_trabajador', 'is_active', 'is_staff', 'is_superuser', 'date_joined'
        )
        perfiles = PerfilProfesional.objects.select_related('usuario').order_by('-actualizado')
        solicitudes = SolicitudServicio.objects.select_related('cliente', 'profesional__usuario').order_by('-creado')[:100]
        casos = CasoSolicitud.objects.select_related('solicitud', 'creado_por', 'solicitud__cliente', 'solicitud__profesional__usuario').order_by('-actualizado')[:100]
        desde = timezone.now() - timedelta(days=365)
        crecimiento = list(
            Usuario.objects.filter(date_joined__gte=desde)
            .annotate(mes=TruncMonth('date_joined'))
            .values('mes', 'es_trabajador').annotate(total=Count('id'))
            .order_by('mes', 'es_trabajador')
        )
        tipo_usuario = ContentType.objects.get_for_model(Usuario)
        auditoria = LogEntry.objects.filter(content_type=tipo_usuario).select_related('user').order_by('-action_time')[:25]
        return Response({
            'resumen': {
                'usuarios': Usuario.objects.count(),
                'clientes': Usuario.objects.filter(es_trabajador=False).count(),
                'profesionales': Usuario.objects.filter(es_trabajador=True).count(),
                'activos': Usuario.objects.filter(is_active=True).count(),
                'suspendidos': Usuario.objects.filter(is_active=False).count(),
                'perfiles': perfiles.count(),
                'solicitudes': SolicitudServicio.objects.count(),
                'pendientes': SolicitudServicio.objects.filter(estado=SolicitudServicio.Estado.PENDIENTE).count(),
                'resenas': Resena.objects.count() + ValoracionProfesional.objects.count(),
                'casos_abiertos': CasoSolicitud.objects.filter(estado__in=[CasoSolicitud.Estado.ABIERTO, CasoSolicitud.Estado.EN_REVISION]).count(),
            },
            'crecimiento': [{'mes': item['mes'].strftime('%Y-%m'), 'trabajador': item['es_trabajador'], 'total': item['total']} for item in crecimiento],
            'auditoria': [{'fecha': item.action_time, 'administrador': item.user.email if item.user_id else 'Cuenta eliminada', 'usuario': item.object_repr, 'cambio': item.get_change_message()} for item in auditoria],
            'usuarios': list(usuarios),
            'perfiles': [{
                'id': perfil.id,
                'usuario_id': perfil.usuario_id,
                'nombre': f'{perfil.usuario.first_name} {perfil.usuario.last_name}'.strip() or perfil.usuario.email,
                'email': perfil.usuario.email,
                'oficio': perfil.oficio,
                'categoria': perfil.get_categoria_display(),
                'ubicacion': perfil.ubicacion,
                'activo': perfil.usuario.is_active,
                'foto': request.build_absolute_uri(perfil.foto_perfil.url) if perfil.foto_perfil else None,
            } for perfil in perfiles],
            'solicitudes': [{
                'id': solicitud.id,
                'servicio': solicitud.servicio,
                'cliente': solicitud.cliente.email,
                'profesional': solicitud.profesional.usuario.email,
                'estado': solicitud.get_estado_display(),
                'creado': solicitud.creado,
            } for solicitud in solicitudes],
            'casos': CasoSolicitudSerializer(casos, many=True, context={'request': request}).data,
        })

    def patch(self, request, usuario_id=None):
        if usuario_id is None:
            return Response({'detail': 'Indica la cuenta que quieres actualizar.'}, status=status.HTTP_400_BAD_REQUEST)
        usuario = get_object_or_404(Usuario, pk=usuario_id)
        activo = request.data.get('is_active')
        datos_perfil = request.data.get('perfil')
        if activo is None and datos_perfil is None:
            return Response({'detail': 'Envía el estado de cuenta o los datos del perfil.'}, status=status.HTTP_400_BAD_REQUEST)
        if activo is not None and type(activo) is not bool:
            return Response({'detail': 'is_active debe ser verdadero o falso.'}, status=status.HTTP_400_BAD_REQUEST)
        if usuario.pk == request.user.pk and activo is False:
            return Response({'detail': 'No puedes suspender tu propia cuenta administrativa.'}, status=status.HTTP_400_BAD_REQUEST)
        if usuario.is_superuser and not request.user.is_superuser:
            raise PermissionDenied('Solo un superadministrador puede cambiar una cuenta superadministradora.')
        serializer = None
        if datos_perfil is not None:
            if not usuario.es_trabajador:
                return Response({'detail': 'Esta cuenta no tiene perfil profesional.'}, status=status.HTTP_400_BAD_REQUEST)
            perfil = get_object_or_404(PerfilProfesional, usuario=usuario)
            serializer = PerfilProfesionalSerializer(perfil, data=datos_perfil, partial=True)
            serializer.is_valid(raise_exception=True)

        cambios = []
        with transaction.atomic():
            if activo is not None:
                usuario.is_active = activo
                usuario.save(update_fields=['is_active'])
                cambios.append('Cuenta ' + ('reactivada' if activo else 'suspendida'))
            if datos_perfil is not None:
                serializer.save()
                cambios.append('Perfil profesional actualizado')
            LogEntry.objects.log_actions(
                user_id=request.user.pk,
                queryset=Usuario.objects.filter(pk=usuario.pk),
                action_flag=CHANGE,
                change_message='; '.join(cambios) + ' desde el panel de administración.',
            )
        return Response({'id': usuario.id, 'email': usuario.email, 'is_active': usuario.is_active, 'cambios': cambios})


class CasosSolicitudView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = CasoSolicitud.objects.select_related(
            'solicitud', 'creado_por', 'solicitud__cliente', 'solicitud__profesional__usuario'
        ).prefetch_related('historial__actor')
        if not request.user.is_staff:
            queryset = queryset.filter(
                Q(solicitud__cliente=request.user) | Q(solicitud__profesional__usuario=request.user)
            )
        return Response(CasoSolicitudSerializer(queryset, many=True, context={'request': request}).data)

    def post(self, request):
        serializer = CasoSolicitudSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            caso = serializer.save(creado_por=request.user)
            HistorialCasoSolicitud.objects.create(
                caso=caso, actor=request.user, estado_anterior='',
                estado_nuevo=caso.estado, nota='Caso creado',
            )
            destinatario = (
                caso.solicitud.profesional.usuario
                if request.user.pk == caso.solicitud.cliente_id
                else caso.solicitud.cliente
            )
            crear_notificacion(
                usuario=destinatario, tipo=Notificacion.Tipo.CASO_ACTUALIZADO,
                titulo='Nuevo reporte o disputa',
                mensaje=f'Se abrió un caso sobre "{caso.solicitud.servicio}".',
                solicitud=caso.solicitud,
            )
        return Response(CasoSolicitudSerializer(caso, context={'request': request}).data, status=status.HTTP_201_CREATED)


class GestionCasoSolicitudView(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def patch(self, request, pk):
        caso = get_object_or_404(CasoSolicitud.objects.select_related('solicitud', 'creado_por'), pk=pk)
        serializer = GestionCasoSolicitudSerializer(caso, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        estado_anterior = caso.estado
        caso = serializer.save(gestionado_por=request.user)
        nota = caso.resolucion.strip() or 'Estado actualizado por administración.'
        HistorialCasoSolicitud.objects.create(
            caso=caso, actor=request.user, estado_anterior=estado_anterior,
            estado_nuevo=caso.estado, nota=nota[:500],
        )
        if caso.tipo == CasoSolicitud.Tipo.DISPUTA and caso.estado in (CasoSolicitud.Estado.RESUELTO, CasoSolicitud.Estado.RECHAZADO):
            tipo = Notificacion.Tipo.DISPUTA_RESUELTA
        elif caso.tipo == CasoSolicitud.Tipo.REPORTE and caso.estado in (CasoSolicitud.Estado.RESUELTO, CasoSolicitud.Estado.RECHAZADO):
            tipo = Notificacion.Tipo.REPORTE_GESTIONADO
        else:
            tipo = Notificacion.Tipo.CASO_ACTUALIZADO
        participantes = {caso.solicitud.cliente, caso.solicitud.profesional.usuario}
        for participante in participantes:
            crear_notificacion(
                usuario=participante, tipo=tipo, titulo='Actualización de tu caso',
                mensaje=f'El caso sobre "{caso.solicitud.servicio}" pasó a {caso.get_estado_display()}.',
                solicitud=caso.solicitud,
            )
        return Response(CasoSolicitudSerializer(caso, context={'request': request}).data)


class MiPerfilProfesionalView(APIView):
    permission_classes = [IsAuthenticated]

    def _validar_profesional(self, request):
        if not request.user.es_trabajador:
            raise PermissionDenied('Esta función es solo para cuentas profesionales.')

    def get(self, request):
        self._validar_profesional(request)
        perfil = get_object_or_404(PerfilProfesional, usuario=request.user)
        return Response(PerfilProfesionalSerializer(perfil).data)

    def post(self, request):
        self._validar_profesional(request)
        if PerfilProfesional.objects.filter(usuario=request.user).exists():
            return Response(
                {'detail': 'Ya existe un perfil profesional para esta cuenta.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = PerfilProfesionalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        perfil = serializer.save(usuario=request.user)
        return Response(
            PerfilProfesionalSerializer(perfil).data,
            status=status.HTTP_201_CREATED,
        )

    def put(self, request):
        return self._actualizar(request, partial=False)

    def patch(self, request):
        return self._actualizar(request, partial=True)

    def _actualizar(self, request, partial):
        self._validar_profesional(request)
        perfil = get_object_or_404(PerfilProfesional, usuario=request.user)
        serializer = PerfilProfesionalSerializer(
            perfil,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        perfil = serializer.save()
        return Response(PerfilProfesionalSerializer(perfil).data)


class ListaProfesionalesView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PerfilProfesionalPublicoSerializer

    def get_queryset(self):
        queryset = PerfilProfesional.objects.select_related('usuario').filter(
            usuario__es_trabajador=True,
            usuario__is_active=True,
        )
        categoria = self.request.query_params.get('categoria', '').strip()
        ubicacion = self.request.query_params.get('ubicacion', '').strip()
        busqueda = self.request.query_params.get('q', '').strip()

        if categoria and categoria != 'all':
            queryset = queryset.filter(Q(categoria=categoria) | Q(oficios_secundarios__categoria=categoria)).distinct()
        if ubicacion:
            queryset = queryset.filter(ubicacion__icontains=ubicacion)
        if busqueda:
            queryset = queryset.filter(
                Q(oficio__icontains=busqueda)
                | Q(oficios_secundarios__oficio__icontains=busqueda)
                | Q(oficios_secundarios__servicios__icontains=busqueda)
                | Q(servicios__icontains=busqueda)
                | Q(descripcion__icontains=busqueda)
                | Q(ubicacion__icontains=busqueda)
                | Q(usuario__first_name__icontains=busqueda)
                | Q(usuario__last_name__icontains=busqueda)
            )
        return queryset


class DetalleProfesionalPublicoView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PerfilProfesionalPublicoSerializer
    queryset = PerfilProfesional.objects.select_related('usuario').filter(
        usuario__es_trabajador=True,
        usuario__is_active=True,
    )


class TrabajosProfesionalPublicosView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = TrabajoProfesionalSerializer

    def get_queryset(self):
        perfil = get_object_or_404(
            PerfilProfesional,
            pk=self.kwargs['perfil_id'],
            usuario__es_trabajador=True,
        )
        return TrabajoProfesional.objects.filter(perfil=perfil)


class MisTrabajosView(APIView):
    permission_classes = [IsAuthenticated]

    def _perfil(self, request):
        if not request.user.es_trabajador:
            raise PermissionDenied('Solo una cuenta profesional puede administrar sus trabajos.')
        return get_object_or_404(PerfilProfesional, usuario=request.user)

    def get(self, request):
        perfil = self._perfil(request)
        trabajos = TrabajoProfesional.objects.filter(perfil=perfil)
        return Response(TrabajoProfesionalSerializer(trabajos, many=True, context={'request': request}).data)

    def post(self, request):
        perfil = self._perfil(request)
        serializer = TrabajoProfesionalSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        trabajo = serializer.save(perfil=perfil)
        return Response(
            TrabajoProfesionalSerializer(trabajo, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )


class EliminarTrabajoView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        if not request.user.es_trabajador:
            raise PermissionDenied('Solo una cuenta profesional puede administrar sus trabajos.')
        trabajo = get_object_or_404(TrabajoProfesional, pk=pk, perfil__usuario=request.user)
        trabajo.foto.delete(save=False)
        trabajo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SolicitudesServicioView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.es_trabajador:
            perfil = PerfilProfesional.objects.filter(usuario=request.user).first()
            solicitudes = SolicitudServicio.objects.none() if not perfil else SolicitudServicio.objects.filter(profesional=perfil)
        else:
            solicitudes = SolicitudServicio.objects.filter(cliente=request.user)
        solicitudes = solicitudes.select_related('cliente', 'profesional__usuario')
        return Response(SolicitudServicioSerializer(solicitudes, many=True).data)

    def post(self, request):
        if request.user.es_trabajador:
            raise PermissionDenied('Las solicitudes solo pueden crearse desde una cuenta de cliente.')
        serializer = SolicitudServicioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        perfil = serializer.validated_data['profesional']
        if perfil.usuario_id == request.user.id:
            raise PermissionDenied('No puedes solicitar un servicio a tu propia cuenta.')
        with transaction.atomic():
            solicitud = serializer.save(cliente=request.user)
            nombre = f'{request.user.first_name} {request.user.last_name}'.strip() or 'Un cliente'
            crear_notificacion(
                usuario=perfil.usuario,
                solicitud=solicitud,
                tipo=Notificacion.Tipo.NUEVA_SOLICITUD,
                titulo='Nueva solicitud de servicio',
                mensaje=f'{nombre} solicitó: {solicitud.servicio}.',
            )
        return Response(
            SolicitudServicioSerializer(solicitud).data,
            status=status.HTTP_201_CREATED,
        )


class ConversacionesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Conversacion.objects.select_related('cliente', 'profesional__usuario')
        if request.user.es_trabajador:
            qs = qs.filter(profesional__usuario=request.user)
        else:
            qs = qs.filter(cliente=request.user)
        return Response(ConversacionSerializer(qs, many=True, context={'request': request}).data)

    def post(self, request):
        if request.user.es_trabajador:
            raise PermissionDenied('Solo el cliente puede iniciar una conversación desde un perfil.')
        perfil = get_object_or_404(PerfilProfesional, pk=request.data.get('profesional'), usuario__es_trabajador=True)
        if perfil.usuario_id == request.user.id:
            raise PermissionDenied('No puedes iniciar una conversación contigo mismo.')
        conversacion, _ = Conversacion.objects.get_or_create(cliente=request.user, profesional=perfil)
        return Response(ConversacionSerializer(conversacion, context={'request': request}).data, status=status.HTTP_200_OK)


class MensajesChatView(APIView):
    permission_classes = [IsAuthenticated]

    def _conversacion(self, request, pk):
        conversacion = get_object_or_404(
            Conversacion.objects.select_related('cliente', 'profesional__usuario'), pk=pk,
        )
        if request.user.id not in (conversacion.cliente_id, conversacion.profesional.usuario_id):
            raise PermissionDenied('No perteneces a esta conversación.')
        return conversacion

    def get(self, request, pk):
        conversacion = self._conversacion(request, pk)
        mensajes = conversacion.mensajes.all()
        mensajes.exclude(remitente=request.user).filter(leido=False).update(leido=True)
        return Response(MensajeChatSerializer(mensajes, many=True, context={'request': request}).data)

    def post(self, request, pk):
        conversacion = self._conversacion(request, pk)
        serializer = MensajeChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mensaje = serializer.save(conversacion=conversacion, remitente=request.user)
        conversacion.save(update_fields=['actualizada'])
        otro = conversacion.profesional.usuario if request.user.id == conversacion.cliente_id else conversacion.cliente
        crear_notificacion(
            usuario=otro,
            tipo=Notificacion.Tipo.MENSAJE_NUEVO,
            titulo='Nuevo mensaje',
            mensaje='Tienes un mensaje nuevo en ServiApp.',
            destino=Notificacion.Destino.CHAT,
            conversacion=conversacion,
        )
        return Response(MensajeChatSerializer(mensaje, context={'request': request}).data, status=status.HTTP_201_CREATED)


class CambiarSolicitudServicioView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        solicitud = get_object_or_404(
            SolicitudServicio.objects.select_related('cliente', 'profesional__usuario'),
            pk=pk,
        )
        nuevo_estado = request.data.get('estado')
        permitidos = transiciones_solicitud_para(request.user, solicitud)
        if permitidos is None:
            raise PermissionDenied('No puedes modificar esta solicitud.')

        if request.user.id == solicitud.profesional.usuario_id:
            destinatario = solicitud.cliente
        else:
            destinatario = solicitud.profesional.usuario

        if nuevo_estado not in permitidos:
            return Response(
                {'detail': 'Ese cambio de estado no está permitido.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        tipos = {
            SolicitudServicio.Estado.ACEPTADA: Notificacion.Tipo.SOLICITUD_ACEPTADA,
            SolicitudServicio.Estado.RECHAZADA: Notificacion.Tipo.SOLICITUD_RECHAZADA,
            SolicitudServicio.Estado.COMPLETADA: Notificacion.Tipo.SOLICITUD_COMPLETADA,
            SolicitudServicio.Estado.CANCELADA: Notificacion.Tipo.SOLICITUD_CANCELADA,
        }
        titulos = {
            SolicitudServicio.Estado.ACEPTADA: 'Solicitud aceptada',
            SolicitudServicio.Estado.RECHAZADA: 'Solicitud rechazada',
            SolicitudServicio.Estado.COMPLETADA: 'Servicio completado',
            SolicitudServicio.Estado.CANCELADA: 'Solicitud cancelada',
        }
        with transaction.atomic():
            solicitud.estado = nuevo_estado
            solicitud.save(update_fields=['estado', 'actualizado'])
            crear_notificacion(
                usuario=destinatario,
                solicitud=solicitud,
                tipo=tipos[nuevo_estado],
                titulo=titulos[nuevo_estado],
                mensaje=f'La solicitud "{solicitud.servicio}" ahora está {solicitud.get_estado_display().lower()}.',
            )
        return Response(SolicitudServicioSerializer(solicitud).data)


class CrearResenaView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.es_trabajador:
            raise PermissionDenied('Solo los clientes pueden dejar reseñas.')
        if 'profesional' in request.data:
            return self._crear_valoracion_directa(request)

        serializer = CrearResenaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        solicitud = serializer.validated_data['solicitud']
        if solicitud.cliente_id != request.user.id:
            raise PermissionDenied('Solo puedes reseñar tus propias solicitudes.')
        if solicitud.estado != SolicitudServicio.Estado.COMPLETADA:
            return Response(
                {'detail': 'Solo puedes reseñar una solicitud completada.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            resena = serializer.save()
            nombre = f'{request.user.first_name} {request.user.last_name}'.strip() or 'Un cliente'
            crear_notificacion(
                usuario=solicitud.profesional.usuario,
                solicitud=solicitud,
                tipo=Notificacion.Tipo.NUEVA_RESENA,
                titulo='Nueva calificación',
                mensaje=f'{nombre} dejó una reseña sobre {solicitud.servicio}.',
            )
        return Response(
            CrearResenaSerializer(resena).data,
            status=status.HTTP_201_CREATED,
        )

    def _crear_valoracion_directa(self, request):
        serializer = CrearValoracionProfesionalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        perfil = serializer.validated_data['profesional']
        if perfil.usuario_id == request.user.id:
            raise PermissionDenied('No puedes calificar tu propio perfil.')
        if not perfil.usuario.es_trabajador or not perfil.usuario.is_active:
            raise PermissionDenied('Solo puedes calificar un perfil profesional activo.')
        if Resena.objects.filter(
            solicitud__cliente=request.user, solicitud__profesional=perfil,
        ).exists() or ValoracionProfesional.objects.filter(cliente=request.user, profesional=perfil).exists():
            return Response(
                {'detail': 'Ya calificaste a este profesional.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                valoracion = serializer.save(cliente=request.user)
                crear_notificacion(
                    usuario=perfil.usuario,
                    tipo=Notificacion.Tipo.NUEVA_RESENA,
                    titulo='Nueva calificación',
                    mensaje=f'{request.user.first_name or "Un cliente"} calificó tu perfil.',
                )
        except IntegrityError:
            return Response(
                {'detail': 'Ya calificaste a este profesional.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            CrearValoracionProfesionalSerializer(valoracion).data,
            status=status.HTTP_201_CREATED,
        )


class NotificacionesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notificaciones = Notificacion.objects.filter(usuario=request.user)
        return Response(NotificacionSerializer(notificaciones, many=True).data)

    def post(self, request):
        Notificacion.objects.filter(usuario=request.user, leida=False).update(leida=True)
        return Response({'detail': 'Notificaciones marcadas como leídas.'})


class PreferenciasNotificacionesView(APIView):
    permission_classes = [IsAuthenticated]

    def _serializar(self, usuario):
        guardadas = dict(
            PreferenciaNotificacion.objects.filter(usuario=usuario).values_list('tipo', 'activada')
        )
        return [
            {'tipo': tipo, 'nombre': nombre, 'activada': guardadas.get(tipo, True)}
            for tipo, nombre in Notificacion.Tipo.choices
        ]

    def get(self, request):
        return Response({'preferencias': self._serializar(request.user)})

    def patch(self, request):
        if not isinstance(request.data, dict):
            return Response({'detail': 'Envía un objeto con las preferencias por tipo.'}, status=status.HTTP_400_BAD_REQUEST)
        cambios = request.data.get('preferencias')
        if not isinstance(cambios, dict) or not cambios:
            return Response({'detail': 'Indica al menos una preferencia para actualizar.'}, status=status.HTTP_400_BAD_REQUEST)

        tipos_validos = {tipo for tipo, _nombre in Notificacion.Tipo.choices}
        tipos_desconocidos = set(cambios) - tipos_validos
        if tipos_desconocidos:
            return Response({'detail': 'Hay tipos de notificación desconocidos.'}, status=status.HTTP_400_BAD_REQUEST)
        if any(type(activada) is not bool for activada in cambios.values()):
            return Response({'detail': 'Cada preferencia debe ser verdadera o falsa.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            for tipo, activada in cambios.items():
                PreferenciaNotificacion.objects.update_or_create(
                    usuario=request.user,
                    tipo=tipo,
                    defaults={'activada': activada},
                )
        return Response({'preferencias': self._serializar(request.user)})


class MarcarNotificacionLeidaView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        notificacion = get_object_or_404(Notificacion, pk=pk, usuario=request.user)
        notificacion.leida = True
        notificacion.save(update_fields=['leida'])
        return Response(NotificacionSerializer(notificacion).data)
