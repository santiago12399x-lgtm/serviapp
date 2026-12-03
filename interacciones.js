// Solicitudes de servicio, reseñas, notificaciones y fotos del portafolio.
const API_SOLICITUDES = API_USUARIOS + "solicitudes/";
const API_RESENAS = API_USUARIOS + "resenas/";
const API_NOTIFICACIONES = API_USUARIOS + "notificaciones/";
const API_TRABAJOS = API_USUARIOS + "perfil-profesional/trabajos/";
const API_CONVERSACIONES = API_USUARIOS + "conversaciones/";
let conversacionChatActiva = null;
let ultimoConteoAvisos = null;
let datosPanelAdmin = null;

let profesionalParaSolicitud = null;

function urlMediaServiApp(valor) {
    if (!valor) return "";
    try {
        return new URL(valor, API_USUARIOS).href;
    } catch (error) {
        return valor;
    }
}

function usuarioInteracciones() {
    return usuarioActualServiApp();
}

function crearNodo(tag, clase, texto) {
    const nodo = document.createElement(tag);
    if (clase) nodo.className = clase;
    if (texto !== undefined && texto !== null) nodo.textContent = texto;
    return nodo;
}

function crearTarjetaTrabajo(trabajo, permitirEliminar) {
    const tarjeta = crearNodo("article", "portfolio-item");
    const imagen = document.createElement("img");
    imagen.src = urlMediaServiApp(trabajo.foto);
    imagen.alt = trabajo.titulo || "Trabajo realizado por el profesional";
    imagen.loading = "lazy";
    tarjeta.appendChild(imagen);
    const cuerpo = crearNodo("div", "portfolio-item-body");
    cuerpo.appendChild(crearNodo("strong", "", trabajo.titulo));
    if (trabajo.descripcion) cuerpo.appendChild(crearNodo("p", "", trabajo.descripcion));
    tarjeta.appendChild(cuerpo);
    if (permitirEliminar) {
        const eliminar = crearNodo("button", "portfolio-delete", "Eliminar foto");
        eliminar.type = "button";
        eliminar.addEventListener("click", () => eliminarTrabajoProfesional(trabajo.id));
        tarjeta.appendChild(eliminar);
    }
    return tarjeta;
}

window.cargarTrabajosPropios = async function () {
    const grid = document.getElementById("portfolioOwnGrid");
    if (!grid || !sessionStorage.getItem("serviappAccessToken")) return;
    grid.replaceChildren(crearNodo("p", "worker-empty", "Cargando fotos…"));
    try {
        const respuesta = await solicitudAutenticada(API_TRABAJOS);
        if (!respuesta.ok) throw new Error("No se pudieron cargar las fotos.");
        const trabajos = await respuesta.json();
        grid.replaceChildren();
        if (!trabajos.length) {
            grid.appendChild(crearNodo("p", "worker-empty", "Todavía no has subido fotos de trabajos."));
            return;
        }
        trabajos.forEach((trabajo) => grid.appendChild(crearTarjetaTrabajo(trabajo, true)));
    } catch (error) {
        console.error(error);
        grid.replaceChildren(crearNodo("p", "worker-empty", "No se pudieron cargar tus fotos."));
    }
};

window.guardarTrabajoProfesional = async function (event) {
    event.preventDefault();
    const archivo = document.getElementById("portfolioPhoto").files[0];
    const feedback = document.getElementById("portfolioFeedback");
    const boton = document.getElementById("portfolioSave");
    if (!archivo) {
        feedback.textContent = "Selecciona una foto del trabajo.";
        return;
    }
    if (archivo.size > 5 * 1024 * 1024) {
        feedback.textContent = "La foto no puede superar 5 MB.";
        return;
    }

    const datos = new FormData();
    datos.append("titulo", document.getElementById("portfolioTitle").value.trim());
    datos.append("descripcion", document.getElementById("portfolioDescription").value.trim());
    datos.append("foto", archivo);
    boton.disabled = true;
    feedback.textContent = "Subiendo foto…";
    try {
        const respuesta = await solicitudAutenticada(API_TRABAJOS, { method: "POST", body: datos });
        const resultado = await respuesta.json().catch(() => ({}));
        if (!respuesta.ok) throw new Error(mensajeErrorApi(resultado, "No se pudo subir la foto."));
        document.getElementById("portfolioForm").reset();
        feedback.textContent = "Foto agregada a tu perfil.";
        await window.cargarTrabajosPropios();
        await cargarDirectorioProfesionales();
    } catch (error) {
        console.error(error);
        feedback.textContent = error.message || "No se pudo conectar con el servidor.";
    } finally {
        boton.disabled = false;
    }
};

async function eliminarTrabajoProfesional(id) {
    if (!window.confirm("¿Quieres eliminar esta foto del perfil?")) return;
    try {
        const respuesta = await solicitudAutenticada(API_TRABAJOS + encodeURIComponent(id) + "/", { method: "DELETE" });
        if (!respuesta.ok) throw new Error("No se pudo eliminar la foto.");
        await window.cargarTrabajosPropios();
        await cargarDirectorioProfesionales();
        mostrarMensaje("Foto eliminada.");
    } catch (error) {
        console.error(error);
        mostrarMensaje(error.message || "No se pudo conectar con el servidor.");
    }
}

