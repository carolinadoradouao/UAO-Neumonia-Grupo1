const botonImprimir = document.getElementById("boton-imprimir");

if (botonImprimir) {
  botonImprimir.addEventListener("click", () => {
    window.print();
  });
}

document.querySelectorAll("form[data-ocupado]").forEach((formulario) => {
  formulario.addEventListener("submit", () => {
    const boton = formulario.querySelector('button[type="submit"]');

    if (!boton) {
      return;
    }

    boton.disabled = true;
    boton.textContent = formulario.dataset.ocupado || "Procesando…";
  });
});
