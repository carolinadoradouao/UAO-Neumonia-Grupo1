/* Interacciones del historial clínico: búsqueda con retardo y modal de
   vista rápida. Sin lógica de negocio: todo se valida en el servidor. */
(() => {
  const formulario = document.getElementById("formulario-filtros");
  if (formulario) {
    const campos = formulario.querySelectorAll("[data-busqueda-tiempo-real]");
    let temporizador = null;
    campos.forEach((campo) => {
      campo.addEventListener("input", () => {
        window.clearTimeout(temporizador);
        temporizador = window.setTimeout(() => {
          const pagina = formulario.querySelector('input[name="page"]');
          if (pagina) {
            pagina.value = "1";
          }
          formulario.requestSubmit();
        }, 420);
      });
    });
  }

  const modalElemento = document.getElementById("modal-resumen");
  if (!modalElemento) {
    return;
  }

  const modal = new bootstrap.Modal(modalElemento);
  const cargar = async (identificador) => {
    const respuesta = await fetch(
      `/historial/${encodeURIComponent(identificador)}/resumen`,
      { headers: { Accept: "application/json" } },
    );
    if (!respuesta.ok) {
      return;
    }
    const datos = await respuesta.json();

    const asignar = (clave, valor) => {
      const nodo = modalElemento.querySelector(`[data-campo="${clave}"]`);
      if (nodo) {
        nodo.textContent = valor;
      }
    };

    asignar("nombre", datos.nombre);
    asignar("documento", datos.cedula);
    asignar("edad", `${datos.edad} años`);
    asignar("sexo", datos.sexo);
    asignar("fecha", datos.fecha);
    asignar("resultado", datos.condicion);
    asignar("probabilidad", `${datos.probabilidad.toFixed(2)} %`);
    asignar("usuario", datos.usuario);
    asignar("conclusion", datos.conclusion);

    const insignia = modalElemento.querySelector("[data-campo='insignia']");
    if (insignia) {
      insignia.textContent = datos.positivo ? "Neumonía" : "Sin neumonía";
      insignia.className = `badge-resultado ${
        datos.positivo ? "positivo" : "negativo"
      }`;
    }

    const original = modalElemento.querySelector("[data-imagen='original']");
    if (original) {
      original.src = datos.original || "";
      original.hidden = !datos.original;
    }
    const heatmap = modalElemento.querySelector("[data-imagen='heatmap']");
    if (heatmap) {
      heatmap.src = datos.heatmap || "";
      heatmap.hidden = !datos.heatmap;
    }

    const enlace = modalElemento.querySelector("[data-enlace='detalle']");
    if (enlace) {
      enlace.href = datos.detalle;
    }

    modal.show();
  };

  document.querySelectorAll("[data-vista-rapida]").forEach((boton) => {
    boton.addEventListener("click", () => {
      cargar(boton.dataset.vistaRapida);
    });
  });

  document.querySelectorAll("[data-confirmar]").forEach((formulario) => {
    formulario.addEventListener("submit", (evento) => {
      if (!window.confirm(formulario.dataset.confirmar)) {
        evento.preventDefault();
      }
    });
  });
})();