window.solicitarServicioDesdePerfil = function (perfilId, nombre, oficio) {
    const usuario = usuarioInteracciones();
    if (!usuario) {
        mostrarMensaje("Inicia sesión con una cuenta de cliente para enviar una solicitud.");
        abrirLogin();
        return;
    }
    if (usuario.es_trabajador) {
        mostrarMensaje("Inicia sesión con una cuenta de cliente para solicitar un servicio.");
        return;
    }
    profesionalParaSolicitud = perfilId;
    document.getElementById("requestProfessionalName").textContent = "Solicitud para " + (nombre || "el profesional") + ".";
    document.getElementById("requestService").value = oficio || "";
    document.getElementById("requestFeedback").textContent = "";
    const fecha = document.getElementById("requestDate");
    const fechaMinima = new Date(Date.now() + 60 * 1000);
    fecha.min = new Date(fechaMinima.getTime() - fechaMinima.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    document.getElementById("requestModal").classList.add("show");
};

window.cerrarSolicitud = function () {
    document.getElementById("requestModal").classList.remove("show");
};

window.enviarSolicitudServicio = async function (event) {
    event.preventDefault();
    const boton = document.getElementById("requestSubmit");
    const feedback = document.getElementById("requestFeedback");
    boton.disabled = true;
    feedback.textContent = "Enviando solicitud…";
    const fechaLocal = document.getElementById("requestDate").value;
    const datos = {
        profesional: profesionalParaSolicitud,
        servicio: document.getElementById("requestService").value.trim(),
        descripcion: document.getElementById("requestDescription").value.trim(),
        ubicacion: document.getElementById("requestLocation").value.trim(),
        fecha_solicitada: new Date(fechaLocal).toISOString()
    };
    try {
        const respuesta = await solicitudAutenticada(API_SOLICITUDES, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(datos)
        });
        const resultado = await respuesta.json().catch(() => ({}));
        if (!respuesta.ok) throw new Error(mensajeErrorApi(resultado, "No se pudo enviar la solicitud."));
        document.getElementById("requestForm").reset();
        window.cerrarSolicitud();
        mostrarMensaje("Solicitud enviada al profesional.");
        await cargarContadorNotificaciones();
    } catch (error) {
        console.error(error);
        feedback.textContent = error.message || "No se pudo conectar con el servidor.";
    } finally {
        boton.disabled = false;
    }
};

function estadoSolicitudLabel(estado) {
    return {
        pendiente: "Pendiente",
        aceptada: "Aceptada",
        rechazada: "Rechazada",
        completada: "Completada",
        cancelada: "Cancelada"
    }[estado] || estado;
}

function botonAccionSolicitud(texto, clase, accion) {
    const boton = crearNodo("button", "btn " + clase, texto);
    boton.type = "button";
    boton.addEventListener("click", accion);
    return boton;
}

function crearTarjetaSolicitud(solicitud, esProfesional, casos = []) {
    const tarjeta = crearNodo("article", "dashboard-item");
    tarjeta.appendChild(crearNodo("strong", "", solicitud.servicio));
    tarjeta.appendChild(crearNodo("p", "", esProfesional
        ? "Cliente: " + solicitud.cliente_nombre
        : "Profesional: " + solicitud.profesional_nombre));
    tarjeta.appendChild(crearNodo("p", "", solicitud.descripcion));
    tarjeta.appendChild(crearNodo("p", "", "Ubicación: " + solicitud.ubicacion));
    tarjeta.appendChild(crearNodo("small", "", "Fecha solicitada: " + new Date(solicitud.fecha_solicitada).toLocaleString("es-CO")));
    const estado = crearNodo("span", "request-status status-" + solicitud.estado, estadoSolicitudLabel(solicitud.estado));
    estado.setAttribute("aria-label", "Estado de la solicitud: " + estadoSolicitudLabel(solicitud.estado));
    tarjeta.appendChild(estado);
    const casosSolicitud = casos.filter((caso) => Number(caso.solicitud) === Number(solicitud.id));
    casosSolicitud.forEach((caso) => {
        tarjeta.appendChild(crearNodo("p", "case-status-note", `${caso.tipo === "disputa" ? "Disputa" : "Reporte"}: ${caso.estado.replace("_", " ")} · ${caso.motivo}`));
        if (caso.resolucion) tarjeta.appendChild(crearNodo("p", "case-resolution-note", "Respuesta de administración: " + caso.resolucion));
    });
    const acciones = crearNodo("div", "dashboard-item-actions");
    acciones.appendChild(botonAccionSolicitud("Abrir mensajes", "btn-secondary", () => window.abrirBandejaChat()));
    if (!casosSolicitud.some((caso) => ["abierto", "en_revision"].includes(caso.estado))) {
        acciones.appendChild(botonAccionSolicitud("Reportar problema", "btn-secondary", () => abrirCasoSolicitud(solicitud.id, solicitud.servicio)));
    }

    if (esProfesional && solicitud.estado === "pendiente") {
        acciones.appendChild(botonAccionSolicitud("Aceptar", "btn-primary", () => cambiarEstadoSolicitud(solicitud.id, "aceptada")));
        acciones.appendChild(botonAccionSolicitud("Rechazar", "btn-secondary", () => cambiarEstadoSolicitud(solicitud.id, "rechazada")));
    } else if (esProfesional && solicitud.estado === "aceptada") {
        acciones.appendChild(botonAccionSolicitud("Marcar completada", "btn-primary", () => cambiarEstadoSolicitud(solicitud.id, "completada")));
    } else if (!esProfesional && ["pendiente", "aceptada"].includes(solicitud.estado)) {
        acciones.appendChild(botonAccionSolicitud("Cancelar solicitud", "btn-secondary", () => cambiarEstadoSolicitud(solicitud.id, "cancelada")));
    } else if (!esProfesional && solicitud.estado === "completada" && !solicitud.resena_publicada) {
        acciones.appendChild(botonAccionSolicitud("Calificar profesional", "btn-primary", () => abrirFormularioResena(solicitud.profesional)));
    }

    if (acciones.childElementCount) tarjeta.appendChild(acciones);
    return tarjeta;
}

window.abrirPanelSolicitudes = async function () {
    if (!usuarioInteracciones()) {
        abrirLogin();
        return;
    }
    document.getElementById("dashboardTitle").textContent = usuarioInteracciones().es_trabajador
        ? "Solicitudes recibidas"
        : "Mis solicitudes";
    document.getElementById("dashboardModal").classList.add("show");
    await cargarSolicitudes();
};

window.cerrarPanelSolicitudes = function () {
    document.getElementById("dashboardModal").classList.remove("show");
};

