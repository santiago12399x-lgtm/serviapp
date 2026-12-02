from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import (
    CasoSolicitud,
    HistorialCasoSolicitud,
    Conversacion,
    MensajeChat,
    Notificacion,
    PerfilProfesional,
    PuntuacionArcade,
    PreferenciaNotificacion,
    Resena,
    SolicitudServicio,
    Usuario,
    ValoracionProfesional,
)


class AutenticacionTests(TestCase):
    def setUp(self):
        self.password = 'ClaveSegura!2026'
        self.usuario = Usuario.objects.create_user(
            email='profesional@example.com',
            password=self.password,
            first_name='Ana',
            last_name='Pérez',
            es_trabajador=True,
        )
        self.client = APIClient()

    def test_login_emite_tokens_y_devuelve_el_rol(self):
        respuesta = self.client.post(
            '/api/usuarios/token/',
            {'email': self.usuario.email, 'password': self.password},
            format='json',
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('access', respuesta.data)
        self.assertIn('refresh', respuesta.data)
        self.assertEqual(respuesta.data['usuario']['id'], self.usuario.id)
        self.assertTrue(respuesta.data['usuario']['es_trabajador'])
        self.assertNotIn('password', respuesta.data['usuario'])

    def test_perfil_requiere_jwt_y_devuelve_datos_publicos(self):
        sin_token = self.client.get('/api/usuarios/perfil/')
        self.assertEqual(sin_token.status_code, 401)

        login = self.client.post(
            '/api/usuarios/token/',
            {'email': self.usuario.email, 'password': self.password},
            format='json',
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        perfil = self.client.get('/api/usuarios/perfil/')

        self.assertEqual(perfil.status_code, 200)
        self.assertEqual(perfil.data['email'], self.usuario.email)
        self.assertTrue(perfil.data['es_trabajador'])
        self.assertNotIn('password', perfil.data)

    def test_refresh_emite_un_nuevo_access_token(self):
        login = self.client.post(
            '/api/usuarios/token/',
            {'email': self.usuario.email, 'password': self.password},
            format='json',
        )
        respuesta = self.client.post(
            '/api/usuarios/token/refresh/',
            {'refresh': login.data['refresh']},
            format='json',
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('access', respuesta.data)


class PerfilProfesionalTests(TestCase):
    def setUp(self):
        self.profesional = Usuario.objects.create_user(
            email='profesional2@example.com',
            password='ClaveSegura!2026',
            first_name='Laura',
            last_name='Gómez',
            telefono='3001234567',
            es_trabajador=True,
        )
        self.cliente = Usuario.objects.create_user(
            email='cliente@example.com',
            password='ClaveSegura!2026',
            first_name='Carlos',
            es_trabajador=False,
        )
        self.client = APIClient()
        self.url = '/api/usuarios/perfil-profesional/'
        self.datos = {
            'categoria': 'hogar',
            'oficio': 'Plomería',
            'servicios': 'Reparación de grifos y tuberías',
            'descripcion': 'Atención residencial con experiencia.',
            'experiencia_anios': 5,
            'ubicacion': 'Bogotá, Chapinero',
            'disponibilidad': 'Lunes a sábado',
            'tarifa_desde': '45000.00',
            'telefono_publico': False,
        }

    def test_profesional_crea_consulta_y_edita_su_perfil(self):
        self.client.force_authenticate(user=self.profesional)

        creada = self.client.post(self.url, self.datos, format='json')
        self.assertEqual(creada.status_code, 201)
        self.assertEqual(PerfilProfesional.objects.count(), 1)

        consulta = self.client.get(self.url)
        self.assertEqual(consulta.status_code, 200)
        self.assertEqual(consulta.data['oficio'], 'Plomería')

        actualizada = self.client.patch(
            self.url,
            {'ubicacion': 'Bogotá, Teusaquillo'},
            format='json',
        )
        self.assertEqual(actualizada.status_code, 200)
        self.assertEqual(actualizada.data['ubicacion'], 'Bogotá, Teusaquillo')

    def test_usuario_no_profesional_no_puede_crear_perfil(self):
        self.client.force_authenticate(user=self.cliente)
        respuesta = self.client.post(self.url, self.datos, format='json')
        self.assertEqual(respuesta.status_code, 403)

    def test_el_perfil_nuevo_se_asocia_siempre_a_la_cuenta_autenticada(self):
        self.client.force_authenticate(user=self.profesional)
        datos_con_dueno = {**self.datos, 'usuario': self.cliente.id}
        respuesta = self.client.post(self.url, datos_con_dueno, format='json')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(
            PerfilProfesional.objects.get().usuario_id,
            self.profesional.id,
        )

    def test_no_se_puede_crear_un_segundo_perfil_para_la_misma_cuenta(self):
        PerfilProfesional.objects.create(usuario=self.profesional, **self.datos)
        self.client.force_authenticate(user=self.profesional)
        respuesta = self.client.post(self.url, self.datos, format='json')
        self.assertEqual(respuesta.status_code, 400)

    def test_busqueda_publica_filtra_por_categoria_ubicacion_y_texto(self):
        PerfilProfesional.objects.create(usuario=self.profesional, **self.datos)

        categoria = self.client.get('/api/usuarios/profesionales/?categoria=hogar')
        ubicacion = self.client.get('/api/usuarios/profesionales/?ubicacion=Chapinero')
        texto = self.client.get('/api/usuarios/profesionales/?q=grifos')

        self.assertEqual(categoria.status_code, 200)
        self.assertEqual(len(categoria.data), 1)
        self.assertEqual(len(ubicacion.data), 1)
        self.assertEqual(len(texto.data), 1)

    def test_api_publica_no_expone_email_ni_telefono_sin_consentimiento(self):
        perfil = PerfilProfesional.objects.create(usuario=self.profesional, **self.datos)

        respuesta = self.client.get(f'/api/usuarios/profesionales/{perfil.id}/')

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['nombre'], 'Laura Gómez')
        self.assertEqual(respuesta.data['telefono'], '')
        self.assertNotIn('email', respuesta.data)

        perfil.telefono_publico = True
        perfil.save(update_fields=['telefono_publico', 'actualizado'])
        respuesta_con_telefono = self.client.get(
            f'/api/usuarios/profesionales/{perfil.id}/'
        )
        self.assertEqual(respuesta_con_telefono.data['telefono'], '3001234567')


class PuntuacionesArcadeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.jugador = Usuario.objects.create_user(
            email='jugador@example.com', password='ClaveSegura!2026', first_name='Ada', last_name='Lovelace'
        )
        self.otro_jugador = Usuario.objects.create_user(
            email='jugador2@example.com', password='ClaveSegura!2026', first_name='Grace', last_name='Hopper'
        )
        self.client = APIClient()
        self.url = '/api/usuarios/arcade/puntuaciones/'

    def test_guardar_puntaje_exige_autenticacion_y_lo_asocia_al_usuario(self):
        datos = {
            'puntuacion': 1200,
            'servicios_completados': 3,
            'duracion_segundos': 90,
            'modo': 'normal',
        }
        anonimo = self.client.post(self.url, datos, format='json')
        self.assertEqual(anonimo.status_code, 401)

        self.client.force_authenticate(user=self.jugador)
        guardado = self.client.post(self.url, datos, format='json')
        self.assertEqual(guardado.status_code, 201)
        self.assertEqual(PuntuacionArcade.objects.get().usuario, self.jugador)

    def test_rechaza_puntajes_fuera_de_rango_o_incoherentes(self):
        self.client.force_authenticate(user=self.jugador)
        casos_invalidos = [
            {'puntuacion': 100001, 'servicios_completados': 3, 'duracion_segundos': 90, 'modo': 'normal'},
            {'puntuacion': 8000, 'servicios_completados': 1, 'duracion_segundos': 90, 'modo': 'normal'},
            {'puntuacion': 100, 'servicios_completados': 1, 'duracion_segundos': 181, 'modo': 'normal'},
            {'puntuacion': 5000, 'servicios_completados': 8, 'duracion_segundos': 20, 'modo': 'normal'},
            {'puntuacion': 1, 'servicios_completados': 0, 'duracion_segundos': 90, 'modo': 'normal'},
            {'puntuacion': 100, 'servicios_completados': 1, 'duracion_segundos': 90, 'modo': 'otro'},
        ]
        for datos in casos_invalidos:
            with self.subTest(datos=datos):
                respuesta = self.client.post(self.url, datos, format='json')
                self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(PuntuacionArcade.objects.count(), 0)

    def test_limita_envios_a_diez_por_minuto_por_usuario(self):
        self.client.force_authenticate(user=self.jugador)
        datos = {
            'puntuacion': 900,
            'servicios_completados': 2,
            'duracion_segundos': 90,
            'modo': 'normal',
        }
        for _ in range(10):
            self.assertEqual(self.client.post(self.url, datos, format='json').status_code, 201)
        limitada = self.client.post(self.url, datos, format='json')
        self.assertEqual(limitada.status_code, 429)

    def test_clasificacion_es_publica_semanal_y_muestra_mejor_puntaje_por_jugador(self):
        PuntuacionArcade.objects.create(
            usuario=self.jugador, puntuacion=900, servicios_completados=2, duracion_segundos=100
        )
        PuntuacionArcade.objects.create(
            usuario=self.jugador, puntuacion=1400, servicios_completados=3, duracion_segundos=120
        )
        antigua = PuntuacionArcade.objects.create(
            usuario=self.jugador, puntuacion=3000, servicios_completados=5, duracion_segundos=100,
        )
        PuntuacionArcade.objects.filter(pk=antigua.pk).update(creado=timezone.now() - timedelta(days=8))
        PuntuacionArcade.objects.create(
            usuario=self.otro_jugador, puntuacion=1100, servicios_completados=2, duracion_segundos=80,
            modo=PuntuacionArcade.Modo.DIARIO,
        )

        respuesta = self.client.get('/api/usuarios/arcade/clasificacion/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data['clasificacion'], [
            {'puesto': 1, 'nombre': 'Ada', 'puntuacion': 1400},
        ])
        diaria = self.client.get('/api/usuarios/arcade/clasificacion/?modo=diario')
        self.assertEqual(diaria.data['clasificacion'][0]['nombre'], 'Grace')


class NotificacionPreferenciasTests(TestCase):
    def setUp(self):
        self.profesional = Usuario.objects.create_user(
            email='notifica-pro@example.com', password='ClaveSegura!2026',
            first_name='Laura', es_trabajador=True,
        )
        self.cliente = Usuario.objects.create_user(
            email='notifica-cliente@example.com', password='ClaveSegura!2026',
            first_name='Carlos',
        )
        self.otro = Usuario.objects.create_user(
            email='notifica-otro@example.com', password='ClaveSegura!2026',
            first_name='Otro',
        )
        self.perfil = PerfilProfesional.objects.create(
            usuario=self.profesional,
            categoria='hogar',
            oficio='Plomería',
            servicios='Reparaciones',
            descripcion='Atención residencial.',
            ubicacion='Bogotá',
            disponibilidad='Todos los días',
        )
        self.solicitud = SolicitudServicio.objects.create(
            cliente=self.cliente,
            profesional=self.perfil,
            servicio='Reparar un grifo',
            descripcion='El grifo gotea.',
            ubicacion='Bogotá',
            fecha_solicitada=timezone.now() + timedelta(days=1),
        )
        self.client_api = APIClient()
        self.url = '/api/usuarios/notificaciones/'

    def test_notificacion_persistida_incluye_titulo_destino_y_solo_la_ve_su_dueno(self):
        self.client_api.force_authenticate(user=self.cliente)
        respuesta = self.client_api.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data, [])

        self.client_api.force_authenticate(user=self.profesional)
        self.client_api.post('/api/usuarios/solicitudes/', {
            'profesional': self.perfil.id,
            'servicio': 'Reparar una ducha',
            'descripcion': 'Pierde agua.',
            'ubicacion': 'Bogotá',
            'fecha_solicitada': (timezone.now() + timedelta(days=2)).isoformat(),
        }, format='json')
        # Las cuentas profesionales no pueden enviar solicitudes a otros profesionales.
        self.assertEqual(Notificacion.objects.count(), 0)

        self.client_api.force_authenticate(user=self.cliente)
        creada = self.client_api.post('/api/usuarios/solicitudes/', {
            'profesional': self.perfil.id,
            'servicio': 'Reparar una ducha',
            'descripcion': 'Pierde agua.',
            'ubicacion': 'Bogotá',
            'fecha_solicitada': (timezone.now() + timedelta(days=2)).isoformat(),
        }, format='json')
        self.assertEqual(creada.status_code, 201)

        self.client_api.force_authenticate(user=self.profesional)
        notificaciones = self.client_api.get(self.url)
        self.assertEqual(len(notificaciones.data), 1)
        self.assertEqual(notificaciones.data[0]['titulo'], 'Nueva solicitud de servicio')
        self.assertEqual(notificaciones.data[0]['destino'], Notificacion.Destino.SOLICITUDES)

        self.client_api.force_authenticate(user=self.otro)
        self.assertEqual(self.client_api.get(self.url).data, [])

    def test_preferencia_desactivada_impide_generar_el_aviso_de_ese_tipo(self):
        self.client_api.force_authenticate(user=self.profesional)
        preferencias = self.client_api.get(self.url + 'preferencias/')
        self.assertEqual(preferencias.status_code, 200)
        self.assertTrue(next(
            item['activada'] for item in preferencias.data['preferencias']
            if item['tipo'] == Notificacion.Tipo.NUEVA_SOLICITUD
        ))
        actualizadas = self.client_api.patch(
            self.url + 'preferencias/',
            {'preferencias': {Notificacion.Tipo.NUEVA_SOLICITUD: False}},
            format='json',
        )
        self.assertEqual(actualizadas.status_code, 200)
        self.assertFalse(PreferenciaNotificacion.objects.get(
            usuario=self.profesional,
            tipo=Notificacion.Tipo.NUEVA_SOLICITUD,
        ).activada)

        self.client_api.force_authenticate(user=self.cliente)
        creada = self.client_api.post('/api/usuarios/solicitudes/', {
            'profesional': self.perfil.id,
            'servicio': 'Reparar una ducha',
            'descripcion': 'Pierde agua.',
            'ubicacion': 'Bogotá',
            'fecha_solicitada': (timezone.now() + timedelta(days=2)).isoformat(),
        }, format='json')
        self.assertEqual(creada.status_code, 201)
        self.assertEqual(Notificacion.objects.count(), 0)

    def test_transiciones_validas_generan_notificacion_y_otras_se_rechazan(self):
        self.client_api.force_authenticate(user=self.profesional)
        aceptada = self.client_api.patch(
            f'/api/usuarios/solicitudes/{self.solicitud.id}/',
            {'estado': SolicitudServicio.Estado.ACEPTADA},
            format='json',
        )
        self.assertEqual(aceptada.status_code, 200)
        self.assertEqual(aceptada.data['estado'], SolicitudServicio.Estado.ACEPTADA)
        aviso_cliente = Notificacion.objects.get(usuario=self.cliente)
        self.assertEqual(aviso_cliente.tipo, Notificacion.Tipo.SOLICITUD_ACEPTADA)

        no_permitida = self.client_api.patch(
            f'/api/usuarios/solicitudes/{self.solicitud.id}/',
            {'estado': SolicitudServicio.Estado.PENDIENTE},
            format='json',
        )
        self.assertEqual(no_permitida.status_code, 400)

        self.client_api.force_authenticate(user=self.otro)
        ajena = self.client_api.patch(
            f'/api/usuarios/solicitudes/{self.solicitud.id}/',
            {'estado': SolicitudServicio.Estado.CANCELADA},
            format='json',
        )
        self.assertEqual(ajena.status_code, 403)

    def test_rechaza_tipos_y_valores_de_preferencia_invalidos(self):
        self.client_api.force_authenticate(user=self.cliente)
        desconocido = self.client_api.patch(
            self.url + 'preferencias/',
            {'preferencias': {'tipo_inventado': False}},
            format='json',
        )
        valor_invalido = self.client_api.patch(
            self.url + 'preferencias/',
            {'preferencias': {Notificacion.Tipo.NUEVA_RESENA: 'no'}},
            format='json',
        )
        self.assertEqual(desconocido.status_code, 400)
        self.assertEqual(valor_invalido.status_code, 400)


