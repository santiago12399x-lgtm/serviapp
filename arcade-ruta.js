(function () {
    const screen = document.getElementById("routeGameScreen");
    if (!screen) return;
    const welcome = document.getElementById("welcomeScreen");
    const canvas = document.getElementById("routeCanvas");
    const ctx = canvas.getContext("2d");
    const lanes = [205, 360, 515];
    const bestKey = "serviapp-ruta-relampago-record-v1";
    const ui = {
        time: document.getElementById("routeTimeValue"),
        score: document.getElementById("routeScoreValue"),
        lives: document.getElementById("routeLivesValue"),
        best: document.getElementById("routeBestValue"),
        status: document.getElementById("routeStatus"),
        start: document.getElementById("routeStartButton"),
        pause: document.getElementById("routePauseButton")
    };
    let frame = 0;
    let running = false;
    let paused = false;
    let lastTime = 0;
    let elapsed = 0;
    let spawnClock = 0;
    let roadOffset = 0;
    let lane = 1;
    let score = 0;
    let lives = 3;
    let invulnerable = 0;
    let items = [];

    function bestScore() { return Number(localStorage.getItem(bestKey)) || 0; }
    function updateHud() {
        ui.time.textContent = String(Math.max(0, Math.ceil(45 - elapsed)));
        ui.score.textContent = String(score);
        ui.lives.textContent = "♥".repeat(lives) + "♡".repeat(3 - lives);
        ui.lives.setAttribute("aria-label", `${lives} de 3 vidas`);
        ui.best.textContent = String(bestScore());
    }

    function drawRoad() {
        const w = canvas.width;
        const h = canvas.height;
        ctx.fillStyle = "#54845e";
        ctx.fillRect(0, 0, w, h);
        for (let y = -30 + roadOffset % 72; y < h; y += 72) {
            ctx.fillStyle = "#72a16e";
            ctx.fillRect(24, y, 34, 18);
            ctx.fillRect(w - 58, y + 33, 34, 18);
            ctx.fillStyle = "#d9e7d1";
            ctx.beginPath(); ctx.arc(81, y + 17, 7, 0, Math.PI * 2); ctx.fill();
            ctx.beginPath(); ctx.arc(w - 81, y + 51, 7, 0, Math.PI * 2); ctx.fill();
        }
        ctx.fillStyle = "#273648";
        ctx.fillRect(100, 0, 520, h);
        ctx.fillStyle = "#e9d8a7";
        ctx.fillRect(108, 0, 5, h); ctx.fillRect(607, 0, 5, h);
        ctx.fillStyle = "#8190a0";
        ctx.fillRect(119, 0, 3, h); ctx.fillRect(598, 0, 3, h);
        ctx.fillStyle = "#cfdae0";
        for (let y = -65 + roadOffset % 130; y < h; y += 130) {
            ctx.fillRect(278, y, 6, 55); ctx.fillRect(436, y, 6, 55);
        }
        ctx.fillStyle = "#f7d888";
        ctx.font = "bold 15px sans-serif";
        ctx.fillText("SERVIAPP · RUTA SEGURA", 20, 30);
    }

    function drawVan() {
        const x = lanes[lane];
        const y = 337;
        if (invulnerable > 0 && Math.floor(invulnerable * 12) % 2 === 0) return;
        ctx.fillStyle = "#111b26";
        ctx.fillRect(x - 27, y + 7, 10, 24); ctx.fillRect(x + 17, y + 7, 10, 24);
        ctx.fillStyle = "#75d6fa";
        ctx.beginPath(); ctx.roundRect(x - 23, y - 17, 46, 55, 12); ctx.fill();
        ctx.fillStyle = "#c7f0ff";
        ctx.beginPath(); ctx.roundRect(x - 16, y - 10, 32, 16, 6); ctx.fill();
        ctx.fillStyle = "#193247";
        ctx.font = "bold 9px sans-serif"; ctx.textAlign = "center"; ctx.fillText("SERVI", x, y + 18);
        ctx.fillStyle = "#ffe79b";
        ctx.fillRect(x - 18, y + 31, 9, 4); ctx.fillRect(x + 9, y + 31, 9, 4);
        ctx.textAlign = "start";
    }

    function drawObject(item) {
        const x = lanes[item.lane];
        ctx.textAlign = "center";
        if (item.type === "tool") {
            ctx.fillStyle = "#f1bc53";
            ctx.beginPath(); ctx.arc(x, item.y, 21, 0, Math.PI * 2); ctx.fill();
            ctx.strokeStyle = "#fff4cb"; ctx.lineWidth = 3; ctx.stroke();
            ctx.font = "22px sans-serif"; ctx.fillText(item.icon, x, item.y + 8);
        } else {
            ctx.fillStyle = "#ef6b5b";
            ctx.beginPath(); ctx.moveTo(x, item.y - 22); ctx.lineTo(x + 22, item.y + 19); ctx.lineTo(x - 22, item.y + 19); ctx.closePath(); ctx.fill();
            ctx.fillStyle = "#fff1d3"; ctx.fillRect(x - 3, item.y - 3, 6, 12);
        }
        ctx.textAlign = "start";
    }

    function draw(pausedOverlay = false) {
        drawRoad();
        items.forEach(drawObject);
        drawVan();
        if (pausedOverlay) {
            ctx.fillStyle = "#07121bd9"; ctx.fillRect(100, 0, 520, canvas.height);
            ctx.fillStyle = "#fff"; ctx.font = "bold 30px sans-serif"; ctx.textAlign = "center";
            ctx.fillText("PAUSA", 360, 210); ctx.font = "16px sans-serif"; ctx.fillText("Presiona PAUSAR para continuar", 360, 242); ctx.textAlign = "start";
        }
    }

    function finish() {
        running = false; paused = false; cancelAnimationFrame(frame);
        const newRecord = score > bestScore();
        if (newRecord) localStorage.setItem(bestKey, String(score));
        updateHud();
        ui.status.textContent = `${score} herramientas recogidas${newRecord ? " · ¡Nuevo récord!" : ""}. ¿Intentas superar tu marca?`;
        ui.start.hidden = false;
        ui.start.querySelector("span").textContent = "JUGAR DE NUEVO";
        ui.pause.disabled = true;
        draw();
    }

    function loop(now) {
        if (!running) return;
        frame = requestAnimationFrame(loop);
        if (paused) { draw(true); return; }
        const dt = Math.min((now - lastTime) / 1000, 0.05);
        lastTime = now;
        elapsed += dt;
        roadOffset += dt * (190 + score * 2);
        spawnClock += dt;
        invulnerable = Math.max(0, invulnerable - dt);
        if (spawnClock > Math.max(.38, .82 - score * .006)) {
            spawnClock = 0;
            items.push({ lane: Math.floor(Math.random() * 3), y: -25, type: Math.random() < .68 ? "tool" : "cone", icon: ["🔧", "🧰", "⚡"][Math.floor(Math.random() * 3)] });
        }
        const speed = 210 + score * 2;
        items.forEach((item) => { item.y += speed * dt; });
        items = items.filter((item) => {
            if (item.lane === lane && Math.abs(item.y - 350) < 31) {
                if (item.type === "tool") { score += 1; updateHud(); }
                else if (invulnerable <= 0) {
                    lives = Math.max(0, lives - 1); invulnerable = 1.1; updateHud();
                    document.getElementById("routeStatus").textContent = "¡Cuidado con los obstáculos! Busca las herramientas celestes.";
                    if (lives === 0) { finish(); return false; }
                }
                return false;
            }
            return item.y < canvas.height + 28;
        });
        updateHud(); draw();
        if (elapsed >= 45) finish();
    }

    function mover(direccion) {
        if (!running || paused) return;
        lane = Math.max(0, Math.min(2, lane + direccion));
    }
    function start() {
        cancelAnimationFrame(frame); elapsed = 0; spawnClock = 0; roadOffset = 0; lane = 1; score = 0; lives = 3; invulnerable = 0; items = [];
        running = true; paused = false; lastTime = performance.now();
        ui.status.textContent = "¡En ruta! Recoge herramientas y esquiva los conos.";
        ui.start.hidden = true; ui.pause.disabled = false; ui.pause.textContent = "PAUSAR"; updateHud(); draw();
        frame = requestAnimationFrame(loop);
    }

    document.getElementById("routeGameButton").addEventListener("click", () => {
        welcome.hidden = true; screen.hidden = false; ui.start.hidden = false; ui.start.querySelector("span").textContent = "INICIAR RUTA";
        ui.pause.disabled = true; ui.status.textContent = "Presiona iniciar para salir a la ruta."; updateHud(); draw();
        canvas.focus();
    });
    document.getElementById("routeBackButton").addEventListener("click", () => {
        running = false; cancelAnimationFrame(frame); screen.hidden = true; welcome.hidden = false;
    });
    ui.start.addEventListener("click", start);
    ui.pause.addEventListener("click", () => {
        if (!running) return;
        paused = !paused; ui.pause.textContent = paused ? "CONTINUAR" : "PAUSAR";
        if (!paused) lastTime = performance.now();
    });
    document.getElementById("routeLeftButton").addEventListener("click", () => mover(-1));
    document.getElementById("routeRightButton").addEventListener("click", () => mover(1));
    window.addEventListener("keydown", (event) => {
        if (screen.hidden || !running) return;
        if (["ArrowLeft", "ArrowRight", "a", "A", "d", "D", " "].includes(event.key)) event.preventDefault();
        if (event.key === "ArrowLeft" || event.key.toLowerCase() === "a") mover(-1);
        if (event.key === "ArrowRight" || event.key.toLowerCase() === "d") mover(1);
        if (event.key === " ") { paused = !paused; ui.pause.textContent = paused ? "CONTINUAR" : "PAUSAR"; }
    });
    updateHud(); draw();
})();