async function cargarSolicitudes() {
    const lista = document.getElementById("dashboardRequests");
    const feedback = document.getElementById("dashboardFeedback");
    lista.replaceChildren();
    feedback.textContent = "Cargando solicitudes…";
    try {
        const [respuesta, respuestaCasos] = await Promise.all([
            solicitudAutenticada(API_SOLICITUDES), solicitudAutenticada(API_USUARIOS + "casos/")
        ]);
        const solicitudes = await respuesta.json();
        const casos = respuestaCasos.ok ? await respuestaCasos.json() : [];
        if (!respuesta.ok) throw new Error("No se pudieron cargar las solicitudes.");
        if (solicitudes.length) feedback.textContent = "";
        else {
            feedback.textContent = "";
            const empty = crearNodo("div", "app-empty-state");
            empty.append(crearNodo("span", "empty-state-icon", "▤"), crearNodo("strong", "", "Aquí aparecerán tus solicitudes"), crearNodo("p", "", "Cuando un cliente solicite un servicio o envíes tu primera solicitud, podrás seguir el estado desde aquí."));
            lista.appendChild(empty);
        }
        solicitudes.forEach((solicitud) => lista.appendChild(crearTarjetaSolicitud(solicitud, usuarioInteracciones().es_trabajador, casos)));
    } catch (error) {
        console.error(error);
        feedback.textContent = error.message || "No se pudo conectar con el servidor.";
    }
}

async function cambiarEstadoSolicitud(id, estado) {
    try {
        const respuesta = await solicitudAutenticada(API_SOLICITUDES + encodeURIComponent(id) + "/", {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ estado: estado })
        });
        const resultado = await respuesta.json().catch(() => ({}));
        if (!respuesta.ok) throw new Error(mensajeErrorApi(resultado, "No se pudo actualizar la solicitud."));
        await cargarSolicitudes();
        await cargarContadorNotificaciones();
    } catch (error) {
        console.error(error);
        mostrarMensaje(error.message || "No se pudo conectar con el servidor.");
    }
}

window.abrirFormularioResena = function (profesionalId) {
    const usuario = usuarioInteracciones();
    if (!usuario) {
        abrirLogin();
        return;
    }
    if (usuario.es_trabajador) {
        mostrarMensaje("Solo las cuentas de cliente pueden calificar profesionales.");
        return;
    }
    document.getElementById("reviewForm").reset();
    document.getElementById("reviewProfessionalId").value = profesionalId;
    window.seleccionarCalificacion(0);
    document.getElementById("reviewFeedback").textContent = "";
    document.getElementById("reviewModal").classList.add("show");
};

window.seleccionarCalificacion = function (calificacion) {
    const valor = Math.max(0, Math.min(5, Number(calificacion) || 0));
    const input = document.getElementById("reviewRating");
    if (input) input.value = valor ? String(valor) : "";
    document.querySelectorAll(".rating-star-button").forEach((boton) => {
        const estrella = Number(boton.getAttribute("aria-label").match(/^\d+/)?.[0]);
        boton.textContent = estrella <= valor ? "★" : "☆";
        boton.setAttribute("aria-pressed", estrella === valor ? "true" : "false");
        boton.classList.toggle("selected", estrella <= valor);
    });
    const etiqueta = document.getElementById("reviewRatingLabel");
    const descripciones = ["", "Malo", "Regular", "Bueno", "Muy bueno", "Excelente"];
    if (etiqueta) etiqueta.textContent = valor ? `${valor} de 5 estrellas · ${descripciones[valor]}` : "Toca una estrella para calificar.";
};

window.cerrarResena = function () {
    document.getElementById("reviewModal").classList.remove("show");
};

window.enviarResena = async function (event) {
    event.preventDefault();
    const boton = document.getElementById("reviewSubmit");
    const feedback = document.getElementById("reviewFeedback");
    const calificacion = Number(document.getElementById("reviewRating").value);
    if (calificacion < 1 || calificacion > 5) {
        feedback.textContent = "Selecciona una calificación de una a cinco estrellas.";
        return;
    }
    boton.disabled = true;
    feedback.textContent = "Publicando reseña…";
    try {
        const respuesta = await solicitudAutenticada(API_RESENAS, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                profesional: document.getElementById("reviewProfessionalId").value,
                calificacion: calificacion,
                comentario: document.getElementById("reviewComment").value.trim()
            })
        });
        const resultado = await respuesta.json().catch(() => ({}));
        if (!respuesta.ok) throw new Error(mensajeErrorApi(resultado, "No se pudo publicar la reseña."));
        const profesionalId = document.getElementById("reviewProfessionalId").value;
        window.cerrarResena();
        await cargarSolicitudes();
        await cargarContadorNotificaciones();
        if (document.getElementById("profileModal").classList.contains("show")) {
            await window.verPerfilTrabajador(profesionalId);
        }
        mostrarMensaje("Gracias por compartir tu opinión sobre el profesional.");
    } catch (error) {
        console.error(error);
        feedback.textContent = error.message || "No se pudo conectar con el servidor.";
    } finally {
        boton.disabled = false;
    }
};

window.abrirNotificaciones = async function () {
    if (!usuarioInteracciones()) {
        abrirLogin();
        return;
    }
    document.getElementById("notificationsModal").classList.add("show");
    await Promise.all([cargarNotificaciones(), cargarPreferenciasNotificaciones()]);
};

window.cerrarNotificaciones = function () {
    document.getElementById("notificationsModal").classList.remove("show");
};

