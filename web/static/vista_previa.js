const input = document.getElementById("imagen");
const contenedor = document.getElementById("contenedor-vista-previa");
const imagen = document.getElementById("vista-previa");
const aviso = document.getElementById("aviso-archivo");
const zona = document.querySelector(".zona-archivo");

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

const limpiar = () => {
  contenedor.hidden = true;
  imagen.removeAttribute("src");
  imagen.hidden = false;
  aviso.textContent = "";

  if (urlAnterior) {
    URL.revokeObjectURL(urlAnterior);
    urlAnterior = null;
  }
};

const mostrarArchivo = (archivo) => {
  if (!archivo) {
    limpiar();
    return;
  }

  const tamano = formatearTamano(archivo.size);
  const detalle = tamano ? `${archivo.name} · ${tamano}` : archivo.name;

  if (archivo.type && archivo.type.startsWith("image/")) {
    if (urlAnterior) {
      URL.revokeObjectURL(urlAnterior);
    }

    urlAnterior = URL.createObjectURL(archivo);
    imagen.src = urlAnterior;
    imagen.hidden = false;
    aviso.textContent = detalle;
  } else {
    imagen.removeAttribute("src");
    imagen.hidden = true;
    aviso.textContent = `${detalle} (el DICOM se procesa al predecir)`;
  }

  contenedor.hidden = false;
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
