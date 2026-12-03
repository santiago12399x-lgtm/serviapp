(function () {
    const pantallas = Array.from(document.querySelectorAll("body > section[id]"));
    const enlaces = Array.from(document.querySelectorAll('.nav-links a[href^="#"], .mobile-tab-bar a[href^="#"]'));
    if (!pantallas.length) return;

    function mostrarPantalla(id, actualizarHistorial = true) {
        const pantalla = pantallas.find((elemento) => elemento.id === id) || pantallas[0];
        document.body.classList.add("app-screen-mode");
        pantallas.forEach((elemento) => {
            const activa = elemento === pantalla;
            elemento.hidden = !activa;
            elemento.classList.toggle("app-screen-active", activa);
            elemento.setAttribute("aria-hidden", String(!activa));
        });
        enlaces.forEach((enlace) => {
            if (enlace.hash === "#" + pantalla.id) enlace.setAttribute("aria-current", "page");
            else enlace.removeAttribute("aria-current");
        });
        if (actualizarHistorial && location.hash !== "#" + pantalla.id) {
            history.pushState({ pantalla: pantalla.id }, "", "#" + pantalla.id);
        }
        window.scrollTo({ top: 0, behavior: "smooth" });
        return pantalla;
    }

    window.mostrarPantallaServiApp = mostrarPantalla;
    window.abrirAccesoPerfil = function () {
        const usuario = typeof usuarioActualServiApp === "function" ? usuarioActualServiApp() : null;
        if (!usuario) { abrirLogin(); return; }
        if (usuario.es_trabajador) abrirMiPerfilProfesional();
        else abrirPerfilCliente();
    };
    enlaces.forEach((enlace) => {
        enlace.addEventListener("click", (evento) => {
            const id = enlace.hash.slice(1);
            if (!pantallas.some((pantalla) => pantalla.id === id)) return;
            evento.preventDefault();
            mostrarPantalla(id);
        });
    });
    window.addEventListener("popstate", () => mostrarPantalla(location.hash.slice(1), false));
    mostrarPantalla(location.hash.slice(1), false);
})();