async function cargarNotificaciones() {
    const lista = document.getElementById("notificationsList");
    lista.replaceChildren(crearNodo("p", "worker-empty", "Cargando notificaciones…"));
    try {
        const respuesta = await solicitudAutenticada(API_NOTIFICACIONES);
        const notificaciones = await respuesta.json();
        if (!respuesta.ok) throw new Error("No se pudieron cargar las notificaciones.");
        lista.replaceChildren();
        if (!notificaciones.length) lista.appendChild(crearNodo("p", "worker-empty", "No tienes notificaciones."));
        notificaciones.forEach((notificacion) => {
            const tarjeta = crearNodo("article", "notification-item" + (notificacion.leida ? "" : " unread"));
            tarjeta.appendChild(crearNodo("strong", "notification-title", notificacion.titulo || "Notificación"));
            tarjeta.appendChild(crearNodo("p", "", notificacion.mensaje));
            tarjeta.appendChild(crearNodo("small", "", new Date(notificacion.creado).toLocaleString("es-CO")));
            if (notificacion.destino === "solicitudes") {
                tarjeta.appendChild(botonAccionSolicitud("Ver solicitudes", "btn-secondary", () => {
                    window.cerrarNotificaciones();
                    window.abrirPanelSolicitudes();
                }));
            } else if (notificacion.destino === "chat") {
                tarjeta.appendChild(botonAccionSolicitud("Responder mensaje", "btn-primary", () => {
                    window.cerrarNotificaciones();
                    window.abrirBandejaChat(notificacion.conversacion);
                }));
            } else if (notificacion.destino === "chat") {
                tarjeta.appendChild(botonAccionSolicitud("Abrir mensajes", "btn-secondary", () => {
                    window.cerrarNotificaciones();
                    window.abrirBandejaChat();
                }));
            }
            if (!notificacion.leida) {
                tarjeta.appendChild(botonAccionSolicitud("Marcar como leída", "btn-secondary", () => marcarNotificacionLeida(notificacion.id)));
            }
            lista.appendChild(tarjeta);
        });
        await cargarContadorNotificaciones(notificaciones);
    } catch (error) {
        console.error(error);
        lista.replaceChildren(crearNodo("p", "worker-empty", error.message || "No se pudieron cargar las notificaciones."));
    }
}

async function cargarPreferenciasNotificaciones() {
    const lista = document.getElementById("notificationPreferences");
    const feedback = document.getElementById("notificationPreferencesFeedback");
    if (!lista) return;
    lista.replaceChildren(crearNodo("p", "worker-empty", "Cargando preferencias…"));
    try {
        const respuesta = await solicitudAutenticada(API_NOTIFICACIONES + "preferencias/");
        const resultado = await respuesta.json();
        if (!respuesta.ok) throw new Error(mensajeErrorApi(resultado, "No se pudieron cargar las preferencias."));
        lista.replaceChildren();
        resultado.preferencias.forEach((preferencia) => {
            const etiqueta = crearNodo("label", "notification-preference");
            const control = document.createElement("input");
            control.type = "checkbox";
            control.checked = preferencia.activada;
            control.addEventListener("change", () => guardarPreferenciaNotificacion(preferencia.tipo, control));
            etiqueta.append(control, crearNodo("span", "", preferencia.nombre));
            lista.appendChild(etiqueta);
        });
        feedback.textContent = "Los cambios se guardan automáticamente.";
    } catch (error) {
        lista.replaceChildren();
        feedback.textContent = error.message || "No se pudieron cargar las preferencias.";
    }
}

async function guardarPreferenciaNotificacion(tipo, control) {
    const feedback = document.getElementById("notificationPreferencesFeedback");
    control.disabled = true;
    feedback.textContent = "Guardando preferencia…";
    try {
        const respuesta = await solicitudAutenticada(API_NOTIFICACIONES + "preferencias/", {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ preferencias: { [tipo]: control.checked } }),
        });
        const resultado = await respuesta.json();
        if (!respuesta.ok) throw new Error(mensajeErrorApi(resultado, "No se pudo guardar la preferencia."));
        feedback.textContent = "Preferencia guardada.";
    } catch (error) {
        control.checked = !control.checked;
        feedback.textContent = error.message || "No se pudo guardar la preferencia.";
    } finally {
        control.disabled = false;
    }
}

window.marcarTodasLeidas = async function () {
    try {
        const respuesta = await solicitudAutenticada(API_NOTIFICACIONES, { method: "POST" });
        if (!respuesta.ok) throw new Error("No se pudieron marcar las notificaciones.");
        await cargarNotificaciones();
    } catch (error) {
        console.error(error);
        mostrarMensaje(error.message || "No se pudo conectar con el servidor.");
    }
};

async function marcarNotificacionLeida(id) {
    try {
        const respuesta = await solicitudAutenticada(API_NOTIFICACIONES + encodeURIComponent(id) + "/", { method: "PATCH" });
        if (!respuesta.ok) throw new Error("No se pudo actualizar la notificación.");
        await cargarNotificaciones();
    } catch (error) {
        console.error(error);
        mostrarMensaje(error.message || "No se pudo conectar con el servidor.");
    }
}

window.cargarContadorNotificaciones = async function (datosPrevios) {
    const boton = document.getElementById("btnNotificaciones");
    const contador = document.getElementById("notificationCount");
    if (!usuarioInteracciones() || !sessionStorage.getItem("serviappAccessToken")) {
        boton.hidden = true;
        return;
    }
    try {
        const datos = datosPrevios || await (await solicitudAutenticada(API_NOTIFICACIONES)).json();
        const sinLeer = datos.filter((notificacion) => !notificacion.leida).length;
        if (ultimoConteoAvisos !== null && sinLeer > ultimoConteoAvisos) {
            const nuevoMensaje = datos.find((item) => !item.leida && item.tipo === "mensaje_nuevo");
            if (nuevoMensaje) mostrarMensaje("Nuevo mensaje: " + nuevoMensaje.mensaje);
        }
        ultimoConteoAvisos = sinLeer;
        boton.hidden = false;
        contador.hidden = !sinLeer;
        contador.textContent = String(sinLeer);
    } catch (error) {
        console.error(error);
    }
};

window.abrirBandejaChat = async function (seleccionarId = null) {
    if (!usuarioInteracciones()) { abrirLogin(); return; }
    document.getElementById("chatModal").classList.add("show");
    document.getElementById("chatForm").hidden = true;
    conversacionChatActiva = null;
    await cargarConversacionesChat(seleccionarId);
};

