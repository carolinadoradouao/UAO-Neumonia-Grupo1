/* Gráficas del tablero y del centro de reportes.
   Los datos llegan como JSON embebido por Flask; este archivo solo dibuja. */
(() => {
  const origen = document.getElementById("datos-series");
  if (!origen || typeof Chart === "undefined") {
    return;
  }

  const series = JSON.parse(origen.textContent);
  Chart.defaults.font.family =
    '"Public Sans", system-ui, -apple-system, "Segoe UI", sans-serif';
  Chart.defaults.color = "#52606d";

  const nombresClase = {
    normal: "Sin neumonía",
    bacteriana: "Neumonía bacteriana",
    viral: "Neumonía viral",
  };

  const dia = (iso) => {
    const [, mes, resto] = iso.split("-");
    return `${resto}/${mes}`;
  };

  const mes = (clave) => {
    const [anio, numero] = clave.split("-");
    const nombres = [
      "ene",
      "feb",
      "mar",
      "abr",
      "may",
      "jun",
      "jul",
      "ago",
      "sep",
      "oct",
      "nov",
      "dic",
    ];
    return `${nombres[Number(numero) - 1]} ${anio.slice(2)}`;
  };

  const opciones = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: { position: "bottom", labels: { boxWidth: 12, boxHeight: 12 } },
      tooltip: { backgroundColor: "#1f2933" },
    },
    scales: {
      x: { grid: { display: false }, ticks: { maxRotation: 0 } },
      y: {
        beginAtZero: true,
        ticks: { precision: 0 },
        grid: { color: "rgba(31, 41, 51, 0.08)" },
      },
    },
  };

  const pintar = (id, tipo, etiquetas, totales, positivos) => {
    const lienzo = document.getElementById(id);
    if (!lienzo) {
      return;
    }
    new Chart(lienzo, {
      type: tipo,
      data: {
        labels: etiquetas,
        datasets: [
          {
            label: "Análisis",
            data: totales,
            backgroundColor: "rgba(15, 118, 110, 0.85)",
            borderColor: "#0f766e",
            borderWidth: tipo === "line" ? 2 : 0,
            tension: 0.3,
            fill: tipo === "line",
          },
          {
            label: "Positivos",
            data: positivos,
            backgroundColor: "rgba(245, 158, 11, 0.85)",
            borderColor: "#f59e0b",
            borderWidth: tipo === "line" ? 2 : 0,
            tension: 0.3,
            fill: false,
          },
        ],
      },
      options: opciones,
    });
  };

  pintar(
    "grafica-dia",
    "line",
    series.por_dia.map((item) => dia(item.fecha)),
    series.por_dia.map((item) => item.total),
    series.por_dia.map((item) => item.positivos),
  );

  pintar(
    "grafica-mes",
    "bar",
    series.por_mes.map((item) => mes(item.mes)),
    series.por_mes.map((item) => item.total),
    series.por_mes.map((item) => item.positivos),
  );

  const clases = document.getElementById("grafica-clases");
  if (clases) {
    const etiquetas = Object.keys(series.por_clase || {});
    new Chart(clases, {
      type: "doughnut",
      data: {
        labels: etiquetas.map((clave) => nombresClase[clave] || clave),
        datasets: [
          {
            data: etiquetas.map((clave) => series.por_clase[clave]),
            backgroundColor: ["#0f766e", "#b42318", "#f59e0b", "#52606d"],
            borderColor: "#ffffff",
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: {
            position: "bottom",
            labels: { boxWidth: 12, boxHeight: 12 },
          },
        },
      },
    });
  }
})();