class ChatDirectoTests(TestCase):
    def setUp(self):
        self.cliente = Usuario.objects.create_user(email='chat-cliente@example.com', password='ClaveSegura!2026')
        self.trabajador = Usuario.objects.create_user(email='chat-pro@example.com', password='ClaveSegura!2026', es_trabajador=True)
        self.ajeno = Usuario.objects.create_user(email='chat-otro@example.com', password='ClaveSegura!2026')
        self.perfil = PerfilProfesional.objects.create(
            usuario=self.trabajador, categoria='hogar', oficio='Plomero', servicios='Reparaciones',
            descripcion='Servicios de plomería', ubicacion='Bogotá', disponibilidad='Diaria',
        )
        self.api = APIClient()

    def test_cliente_inicia_trabajador_responde_y_ajeno_no_puede_leer(self):
        self.api.force_authenticate(user=self.cliente)
        inicio = self.api.post('/api/usuarios/conversaciones/', {'profesional': self.perfil.id}, format='json')
        self.assertEqual(inicio.status_code, 200)
        conversacion_id = inicio.data['id']
        self.assertEqual(Conversacion.objects.count(), 1)
        # Abrir el mismo perfil reutiliza la conversación existente.
        self.assertEqual(self.api.post('/api/usuarios/conversaciones/', {'profesional': self.perfil.id}, format='json').data['id'], conversacion_id)

        self.api.force_authenticate(user=self.cliente)
        perfil_cliente = self.api.patch('/api/usuarios/perfil/', {'first_name': 'María'}, format='json')
        self.assertEqual(perfil_cliente.status_code, 200)
        self.assertEqual(perfil_cliente.data['first_name'], 'María')
        enviado = self.api.post(f'/api/usuarios/conversaciones/{conversacion_id}/mensajes/', {'contenido': 'Hola, necesito reparar una fuga.'}, format='json')
        self.assertEqual(enviado.status_code, 201)
        aviso = Notificacion.objects.get(usuario=self.trabajador, tipo=Notificacion.Tipo.MENSAJE_NUEVO)
        self.assertEqual(aviso.destino, Notificacion.Destino.CHAT)
        self.assertEqual(aviso.conversacion_id, conversacion_id)
        self.api.force_authenticate(user=self.trabajador)
        respuesta = self.api.post(f'/api/usuarios/conversaciones/{conversacion_id}/mensajes/', {'contenido': 'Hola, puedo ayudarte.'}, format='json')
        self.assertEqual(respuesta.status_code, 201)
        mensajes = self.api.get(f'/api/usuarios/conversaciones/{conversacion_id}/mensajes/')
        self.assertEqual(len(mensajes.data), 2)

        self.api.force_authenticate(user=self.ajeno)
        prohibida = self.api.get(f'/api/usuarios/conversaciones/{conversacion_id}/mensajes/')
        self.assertEqual(prohibida.status_code, 403)


class PanelAdministracionTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_superuser(email='admin-panel@example.com', password='ClaveSegura!2026', first_name='Admin', last_name='ServiApp')
        self.staff = Usuario.objects.create_user(email='staff-panel@example.com', password='ClaveSegura!2026', is_staff=True)
        self.cliente = Usuario.objects.create_user(email='cliente-panel@example.com', password='ClaveSegura!2026')
        self.pro = Usuario.objects.create_user(email='pro-panel@example.com', password='ClaveSegura!2026', es_trabajador=True)
        self.perfil = PerfilProfesional.objects.create(
            usuario=self.pro, categoria='hogar', oficio='Electricista', servicios='Instalaciones',
            descripcion='Servicio residencial', ubicacion='Bogotá', disponibilidad='Lunes a viernes',
        )
        self.api = APIClient()
        self.url = '/api/usuarios/administracion/'

    def test_admin_ve_estadisticas_y_suspenda_cuenta(self):
        self.api.force_authenticate(user=self.admin)
        panel = self.api.get(self.url)
        self.assertEqual(panel.status_code, 200)
        self.assertEqual(panel.data['resumen']['clientes'], 3)
        self.assertEqual(panel.data['resumen']['profesionales'], 1)
        self.assertIn('crecimiento', panel.data)
        respuesta = self.api.patch(f'{self.url}usuarios/{self.pro.id}/', {'is_active': False}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.pro.refresh_from_db()
        self.assertFalse(self.pro.is_active)

    def test_cuenta_normal_no_puede_consultar_o_modificar_el_panel(self):
        self.api.force_authenticate(user=self.cliente)
        panel = self.api.get(self.url)
        cambio = self.api.patch(f'{self.url}usuarios/{self.pro.id}/', {'is_active': False}, format='json')
        self.assertEqual(panel.status_code, 403)
        self.assertEqual(cambio.status_code, 403)

    def test_admin_edita_perfil_y_se_registra_cambio(self):
        self.api.force_authenticate(user=self.admin)
        respuesta = self.api.patch(
            f'{self.url}usuarios/{self.pro.id}/',
            {'perfil': {'oficio': 'Técnico eléctrico'}}, format='json',
        )
        self.assertEqual(respuesta.status_code, 200)
        self.perfil.refresh_from_db()
        self.assertEqual(self.perfil.oficio, 'Técnico eléctrico')
        self.assertIn('auditoria', self.api.get(self.url).data)


class CasosSolicitudTests(TestCase):
    def setUp(self):
        self.cliente = Usuario.objects.create_user(email='caso-cliente@example.com', password='ClaveSegura!2026')
        self.otro = Usuario.objects.create_user(email='caso-otro@example.com', password='ClaveSegura!2026')
        self.pro = Usuario.objects.create_user(email='caso-pro@example.com', password='ClaveSegura!2026', es_trabajador=True)
        self.admin = Usuario.objects.create_superuser(email='caso-admin@example.com', password='ClaveSegura!2026')
        self.perfil = PerfilProfesional.objects.create(
            usuario=self.pro, categoria='hogar', oficio='Plomero', servicios='Reparaciones',
            descripcion='Servicio de plomería', ubicacion='Bogotá', disponibilidad='Diaria',
        )
        self.solicitud = SolicitudServicio.objects.create(
            cliente=self.cliente, profesional=self.perfil, servicio='Reparar fuga',
            descripcion='Fuga en cocina', ubicacion='Bogotá',
            fecha_solicitada=timezone.now() + timedelta(days=1),
        )
        self.api = APIClient()
        self.url = '/api/usuarios/casos/'

    def test_participantes_crean_y_consultan_casos_y_terceros_no(self):
        self.api.force_authenticate(user=self.cliente)
        respuesta = self.api.post(self.url, {
            'solicitud': self.solicitud.id, 'tipo': 'disputa', 'motivo': 'Trabajo pendiente',
            'descripcion': 'El problema todavía sigue.',
        }, format='json')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.data['estado'], CasoSolicitud.Estado.ABIERTO)
        caso_id = respuesta.data['id']
        self.assertEqual(HistorialCasoSolicitud.objects.filter(caso_id=caso_id).count(), 1)

        self.api.force_authenticate(user=self.otro)
        self.assertEqual(self.api.get(self.url).data, [])
        prohibido = self.api.post(self.url, {
            'solicitud': self.solicitud.id, 'tipo': 'reporte', 'motivo': 'Ajeno', 'descripcion': 'No participé.',
        }, format='json')
        self.assertEqual(prohibido.status_code, 400)

    def test_solo_administrador_gestiona_y_queda_historial_con_aviso(self):
        caso = CasoSolicitud.objects.create(
            solicitud=self.solicitud, creado_por=self.cliente, tipo='reporte',
            motivo='Conducta', descripcion='Necesitamos revisar esta situación.',
        )
        self.api.force_authenticate(user=self.pro)
        prohibido = self.api.patch(f'{self.url}{caso.id}/', {'estado': 'en_revision'}, format='json')
        self.assertEqual(prohibido.status_code, 403)

        self.api.force_authenticate(user=self.admin)
        actualizado = self.api.patch(f'{self.url}{caso.id}/', {
            'estado': 'resuelto', 'resolucion': 'Se revisó la información y se contactó a las partes.',
        }, format='json')
        self.assertEqual(actualizado.status_code, 200)
        self.assertEqual(HistorialCasoSolicitud.objects.filter(caso=caso).count(), 1)
        self.assertTrue(Notificacion.objects.filter(usuario=self.cliente, solicitud=self.solicitud, tipo=Notificacion.Tipo.REPORTE_GESTIONADO).exists())
        self.assertTrue(Notificacion.objects.filter(usuario=self.pro, solicitud=self.solicitud, tipo=Notificacion.Tipo.REPORTE_GESTIONADO).exists())

    def test_no_se_cierra_sin_resolucion(self):
        caso = CasoSolicitud.objects.create(
            solicitud=self.solicitud, creado_por=self.cliente, tipo='reporte',
            motivo='Problema', descripcion='Detalle del problema.',
        )
        self.api.force_authenticate(user=self.admin)
        respuesta = self.api.patch(f'{self.url}{caso.id}/', {'estado': 'rechazado'}, format='json')
        self.assertEqual(respuesta.status_code, 400)