window.abrirChatConProfesional = async function (perfilId) {
    const usuario = usuarioInteracciones();
    if (!usuario) { abrirLogin(); return; }
    if (usuario.es_trabajador) { mostrarMensaje("Inicia sesión como cliente para contactar profesionales."); return; }
    try {
        const response = await solicitudAutenticada(API_CONVERSACIONES, {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ profesional: perfilId })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(mensajeErrorApi(data, "No se pudo abrir el chat."));
        document.getElementById("chatModal").classList.add("show");
        await cargarConversacionesChat();
        await seleccionarConversacionChat(data.id, data.profesional_nombre, data.foto_profesional);
    } catch (error) { mostrarMensaje(error.message || "No se pudo conectar con el servidor."); }
};

window.cerrarChat = function () { document.getElementById("chatModal").classList.remove("show"); };

async function cargarConversacionesChat(seleccionarId = null) {
    const lista = document.getElementById("chatConversations");
    lista.replaceChildren(crearNodo("p", "worker-empty", "Cargando conversaciones…"));
    try {
        const response = await solicitudAutenticada(API_CONVERSACIONES);
        const rows = await response.json();
        if (!response.ok) throw new Error("No se pudieron cargar las conversaciones.");
        lista.replaceChildren();
        if (!rows.length) lista.appendChild(crearNodo("p", "worker-empty", "Todavía no tienes conversaciones."));
        rows.forEach((row) => {
            const user = usuarioInteracciones();
            const nombre = user.es_trabajador ? row.cliente_nombre : row.profesional_nombre;
            const item = crearNodo("button", "chat-conversation");
            item.type = "button";
            const avatar = document.createElement("img");
            avatar.className = "chat-avatar";
            const fotoParticipante = user.es_trabajador ? row.foto_cliente : row.foto_profesional;
            avatar.src = urlMediaServiApp(fotoParticipante);
            avatar.alt = "";
            avatar.hidden = !fotoParticipante;
            item.append(avatar, crearNodo("span", "", nombre));
            item.addEventListener("click", () => seleccionarConversacionChat(row.id, nombre, fotoParticipante));
            lista.appendChild(item);
            if (Number(seleccionarId) === row.id) seleccionarConversacionChat(row.id, nombre, fotoParticipante);
        });
    } catch (error) { lista.replaceChildren(crearNodo("p", "worker-empty", error.message)); }
}

async function seleccionarConversacionChat(id, nombre, foto = "") {
    conversacionChatActiva = id;
    document.getElementById("chatTitle").textContent = nombre || "Conversación";
    const avatar = document.getElementById("chatAvatar");
    avatar.src = foto ? urlMediaServiApp(foto) : "";
    avatar.hidden = !foto;
    document.getElementById("chatForm").hidden = false;
    document.getElementById("chatFeedback").textContent = "";
    await cargarMensajesChat();
}

async function cargarMensajesChat() {
    if (!conversacionChatActiva) return;
    const panel = document.getElementById("chatMessages");
    try {
        const response = await solicitudAutenticada(API_CONVERSACIONES + conversacionChatActiva + "/mensajes/");
        const rows = await response.json();
        if (!response.ok) throw new Error("No se pudo abrir esta conversación.");
        panel.replaceChildren();
        rows.forEach((row) => {
            const bubble = crearNodo("article", row.remitente === usuarioInteracciones().id ? "chat-message mine" : "chat-message");
            if (row.remitente_foto) {
                const avatar = document.createElement("img");
                avatar.className = "chat-message-avatar";
                avatar.src = urlMediaServiApp(row.remitente_foto);
                avatar.alt = "Foto de " + row.remitente_nombre;
                bubble.appendChild(avatar);
            }
            bubble.appendChild(crearNodo("strong", "", row.remitente_nombre));
            bubble.appendChild(crearNodo("p", "", row.contenido));
            bubble.appendChild(crearNodo("small", "", new Date(row.creado).toLocaleString("es-CO")));
            panel.appendChild(bubble);
        });
        panel.scrollTop = panel.scrollHeight;
    } catch (error) { panel.replaceChildren(crearNodo("p", "worker-empty", error.message)); }
}

window.enviarMensajeChat = async function (event) {
    event.preventDefault();
    const input = document.getElementById("chatMessageInput");
    const feedback = document.getElementById("chatFeedback");
    if (!conversacionChatActiva || !input.value.trim()) return;
    try {
        const response = await solicitudAutenticada(API_CONVERSACIONES + conversacionChatActiva + "/mensajes/", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ contenido: input.value.trim() })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(mensajeErrorApi(data, "No se pudo enviar el mensaje."));
        input.value = ""; feedback.textContent = "";
        await cargarMensajesChat(); await cargarConversacionesChat(); await cargarContadorNotificaciones();
    } catch (error) { feedback.textContent = error.message || "No se pudo conectar con el servidor."; }
};

window.actualizarBotonesInteracciones = function (usuario) {
    const solicitudes = document.getElementById("btnSolicitudes");
    const notificaciones = document.getElementById("btnNotificaciones");
    const chat = document.getElementById("btnChat");
    const perfilCliente = document.getElementById("btnPerfilCliente");
    const admin = document.getElementById("btnAdminPanel");
    solicitudes.hidden = !usuario;
    notificaciones.hidden = !usuario;
    chat.hidden = !usuario;
    perfilCliente.hidden = !usuario || usuario.es_trabajador;
    admin.hidden = !usuario || !usuario.is_staff;
    if (usuario) window.cargarContadorNotificaciones();
};

window.abrirPanelAdministracion = async function () {
    if (!usuarioInteracciones()?.is_staff) { mostrarMensaje("No tienes permisos para abrir administración."); return; }
    document.getElementById("adminPanelModal").classList.add("show");
    await cargarPanelAdministracion();
};

window.cerrarPanelAdministracion = function () { document.getElementById("adminPanelModal").classList.remove("show"); };

async function cargarPanelAdministracion() {
    const feedback = document.getElementById("adminPanelFeedback");
    feedback.textContent = "Cargando información…";
    try {
        const response = await solicitudAutenticada(API_USUARIOS + "administracion/");
        const data = await response.json();
        if (!response.ok) throw new Error(mensajeErrorApi(data, "No tienes permisos para ver el panel."));
        datosPanelAdmin = data;
        feedback.textContent = "";
        renderizarResumenAdmin(data.resumen);
        renderizarCrecimientoAdmin(data.crecimiento || []);
        renderizarUsuariosAdmin(data.usuarios, data.perfiles);
        renderizarSolicitudesAdmin(data.solicitudes);
        renderizarCasosAdmin(data.casos || []);
        renderizarAuditoriaAdmin(data.auditoria || []);
    } catch (error) { feedback.textContent = error.message || "No se pudo conectar con el servidor."; }
}

