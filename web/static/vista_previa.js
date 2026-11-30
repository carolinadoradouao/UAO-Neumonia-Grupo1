const input = document.getElementById("imagen");
const contenedor = document.getElementById("contenedor-vista-previa");
const imagen = document.getElementById("vista-previa");
const aviso = document.getElementById("aviso-archivo");
const zona = document.querySelector(".zona-archivo");
const tokenCsrf = document.querySelector('input[name="csrf_token"]');

let urlAnterior = null;

const formatearTamano = (bytes) => {
  if (!bytes) {
    return "";
  }

  const unidades = ["B", "KB", "MB"];
  let valor = bytes;
  let indice = 0;

  while (valor >= 1024 && indice < unidades.length - 1) {
    valor /= 1024;
    indice += 1;
  }

  return `${valor.toFixed(indice === 0 ? 0 : 1)} ${unidades[indice]}`;
};

const liberarUrl = () => {
  if (urlAnterior) {
    URL.revokeObjectURL(urlAnterior);
    urlAnterior = null;
  }
};

const limpiar = () => {
  contenedor.hidden = true;
  imagen.removeAttribute("src");
  imagen.hidden = false;
  aviso.textContent = "";

  liberarUrl();
};

const esImagenNavegable = (archivo) =>
  Boolean(archivo.type && archivo.type.startsWith("image/"));

const mostrarImagenLocal = (archivo, detalle) => {
  const lector = new FileReader();
  lector.onload = () => {
    liberarUrl();
    imagen.src = lector.result;
    imagen.hidden = false;
    aviso.textContent = detalle;
  };
  lector.readAsDataURL(archivo);
};

const mostrarDicom = async (archivo, detalle) => {
  try {
    const datos = new FormData();
    datos.append("imagen", archivo);

    const respuesta = await fetch("/vista-previa", {
      method: "POST",
      headers: tokenCsrf ? { "X-CSRF-Token": tokenCsrf.value } : {},
      body: datos,
    });

    if (!respuesta.ok) {
      throw new Error("vista previa no disponible");
    }

    const blob = await respuesta.blob();
    liberarUrl();
    urlAnterior = URL.createObjectURL(blob);
    imagen.src = urlAnterior;
    imagen.hidden = false;
    aviso.textContent = detalle;
  } catch {
    imagen.removeAttribute("src");
    imagen.hidden = true;
    aviso.textContent = `${detalle} (no se pudo generar la vista previa)`;
  }
};

const mostrarArchivo = (archivo) => {
  if (!archivo) {
    limpiar();
    return;
  }

  const tamano = formatearTamano(archivo.size);
  const detalle = tamano ? `${archivo.name} · ${tamano}` : archivo.name;

  contenedor.hidden = false;
  aviso.textContent = detalle;
  imagen.hidden = true;

  if (esImagenNavegable(archivo)) {
    mostrarImagenLocal(archivo, detalle);
    return;
  }

  if (/\.dcm$/i.test(archivo.name)) {
    mostrarDicom(archivo, detalle);
    return;
  }

  imagen.removeAttribute("src");
  aviso.textContent = `${detalle} (formato sin vista previa)`;
};

if (input && contenedor && imagen && aviso) {
  input.addEventListener("change", () => {
    mostrarArchivo(input.files && input.files[0]);
  });

  if (zona) {
    ["dragenter", "dragover"].forEach((evento) => {
      zona.addEventListener(evento, (event) => {
        event.preventDefault();
        zona.classList.add("arrastrando");
      });
    });

    ["dragleave", "drop"].forEach((evento) => {
      zona.addEventListener(evento, () => {
        zona.classList.remove("arrastrando");
      });
    });

    zona.addEventListener("drop", (event) => {
      event.preventDefault();
      const archivos = event.dataTransfer && event.dataTransfer.files;

      if (!archivos || archivos.length === 0) {
        return;
      }

      const archivo = archivos[0];

      try {
        const transferencia = new DataTransfer();
        transferencia.items.add(archivo);
        input.files = transferencia.files;
      } catch {
        // Si el navegador no permite asignar archivos, la vista previa
        // sigue funcionando y el formulario conserva la selección previa.
      }

      mostrarArchivo(archivo);
    });
  }
}

const formulario = document.querySelector(".estudio");

if (formulario) {
  formulario.addEventListener("submit", () => {
    const boton = formulario.querySelector('button[type="submit"]');

    if (boton) {
      boton.disabled = true;
      boton.textContent = "Analizando…";
    }
  });
}
