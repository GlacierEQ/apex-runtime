document.addEventListener("DOMContentLoaded", () => {
    initPhysicsCanvas();
    initAlgoCanvas();
    initChemistryUI();
    initMemoryUI();
});

let physicsTrajectory = [];
let animStep = 0;

function initPhysicsCanvas() {
    const canvas = document.getElementById("physics-canvas");
    const ctx = canvas.getContext("2d");
    const simBtn = document.getElementById("run-orbital-sim-btn");

    function drawSystem(stepData) {
        ctx.fillStyle = "#050608";
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        ctx.strokeStyle = "rgba(45, 55, 72, 0.4)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.arc(canvas.width / 2, canvas.height / 2, 85, 0, Math.PI * 2);
        ctx.stroke();

        if (!stepData || !stepData.bodies) return;

        const centerX = canvas.width / 2;
        const centerY = canvas.height / 2;
        const scale = 85.0 / 1.496e11;

        stepData.bodies.forEach(b => {
            const px = centerX + b.x * scale;
            const py = centerY + b.y * scale;

            ctx.beginPath();
            if (b.name === "Sun") {
                ctx.arc(px, py, 9, 0, Math.PI * 2);
                ctx.fillStyle = "#fbbf24";
                ctx.shadowColor = "#fbbf24";
                ctx.shadowBlur = 10;
            } else if (b.name === "Earth") {
                ctx.arc(px, py, 5, 0, Math.PI * 2);
                ctx.fillStyle = "#38bdf8";
                ctx.shadowColor = "#38bdf8";
                ctx.shadowBlur = 6;
            } else {
                ctx.arc(px, py, 2, 0, Math.PI * 2);
                ctx.fillStyle = "#e2e8f0";
                ctx.shadowBlur = 0;
            }
            ctx.fill();
            ctx.shadowBlur = 0;
        });
    }

    async function loadTrajectory() {
        try {
            const res = await fetch("/api/physics/orbital");
            const data = await res.json();
            physicsTrajectory = data.trajectory || [];
            document.getElementById("energy-drift-val").textContent = data.energy_drift.toExponential(3);
            animStep = 0;
            animate();
        } catch (err) {
            console.error("Failed to load orbital telemetry:", err);
        }
    }

    function animate() {
        if (physicsTrajectory.length > 0) {
            drawSystem(physicsTrajectory[animStep % physicsTrajectory.length]);
            animStep++;
            requestAnimationFrame(animate);
        }
    }

    simBtn.addEventListener("click", loadTrajectory);
    loadTrajectory();
}

function initAlgoCanvas() {
    const canvas = document.getElementById("algo-canvas");
    const ctx = canvas.getContext("2d");
    const btn = document.getElementById("compute-hull-btn");

    async function renderHull() {
        try {
            const res = await fetch("/api/algorithms/hull");
            const data = await res.json();

            ctx.fillStyle = "#050608";
            ctx.fillRect(0, 0, canvas.width, canvas.height);

            const scaleX = (canvas.width - 60) / 100.0;
            const scaleY = (canvas.height - 60) / 100.0;

            if (data.hull_points && data.hull_points.length > 0) {
                ctx.strokeStyle = "#38bdf8";
                ctx.lineWidth = 2;
                ctx.beginPath();
                data.hull_points.forEach((p, idx) => {
                    const sx = 30 + p.x * scaleX;
                    const sy = 30 + (100 - p.y) * scaleY;
                    if (idx === 0) ctx.moveTo(sx, sy);
                    else ctx.lineTo(sx, sy);
                });
                ctx.closePath();
                ctx.fillStyle = "rgba(56, 189, 248, 0.1)";
                ctx.fill();
                ctx.stroke();
            }

            if (data.input_points) {
                data.input_points.forEach(p => {
                    const sx = 30 + p.x * scaleX;
                    const sy = 30 + (100 - p.y) * scaleY;
                    ctx.beginPath();
                    ctx.arc(sx, sy, 4, 0, Math.PI * 2);
                    ctx.fillStyle = "#f43f5e";
                    ctx.fill();
                });
            }
        } catch (err) {
            console.error("Failed to load hull:", err);
        }
    }

    btn.addEventListener("click", renderHull);
    renderHull();
}

function initChemistryUI() {
    const input = document.getElementById("chem-equation-input");
    const btn = document.getElementById("balance-chem-btn");
    const outputText = document.getElementById("balanced-equation-text");
    const deltaText = document.getElementById("mass-delta-text");
    const badge = document.getElementById("mass-conserved-badge");

    async function balance() {
        const eq = input.value.trim();
        try {
            const res = await fetch("/api/chemistry/balance", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: jsonStringifySafe({ equation: eq }),
            });
            const data = await res.json();
            if (data.error) {
                outputText.textContent = "Error: " + data.error;
                deltaText.textContent = "";
                badge.textContent = "FAIL";
                badge.className = "metric-value";
                badge.style.color = "#ef4444";
            } else {
                outputText.textContent = data.balanced_equation;
                deltaText.textContent = `Mass Delta: ${data.mass_delta.toFixed(6)} amu (Exact)`;
                badge.textContent = "PASS (E0)";
                badge.className = "metric-value highlight";
                badge.style.color = "#38bdf8";
            }
        } catch (err) {
            console.error("Balance failed:", err);
        }
    }

    btn.addEventListener("click", balance);
}

function initMemoryUI() {
    const verifyBtn = document.getElementById("refresh-memory-btn");
    const chainStatus = document.getElementById("memory-chain-status");

    async function checkMemory() {
        try {
            const res = await fetch("/api/memory/events");
            const data = await res.json();
            if (data.chain_valid) {
                chainStatus.textContent = "VALID (E0)";
                chainStatus.className = "status-tag pass";
            } else {
                chainStatus.textContent = "TAMPERED";
                chainStatus.className = "status-tag";
                chainStatus.style.borderColor = "#ef4444";
                chainStatus.style.color = "#ef4444";
            }
        } catch (err) {
            console.error("Memory check error:", err);
        }
    }

    verifyBtn.addEventListener("click", checkMemory);
    checkMemory();
}

function jsonStringifySafe(obj) {
    return JSON.stringify(obj);
}