function renderizarResumenAdmin(resumen) {
    const contenedor = document.getElementById("adminSummary");
    contenedor.replaceChildren();
    [["Clientes", resumen.clientes], ["Trabajadores", resumen.profesionales], ["Solicitudes", resumen.solicitudes], ["Reseñas", resumen.resenas], ["Casos abiertos", resumen.casos_abiertos || 0], ["Cuentas activas", resumen.activos], ["Suspendidas", resumen.suspendidos]].forEach(([label, value]) => {
        const card = crearNodo("article", "admin-stat");
        card.appendChild(crearNodo("strong", "", String(value)));
        card.appendChild(crearNodo("span", "", label));
        contenedor.appendChild(card);
    });
}

function renderizarCasosAdmin(casos) {
    const host = document.getElementById("adminCases");
    host.replaceChildren();
    if (!casos.length) {
        host.appendChild(crearNodo("p", "worker-empty", "No hay reportes ni disputas por revisar."));
        return;
    }
    casos.forEach((caso) => {
        const card = crearNodo("article", "admin-case-card");
        const heading = crearNodo("div", "admin-case-heading");
        heading.append(crearNodo("strong", "", `${caso.tipo === "disputa" ? "Disputa" : "Reporte"} · ${caso.solicitud_servicio}`), crearNodo("span", "admin-case-state", caso.estado.replace("_", " ")));
        card.appendChild(heading);
        card.appendChild(crearNodo("p", "", `${caso.motivo} · ${caso.creado_por_nombre}`));
        card.appendChild(crearNodo("p", "", caso.descripcion));
        if (caso.evidencia) {
            const link = document.createElement("a"); link.href = urlMediaServiApp(caso.evidencia); link.target = "_blank"; link.rel = "noopener"; link.textContent = "Ver evidencia"; card.appendChild(link);
        }
        const status = document.createElement("select");
        [["abierto", "Abierto"], ["en_revision", "En revisión"], ["resuelto", "Resuelto"], ["rechazado", "Rechazado"]].forEach(([value, label]) => { const option = document.createElement("option"); option.value = value; option.textContent = label; option.selected = caso.estado === value; status.appendChild(option); });
        const resolution = document.createElement("textarea"); resolution.rows = 2; resolution.maxLength = 2000; resolution.placeholder = "Escribe la nota o resolución para las partes"; resolution.value = caso.resolucion || "";
        const save = botonAccionSolicitud("Guardar gestión", "btn-primary", () => gestionarCasoAdmin(caso.id, status.value, resolution.value));
        const controls = crearNodo("div", "admin-case-controls"); controls.append(status, resolution, save); card.appendChild(controls);
        const history = crearNodo("details", "admin-case-history"); history.appendChild(crearNodo("summary", "", `Historial (${caso.historial.length})`));
        caso.historial.forEach((event) => history.appendChild(crearNodo("p", "", `${new Date(event.creado).toLocaleString("es-CO")} · ${event.actor}: ${event.estado_anterior || "nuevo"} → ${event.estado_nuevo}${event.nota ? " · " + event.nota : ""}`)));
        card.appendChild(history); host.appendChild(card);
    });
}

async function gestionarCasoAdmin(id, estado, resolucion) {
    const feedback = document.getElementById("adminPanelFeedback");
    try {
        const response = await solicitudAutenticada(API_USUARIOS + "casos/" + encodeURIComponent(id) + "/", {
            method: "PATCH", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ estado, resolucion: resolucion.trim() })
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(mensajeErrorApi(data, "No se pudo guardar la gestión."));
        await cargarPanelAdministracion();
        feedback.textContent = "Caso actualizado; se notificó a los participantes.";
    } catch (error) { feedback.textContent = error.message || "No se pudo conectar con el servidor."; }
}

window.abrirCasoSolicitud = function (id, servicio) {
    if (!usuarioInteracciones()) { abrirLogin(); return; }
    document.getElementById("caseForm").reset();
    document.getElementById("caseRequestId").value = id;
    document.getElementById("caseRequestLabel").textContent = `Solicitud: ${servicio}`;
    document.getElementById("caseFeedback").textContent = "";
    document.getElementById("caseModal").classList.add("show");
};

window.cerrarCasoSolicitud = function () { document.getElementById("caseModal").classList.remove("show"); };

window.enviarCasoSolicitud = async function (event) {
    event.preventDefault();
    const file = document.getElementById("caseEvidence").files[0];
    const feedback = document.getElementById("caseFeedback");
    const button = document.getElementById("caseSubmit");
    if (file && file.size > 5 * 1024 * 1024) { feedback.textContent = "La evidencia no puede superar 5 MB."; return; }
    const form = new FormData();
    form.append("solicitud", document.getElementById("caseRequestId").value);
    form.append("tipo", document.getElementById("caseType").value);
    form.append("motivo", document.getElementById("caseReason").value.trim());
    form.append("descripcion", document.getElementById("caseDescription").value.trim());
    if (file) form.append("evidencia", file);
    button.disabled = true; feedback.textContent = "Enviando caso…";
    try {
        const response = await solicitudAutenticada(API_USUARIOS + "casos/", { method: "POST", body: form });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(mensajeErrorApi(data, "No se pudo enviar el caso."));
        window.cerrarCasoSolicitud();
        mostrarMensaje("Caso enviado. Administración revisará la información.");
        await cargarSolicitudes();
    } catch (error) { feedback.textContent = error.message || "No se pudo conectar con el servidor."; }
    finally { button.disabled = false; }
};