class ResenasReputacionTests(TestCase):
    def setUp(self):
        self.cliente = Usuario.objects.create_user(email='review-client@example.com', password='ClaveSegura!2026', first_name='María', last_name='Torres')
        self.otro_cliente = Usuario.objects.create_user(email='review-other@example.com', password='ClaveSegura!2026')
        self.pro = Usuario.objects.create_user(email='review-pro@example.com', password='ClaveSegura!2026', es_trabajador=True, first_name='Luis')
        self.perfil = PerfilProfesional.objects.create(
            usuario=self.pro, categoria='hogar', oficio='Plomero', servicios='Reparaciones',
            descripcion='Plomería residencial', ubicacion='Bogotá', disponibilidad='Todos los días',
        )
        self.completada = SolicitudServicio.objects.create(
            cliente=self.cliente, profesional=self.perfil, servicio='Reparar tubería',
            descripcion='Fuga de agua', ubicacion='Bogotá',
            fecha_solicitada=timezone.now() + timedelta(days=1), estado=SolicitudServicio.Estado.COMPLETADA,
        )
        self.pendiente = SolicitudServicio.objects.create(
            cliente=self.cliente, profesional=self.perfil, servicio='Instalar grifo',
            descripcion='Instalación', ubicacion='Bogotá',
            fecha_solicitada=timezone.now() + timedelta(days=2), estado=SolicitudServicio.Estado.PENDIENTE,
        )
        self.api = APIClient()
        self.url = '/api/usuarios/resenas/'

    def test_cliente_puede_reseñar_solo_su_solicitud_completada_y_recibe_reputacion(self):
        self.api.force_authenticate(user=self.cliente)
        respuesta = self.api.post(self.url, {
            'solicitud': self.completada.id, 'calificacion': 5, 'comentario': 'Excelente servicio.'
        }, format='json')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(Resena.objects.count(), 1)
        aviso = Notificacion.objects.get(usuario=self.pro, tipo=Notificacion.Tipo.NUEVA_RESENA)
        self.assertEqual(aviso.solicitud_id, self.completada.id)

        duplicada = self.api.post(self.url, {
            'solicitud': self.completada.id, 'calificacion': 4, 'comentario': 'Otra opinión'
        }, format='json')
        pendiente = self.api.post(self.url, {
            'solicitud': self.pendiente.id, 'calificacion': 4
        }, format='json')
        self.assertEqual(duplicada.status_code, 400)
        self.assertEqual(pendiente.status_code, 400)

        publico = self.api.get(f'/api/usuarios/profesionales/{self.perfil.id}/')
        self.assertEqual(publico.status_code, 200)
        self.assertEqual(publico.data['promedio_calificacion'], 5.0)
        self.assertEqual(publico.data['cantidad_resenas'], 1)
        self.assertEqual(len(publico.data['resenas']), 1)

    def test_bloquea_profesional_terceros_y_calificacion_fuera_de_rango(self):
        self.api.force_authenticate(user=self.otro_cliente)
        ajena = self.api.post(self.url, {'solicitud': self.completada.id, 'calificacion': 5}, format='json')
        self.assertEqual(ajena.status_code, 403)

        self.api.force_authenticate(user=self.pro)
        profesional = self.api.post(self.url, {'solicitud': self.completada.id, 'calificacion': 5}, format='json')
        self.assertEqual(profesional.status_code, 403)

        self.api.force_authenticate(user=self.cliente)
        fuera_rango = self.api.post(self.url, {'solicitud': self.completada.id, 'calificacion': 6}, format='json')
        self.assertEqual(fuera_rango.status_code, 400)

    def test_cliente_puede_calificar_directamente_sin_solicitud(self):
        self.api.force_authenticate(user=self.cliente)
        legacy = self.api.post(self.url, {
            'solicitud': self.completada.id, 'calificacion': 5,
            'comentario': 'Buen servicio solicitado.',
        }, format='json')
        self.assertEqual(legacy.status_code, 201)

        self.api.force_authenticate(user=self.otro_cliente)
        respuesta = self.api.post(self.url, {
            'profesional': self.perfil.id, 'calificacion': 4,
            'comentario': 'Muy buen trabajo.',
        }, format='json')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(ValoracionProfesional.objects.count(), 1)
        self.assertEqual(Resena.objects.count(), 1)
        self.assertTrue(Notificacion.objects.filter(
            usuario=self.pro, tipo=Notificacion.Tipo.NUEVA_RESENA, solicitud__isnull=True,
        ).exists())

        publico = self.api.get(f'/api/usuarios/profesionales/{self.perfil.id}/')
        self.assertEqual(publico.status_code, 200)
        self.assertEqual(publico.data['promedio_calificacion'], 4.5)
        self.assertEqual(publico.data['cantidad_resenas'], 2)
        self.assertIn('Cliente ServiApp', [resena['cliente'] for resena in publico.data['resenas']])
        self.assertTrue(publico.data['ya_califique'])

    def test_no_permite_dos_calificaciones_directas_de_la_misma_persona(self):
        self.api.force_authenticate(user=self.otro_cliente)
        datos = {'profesional': self.perfil.id, 'calificacion': 5, 'comentario': 'Excelente.'}
        self.assertEqual(self.api.post(self.url, datos, format='json').status_code, 201)
        duplicada = self.api.post(self.url, datos, format='json')
        self.assertEqual(duplicada.status_code, 400)
        self.assertEqual(ValoracionProfesional.objects.count(), 1)

    def test_no_permite_que_profesionales_califiquen_ni_autocalificacion(self):
        self.api.force_authenticate(user=self.pro)
        como_profesional = self.api.post(self.url, {
            'profesional': self.perfil.id, 'calificacion': 5,
        }, format='json')
        self.assertEqual(como_profesional.status_code, 403)

        self.api.force_authenticate(user=self.cliente)
        perfil_propio = PerfilProfesional.objects.create(
            usuario=self.cliente, categoria='hogar', oficio='Ayudante',
            servicios='Apoyo', descripcion='Perfil de prueba', ubicacion='Bogotá',
            disponibilidad='A convenir',
        )
        como_autor = self.api.post(self.url, {
            'profesional': perfil_propio.id, 'calificacion': 5,
        }, format='json')
        self.assertEqual(como_autor.status_code, 403)
