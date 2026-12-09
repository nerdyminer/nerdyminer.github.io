(() => {
  "use strict";

  const slots = [...document.querySelectorAll(".manifold-plot")].map((host) => ({
    host,
    graph: host.querySelector(".manifold-plot__graph"),
    status: host.querySelector(".manifold-plot__status"),
    source: host.querySelector(".manifold-plot__spec"),
    webgl: host.dataset.renderer === "webgl",
    state: "idle",
    camera: new Map(),
  }));
  if (!slots.length) return;

  const nearby = new Set();
  const sceneName = /^scene\d*$/;
  const sceneTypes = new Set(["scatter3d", "surface", "mesh3d"]);
  const config = { responsive: true, displaylogo: false, scrollZoom: true };
  const waitingText = "El gráfico interactivo se activa al acercarte.";
  let active = null;
  let switching = false;
  let frame = 0;

  // Plotly.js 3.6: Recuperar sólo los contextos existentes evita que getContext()
  // abra uno nuevo en un lienzo de superposición al intentar liberar recursos.
  function contexts(graph) {
    const layout = graph._fullLayout || {};
    const gl = [];
    for (const name of Object.keys(layout).filter((key) => sceneName.test(key))) {
      gl.push(layout[name]?._scene?.glplot?.gl);
    }
    layout._glcanvas?.each((layer) => gl.push(layer.regl?._gl));
    return [...new Set(gl.filter(Boolean))];
  }

  function removePlot(slot, nextState) {
    slot.state = nextState;
    const gl = contexts(slot.graph);
    for (const [name, scene] of Object.entries(slot.graph.layout || {})) {
      if (sceneName.test(name) && scene.camera) {
        slot.camera.set(name, JSON.parse(JSON.stringify(scene.camera)));
      }
    }
    try {
      window.Plotly?.purge(slot.graph);
    } catch (error) {
      // Si el contexto ya se perdió, igual retiramos el lienzo y su contenedor.
      console.warn("No se pudo limpiar por completo una figura Plotly.", error);
    } finally {
      // Retiramos el lienzo primero: Una pérdida provocada al desmontar una
      // figura no debe interpretarse como un fallo del gráfico visible.
      slot.graph.replaceChildren();
      slot.graph.hidden = true;
      for (const context of gl) {
        if (!context.isContextLost()) {
          context.getExtension("WEBGL_lose_context")?.loseContext();
        }
      }
    }
    slot.status.hidden = false;
    slot.status.textContent = waitingText;
  }

  function showPlot(slot) {
    slot.state = "ready";
    slot.status.hidden = true;
  }

  async function showFallback(slot, spec) {
    removePlot(slot, "fallback");
    if (active === slot) active = null;
    schedule();

    const is3d = spec?.data.some((trace) => sceneTypes.has(trace.type));
    if (spec && !is3d && window.Plotly && spec.data.some((trace) => trace.type === "scattergl")) {
      // Los diagramas 2D pueden conservar zoom y etiquetas aun sin WebGL.
      const data = spec.data.map((trace) => trace.type === "scattergl"
        ? { ...trace, type: "scatter" }
        : trace);
      try {
        slot.graph.hidden = false;
        await window.Plotly.newPlot(slot.graph, data, spec.layout, config);
        slot.status.hidden = true;
        return;
      } catch {
        removePlot(slot, "fallback");
      }
    }

    const figure = slot.host.closest("[id^='fig-']");
    if ((is3d || !spec) && figure) {
      const image = document.createElement("img");
      image.className = "manifold-plot__fallback";
      image.alt = figure.querySelector("figcaption")?.textContent.trim()
        || "Vista estática del gráfico";
      image.addEventListener("error", () => {
        image.remove();
        slot.status.textContent = "No se pudo cargar el gráfico en este navegador.";
      }, { once: true });
      image.src = "assets/plotly-fallback/" + encodeURIComponent(figure.id) + ".webp";
      slot.host.insertBefore(image, slot.status);
      slot.status.textContent = "Vista estática: No se pudo activar el gráfico interactivo.";
    } else {
      slot.status.textContent = "No se pudo cargar el gráfico en este navegador.";
    }
  }

  async function mount(slot) {
    slot.state = "loading";
    slot.lost = false;
    slot.graph.hidden = false;
    slot.status.textContent = "Cargando gráfico interactivo…";
    let spec;
    try {
      spec = JSON.parse(slot.source.textContent);
      for (const [name, camera] of slot.camera) {
        spec.layout[name] = { ...spec.layout[name], camera };
      }
      if (!window.Plotly) throw new Error("No se pudo cargar Plotly.");
      await window.Plotly.newPlot(slot.graph, spec.data, spec.layout, config);
      if (slot.webgl) {
        const gl = contexts(slot.graph);
        if (slot.lost || !gl.length || gl.some((context) => context.isContextLost())
          || slot.graph.querySelector(".no-webgl")) {
          throw new Error("No se pudo iniciar WebGL.");
        }
      }
      showPlot(slot);
      return true;
    } catch {
      await showFallback(slot, spec);
      return false;
    }
  }

  function desiredWebGL() {
    const height = window.innerHeight;
    let best = null;
    let closest = Infinity;
    for (const slot of nearby) {
      if (!slot.webgl || slot.state === "fallback") continue;
      const rect = slot.host.getBoundingClientRect();
      const visible = Math.min(rect.bottom, height) - Math.max(rect.top, 0);
      if (slot === active && visible >= 0.25 * Math.min(rect.height, height)) {
        return slot;
      }
      const distance = Math.abs((rect.top + rect.bottom - height) / 2);
      if (distance < closest) {
        closest = distance;
        best = slot;
      }
    }
    return best;
  }

  function update() {
    frame = 0;
    for (const slot of nearby) {
      if (!slot.webgl && slot.state === "idle") void mount(slot);
    }
    if (switching) return;
    const desired = desiredWebGL();
    if (desired === active) return;
    if (active) removePlot(active, "idle");
    active = desired;
    if (!desired) return;

    switching = true;
    void mount(desired).finally(() => {
      switching = false;
      schedule();
    });
  }

  function schedule() {
    if (!frame) frame = requestAnimationFrame(update);
  }

  const hosts = new Map(slots.map((slot) => [slot.host, slot]));
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      const slot = hosts.get(entry.target);
      if (entry.isIntersecting) nearby.add(slot);
      else nearby.delete(slot);
    }
    schedule();
  }, { rootMargin: "180px 0px" });

  for (const slot of slots) {
    observer.observe(slot.host);
    if (!slot.webgl) continue;
    slot.graph.addEventListener("webglcontextlost", () => {
      if (slot.state === "loading") {
        slot.lost = true;
      } else if (slot.state === "ready") {
        const spec = JSON.parse(slot.source.textContent);
        void showFallback(slot, spec);
      }
    }, true);
  }
  window.addEventListener("scroll", schedule, { passive: true });
  window.addEventListener("resize", schedule);
})();