function renderizarCrecimientoAdmin(series) {
    const root = document.getElementById("adminGrowthChart");
    root.replaceChildren();
    const meses = [];
    const hoy = new Date();
    for (let i = 11; i >= 0; i--) {
        const fecha = new Date(hoy.getFullYear(), hoy.getMonth() - i, 1);
        meses.push(fecha.toISOString().slice(0, 7));
    }
    const resumen = new Map();
    series.forEach((item) => {
        const row = resumen.get(item.mes) || { clientes: 0, trabajadores: 0 };
        if (item.trabajador) row.trabajadores += item.total;
        else row.clientes += item.total;
        resumen.set(item.mes, row);
    });
    const max = Math.max(1, ...meses.map((m) => { const v = resumen.get(m) || {}; return (v.clientes || 0) + (v.trabajadores || 0); }));
    meses.forEach((mes) => {
        const values = resumen.get(mes) || { clientes: 0, trabajadores: 0 };
        const grupo = crearNodo("div", "admin-month");
        const barra = crearNodo("div", "admin-month-bars");
        barra.title = `${values.clientes} clientes, ${values.trabajadores} trabajadores`;
        const clientes = crearNodo("span", "admin-bar-clients");
        clientes.style.height = `${Math.max(values.clientes ? 4 : 0, values.clientes / max * 100)}%`;
        const trabajadores = crearNodo("span", "admin-bar-workers");
        trabajadores.style.height = `${Math.max(values.trabajadores ? 4 : 0, values.trabajadores / max * 100)}%`;
        barra.append(clientes, trabajadores);
        grupo.append(barra, crearNodo("small", "", new Date(`${mes}-01T12:00:00`).toLocaleDateString("es-CO", { month: "short" })));
        root.appendChild(grupo);
    });
}

function renderizarUsuariosAdmin(usuarios, perfiles) {
    const host = document.getElementById("adminUsers");
    const perfilPorUsuario = new Map(perfiles.map((p) => [p.usuario_id, p]));
    const table = document.createElement("table");
    table.className = "admin-table";
    const head = document.createElement("thead");
    const rowHead = document.createElement("tr");
    ["Cuenta", "Tipo", "Perfil profesional", "Estado", "Acción"].forEach((label) => rowHead.appendChild(crearNodo("th", "", label)));
    head.appendChild(rowHead); table.appendChild(head);
    const body = document.createElement("tbody");
    usuarios.forEach((user) => {
        const perfil = perfilPorUsuario.get(user.id);
        const row = document.createElement("tr");
        row.dataset.search = [user.email, user.first_name, user.last_name, perfil?.oficio, perfil?.ubicacion].join(" ").toLowerCase();
        const account = document.createElement("td");
        account.appendChild(crearNodo("strong", "", [user.first_name, user.last_name].filter(Boolean).join(" ") || user.email));
        account.appendChild(crearNodo("small", "admin-muted", user.email)); row.appendChild(account);
        row.appendChild(crearNodo("td", "", user.es_trabajador ? "Profesional" : "Cliente"));
        const profileCell = document.createElement("td");
        if (perfil) {
            if (perfil.foto) { const img = document.createElement("img"); img.className = "admin-avatar"; img.src = urlMediaServiApp(perfil.foto); img.alt = ""; profileCell.appendChild(img); }
            profileCell.appendChild(crearNodo("span", "", perfil.oficio + " · " + perfil.ubicacion));
        } else profileCell.textContent = user.es_trabajador ? "Sin perfil" : "—";
        row.appendChild(profileCell);
        row.appendChild(crearNodo("td", "", user.is_active ? "Activo" : "Suspendido"));
        const action = document.createElement("td");
        if (perfil && !user.is_superuser) action.appendChild(botonAccionSolicitud("Editar perfil", "btn-secondary", () => editarPerfilAdmin(user.id, perfil)));
        if (!user.is_staff) action.appendChild(botonAccionSolicitud(user.is_active ? "Suspender" : "Reactivar", user.is_active ? "btn-secondary" : "btn-primary", () => cambiarEstadoCuentaAdmin(user.id, !user.is_active)));
        else if (!perfil) action.textContent = "Administración";
        row.appendChild(action); body.appendChild(row);
    });
    table.appendChild(body); host.replaceChildren(table);
}

function renderizarSolicitudesAdmin(solicitudes) {
    const host = document.getElementById("adminRequests");
    const table = document.createElement("table"); table.className = "admin-table";
    const head = document.createElement("thead"); const tr = document.createElement("tr");
    ["Servicio", "Cliente", "Profesional", "Estado", "Fecha"].forEach((x) => tr.appendChild(crearNodo("th", "", x)));
    head.appendChild(tr); table.appendChild(head);
    const body = document.createElement("tbody");
    solicitudes.forEach((s) => {
        const row = document.createElement("tr");
        [s.servicio, s.cliente, s.profesional, s.estado, new Date(s.creado).toLocaleDateString("es-CO")].forEach((x) => row.appendChild(crearNodo("td", "", String(x))));
        body.appendChild(row);
    });
    table.appendChild(body);
    host.replaceChildren(table);
    if (!solicitudes.length) host.appendChild(crearNodo("p", "worker-empty", "Todavía no hay solicitudes."));
}

function renderizarAuditoriaAdmin(eventos) {
    const host = document.getElementById("adminAudit");
    if (!eventos.length) { host.replaceChildren(crearNodo("p", "worker-empty", "Aún no hay cambios administrativos registrados.")); return; }
    const table = document.createElement("table"); table.className = "admin-table";
    const head = document.createElement("thead"); const tr = document.createElement("tr");
    ["Fecha", "Administrador", "Cuenta", "Cambio"].forEach((label) => tr.appendChild(crearNodo("th", "", label)));
    head.appendChild(tr); table.appendChild(head);
    const body = document.createElement("tbody");
    eventos.forEach((item) => {
        const row = document.createElement("tr");
        [new Date(item.fecha).toLocaleString("es-CO"), item.administrador, item.usuario, item.cambio].forEach((value) => row.appendChild(crearNodo("td", "", value)));
        body.appendChild(row);
    });
    table.appendChild(body); host.replaceChildren(table);
}

window.filtrarAdminUsuarios = function () {
    const query = document.getElementById("adminSearch").value.trim().toLowerCase();
    document.querySelectorAll("#adminUsers tbody tr").forEach((row) => { row.hidden = !row.dataset.search.includes(query); });
};

async function cambiarEstadoCuentaAdmin(id, isActive) {
    const action = isActive ? "reactivar" : "suspender";
    if (!window.confirm("¿Quieres " + action + " esta cuenta?")) return;
    try {
        const response = await solicitudAutenticada(API_USUARIOS + "administracion/usuarios/" + id + "/", { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ is_active: isActive }) });
        const data = await response.json();
        if (!response.ok) throw new Error(mensajeErrorApi(data, "No se pudo actualizar la cuenta."));
        mostrarMensaje("Cuenta " + (isActive ? "reactivada." : "suspendida."));
        await cargarPanelAdministracion();
    } catch (error) { document.getElementById("adminPanelFeedback").textContent = error.message || "No se pudo conectar con el servidor."; }
}

async function editarPerfilAdmin(usuarioId, perfil) {
    const oficio = window.prompt("Oficio del profesional:", perfil.oficio);
    if (oficio === null) return;
    const ubicacion = window.prompt("Ubicación:", perfil.ubicacion);
    if (ubicacion === null) return;
    try {
        const response = await solicitudAutenticada(API_USUARIOS + "administracion/usuarios/" + usuarioId + "/", {
            method: "PATCH", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ perfil: { oficio: oficio.trim(), ubicacion: ubicacion.trim() } })
        });
        const result = await response.json();
        if (!response.ok) throw new Error(mensajeErrorApi(result, "No se pudo actualizar el perfil."));
        mostrarMensaje("Perfil profesional actualizado.");
        await cargarPanelAdministracion();
    } catch (error) { document.getElementById("adminPanelFeedback").textContent = error.message; }
}

window.abrirPerfilCliente = async function () {
    document.getElementById("clientProfileModal").classList.add("show");
    document.getElementById("clientProfileFeedback").textContent = "Cargando perfil…";
    try {
        const response = await solicitudAutenticada(API_USUARIOS + "perfil/");
        const user = await response.json();
        if (!response.ok) throw new Error("No se pudo cargar el perfil.");
        document.getElementById("clientFirstName").value = user.first_name || "";
        document.getElementById("clientLastName").value = user.last_name || "";
        document.getElementById("clientPhone").value = user.telefono || "";
        const preview = document.getElementById("clientPhotoPreview");
        preview.src = user.foto_perfil ? urlMediaServiApp(user.foto_perfil) : "";
        preview.hidden = !user.foto_perfil;
        document.getElementById("clientProfileFeedback").textContent = "";
    } catch (error) { document.getElementById("clientProfileFeedback").textContent = error.message; }
};

window.cerrarPerfilCliente = function () { document.getElementById("clientProfileModal").classList.remove("show"); };

window.guardarPerfilCliente = async function (event) {
    event.preventDefault();
    const inputFoto = document.getElementById("clientPhoto");
    const file = inputFoto.files[0];
    const feedback = document.getElementById("clientProfileFeedback");
    if (file && file.size > 5 * 1024 * 1024) { feedback.textContent = "La foto no puede superar 5 MB."; return; }
    const data = new FormData();
    data.append("first_name", document.getElementById("clientFirstName").value.trim());
    data.append("last_name", document.getElementById("clientLastName").value.trim());
    data.append("telefono", document.getElementById("clientPhone").value.trim());
    if (file) data.append("foto_perfil", file);
    const button = document.getElementById("clientProfileSave");
    button.disabled = true; feedback.textContent = "Guardando…";
    try {
        const response = await solicitudAutenticada(API_USUARIOS + "perfil/", { method: "PATCH", body: data });
        const user = await response.json();
        if (!response.ok) throw new Error(mensajeErrorApi(user, "No se pudo guardar el perfil."));
        sessionStorage.setItem("serviappUsuario", JSON.stringify(user));
        const preview = document.getElementById("clientPhotoPreview");
        preview.src = user.foto_perfil ? urlMediaServiApp(user.foto_perfil) : "";
        preview.hidden = !user.foto_perfil;
        feedback.textContent = "Perfil guardado.";
        inputFoto.value = "";
    } catch (error) { feedback.textContent = error.message || "No se pudo conectar con el servidor."; }
    finally { button.disabled = false; }
};

document.addEventListener("DOMContentLoaded", function () {
    const archivoPerfil = document.getElementById("workerProfilePhoto");
    archivoPerfil?.addEventListener("change", () => {
        const archivo = archivoPerfil.files[0];
        const preview = document.getElementById("workerProfilePhotoPreview");
        if (!archivo) return;
        if (archivo.size > 5 * 1024 * 1024) {
            archivoPerfil.value = "";
            mostrarMensaje("La foto no puede superar 5 MB.");
            return;
        }
        preview.src = URL.createObjectURL(archivo);
        preview.hidden = false;
    });

    ["requestModal", "dashboardModal", "notificationsModal", "reviewModal", "chatModal", "clientProfileModal", "adminPanelModal"].forEach((id) => {
        const modal = document.getElementById(id);
        modal?.addEventListener("click", (event) => {
            if (event.target === modal) modal.classList.remove("show");
        });
    });

    document.getElementById("clientPhoto")?.addEventListener("change", (event) => {
        const file = event.target.files[0];
        const preview = document.getElementById("clientPhotoPreview");
        if (!file) return;
        if (file.size > 5 * 1024 * 1024) { event.target.value = ""; mostrarMensaje("La foto no puede superar 5 MB."); return; }
        preview.src = URL.createObjectURL(file);
        preview.hidden = false;
    });

    const usuario = usuarioInteracciones();
    if (usuario) {
        window.actualizarBotonesInteracciones(usuario);
    }
    window.setInterval(() => {
        if (usuarioInteracciones() && sessionStorage.getItem("serviappAccessToken")) window.cargarContadorNotificaciones();
    }, 12000);
});
