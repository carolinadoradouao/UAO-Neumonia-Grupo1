/* Gráficas del tablero y del centro de reportes.
   Los datos llegan como JSON embebido por Flask; este archivo solo dibuja.
   Convención clínica: rojo = casos positivos (enfermos), verde = negativos
   (personas sanas). La línea oscura es la tasa de positividad del periodo. */
(() => {
  const origen = document.getElementById("datos-series");
  if (!origen || typeof Chart === "undefined") {
    return;
  }

  const series = JSON.parse(origen.textContent);
  const PALETA = {
    positivo: "#b42318",
    negativo: "#0f766e",
    viral: "#b45309",
    neutro: "#52606d",
    tinta: "#1f2933",
    borde: "rgba(31, 41, 51, 0.08)",
  };
  const CLASES = {
    normal: { etiqueta: "Sin neumonía (sano)", color: PALETA.negativo },
    bacteriana: { etiqueta: "Neumonía bacteriana", color: PALETA.positivo },
    viral: { etiqueta: "Neumonía viral", color: PALETA.viral },
  };
  const formato = new Intl.NumberFormat("es-CO");
  const movimientoReducido = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  ).matches;

  Chart.defaults.font.family =
    '"Public Sans", system-ui, -apple-system, "Segoe UI", sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.color = PALETA.neutro;
  Chart.defaults.animation = !movimientoReducido;
  Chart.defaults.plugins.tooltip.backgroundColor = PALETA.tinta;
  Chart.defaults.plugins.tooltip.padding = 10;
  Chart.defaults.plugins.tooltip.cornerRadius = 8;
  Chart.defaults.plugins.legend.labels.usePointStyle = true;
  Chart.defaults.plugins.legend.labels.boxWidth = 9;
  Chart.defaults.plugins.legend.labels.boxHeight = 9;
  Chart.defaults.plugins.legend.labels.padding = 14;

  const porcentaje = (valor) =>
    `${valor.toFixed(1).replace(".", ",")} %`;
  const negativosDe = (fila) => Math.max(0, fila.total - fila.positivos);
  const tasaDe = (fila) =>
    fila.total ? (fila.positivos / fila.total) * 100 : 0;

  const etiquetaDia = (iso) => {
    const [, mes, dia] = iso.split("-");
    return `${dia}/${mes}`;
  };

  const etiquetaMes = (clave) => {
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

  const leyenda = {
    position: "bottom",
    labels: {
      usePointStyle: true,
      pointStyle: "rectRounded",
      boxWidth: 9,
      boxHeight: 9,
      padding: 14,
    },
  };

  const datosCasos = (filas) => [
    {
      label: "Negativos (sanos)",
      data: filas.map(negativosDe),
      backgroundColor: PALETA.negativo,
      borderColor: "#ffffff",
      borderWidth: 1,
      borderRadius: 3,
      stack: "casos",
      maxBarThickness: 28,
    },
    {
      label: "Positivos (enfermos)",
      data: filas.map((fila) => fila.positivos),
      backgroundColor: PALETA.positivo,
      borderColor: "#ffffff",
      borderWidth: 1,
      borderRadius: 3,
      stack: "casos",
      maxBarThickness: 28,
    },
  ];

  const lineaTasa = (filas) => ({
    type: "line",
    label: "Tasa de positividad",
    data: filas.map((fila) =>
      fila.total ? Number(tasaDe(fila).toFixed(1)) : null,
    ),
    yAxisID: "y1",
    borderColor: PALETA.tinta,
    backgroundColor: PALETA.tinta,
    borderWidth: 2,
    borderDash: [6, 4],
    pointRadius: 2.5,
    pointHoverRadius: 5,
    pointBackgroundColor: "#ffffff",
    pointBorderColor: PALETA.tinta,
    pointBorderWidth: 1.5,
    tension: 0.25,
    fill: false,
    order: 0,
  });

  const tooltipEvolucion = (filas) => ({
    callbacks: {
      label: (contexto) => {
        if (contexto.dataset.yAxisID === "y1") {
          return `Tasa de positividad: ${porcentaje(contexto.parsed.y)}`;
        }
        return `${contexto.dataset.label}: ${formato.format(contexto.parsed.y)}`;
      },
      footer: (items) => {
        const fila = filas[items[0].dataIndex];
        if (!fila) {
          return "";
        }
        if (!fila.total) {
          return "Sin análisis registrados";
        }
        return (
          `Total: ${formato.format(fila.total)} análisis · ` +
          `${porcentaje(tasaDe(fila))} positivos`
        );
      },
    },
  });

  const opcionesEvolucion = (filas, maxTicksLimit) => ({
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: leyenda,
      tooltip: tooltipEvolucion(filas),
    },
    scales: {
      x: {
        stacked: true,
        grid: { display: false },
        ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit },
      },
      y: {
        stacked: true,
        beginAtZero: true,
        ticks: { precision: 0, maxTicksLimit: 6 },
        grid: { color: PALETA.borde },
        title: { display: true, text: "Análisis" },
      },
      y1: {
        position: "right",
        beginAtZero: true,
        suggestedMax: 100,
        grid: { drawOnChartArea: false },
        ticks: { callback: (valor) => `${valor} %` },
        title: { display: true, text: "Tasa de positividad" },
      },
    },
  });

  const pintarEvolucion = (id, filas, etiquetas, maxTicksLimit) => {
    const lienzo = document.getElementById(id);
    if (!lienzo || !filas.length) {
      return;
    }
    const opciones = opcionesEvolucion(filas, maxTicksLimit);
    new Chart(lienzo, {
      type: "bar",
      data: {
        labels: etiquetas,
        datasets: [...datosCasos(filas), lineaTasa(filas)],
      },
      options: opciones,
    });
  };

  const centroDona = {
    id: "centroDona",
    afterDraw: (chart) => {
      if (chart.config.type !== "doughnut") {
        return;
      }
      const conjunto = chart.data.datasets[0];
      const total = conjunto.data.reduce((suma, valor) => suma + valor, 0);
      const { ctx, chartArea } = chart;
      if (!chartArea) {
        return;
      }
      const x = (chartArea.left + chartArea.right) / 2;
      const y = (chartArea.top + chartArea.bottom) / 2;
      const alto = chartArea.bottom - chartArea.top;
      ctx.save();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillStyle = PALETA.tinta;
      ctx.font = `700 ${Math.round(alto * 0.17)}px "Public Sans", sans-serif`;
      ctx.fillText(formato.format(total), x, y - alto * 0.04);
      ctx.fillStyle = PALETA.neutro;
      ctx.font = `600 ${Math.round(alto * 0.065)}px "Public Sans", sans-serif`;
      ctx.fillText("CASOS", x, y + alto * 0.09);
      ctx.restore();
    },
  };
  Chart.register(centroDona);

  const pintarClases = (clases) => {
    const lienzo = document.getElementById("grafica-clases");
    if (!lienzo) {
      return;
    }
    const entradas = Object.entries(clases || {}).filter(
      ([, valor]) => valor > 0,
    );
    if (!entradas.length) {
      return;
    }
    const total = entradas.reduce((suma, [, valor]) => suma + valor, 0);
    new Chart(lienzo, {
      type: "doughnut",
      data: {
        labels: entradas.map(
          ([clave]) => (CLASES[clave] || {}).etiqueta || clave,
        ),
        datasets: [
          {
            data: entradas.map(([, valor]) => valor),
            backgroundColor: entradas.map(
              ([clave]) => (CLASES[clave] || {}).color || PALETA.neutro,
            ),
            borderColor: "#ffffff",
            borderWidth: 2,
            hoverOffset: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        plugins: {
          legend: leyenda,
          tooltip: {
            callbacks: {
              label: (contexto) => {
                const valor = contexto.parsed;
                const parte = total ? (valor / total) * 100 : 0;
                return (
                  `${contexto.label}: ${formato.format(valor)} ` +
                  `(${porcentaje(parte)})`
                );
              },
            },
          },
        },
      },
    });
  };

  const tooltipPerfil = (filas) => ({
    callbacks: {
      label: (contexto) =>
        `${contexto.dataset.label}: ${formato.format(contexto.parsed.x)}`,
      footer: (items) => {
        const fila = filas[items[0].dataIndex];
        if (!fila) {
          return "";
        }
        if (!fila.total) {
          return "Sin análisis registrados";
        }
        return (
          `Total: ${formato.format(fila.total)} · ` +
          `${porcentaje(tasaDe(fila))} positivos`
        );
      },
    },
  });

  const opcionesPerfil = (filas) => ({
    indexAxis: "y",
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: leyenda,
      tooltip: tooltipPerfil(filas),
    },
    scales: {
      x: {
        stacked: true,
        beginAtZero: true,
        ticks: { precision: 0 },
        grid: { color: PALETA.borde },
        title: { display: true, text: "Análisis" },
      },
      y: {
        stacked: true,
        grid: { display: false },
        ticks: { autoSkip: false },
      },
    },
  });

  const pintarPerfil = (id, filas, campo) => {
    const lienzo = document.getElementById(id);
    if (!lienzo || !filas.length) {
      return;
    }
    const opciones = opcionesPerfil(filas);
    new Chart(lienzo, {
      type: "bar",
      data: {
        labels: filas.map((fila) => fila[campo]),
        datasets: datosCasos(filas),
      },
      options: opciones,
    });
  };

  const pintarConfianza = (filas) => {
    const lienzo = document.getElementById("grafica-confianza");
    if (!lienzo || !filas.length) {
      return;
    }
    const total = filas.reduce((suma, fila) => suma + fila.total, 0);
    if (!total) {
      return;
    }
    const colores = ["#fca5a5", "#f87171", "#dc2626", PALETA.positivo];
    new Chart(lienzo, {
      type: "bar",
      data: {
        labels: filas.map((fila) => fila.banda),
        datasets: [
          {
            label: "Casos positivos",
            data: filas.map((fila) => fila.total),
            backgroundColor: colores.slice(0, filas.length),
            borderColor: "#ffffff",
            borderWidth: 1,
            borderRadius: 4,
            maxBarThickness: 26,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (contexto) =>
                `${formato.format(contexto.parsed.x)} casos positivos`,
              footer: (items) => {
                const valor = items[0].parsed.x;
                const parte = total ? (valor / total) * 100 : 0;
                return `${porcentaje(parte)} de los positivos`;
              },
            },
          },
        },
        scales: {
          x: {
            beginAtZero: true,
            ticks: { precision: 0 },
            grid: { color: PALETA.borde },
            title: { display: true, text: "Casos positivos" },
          },
          y: { grid: { display: false } },
        },
      },
    });
  };

  const porDia = series.por_dia || [];
  const porMes = series.por_mes || [];

  pintarEvolucion(
    "grafica-dia",
    porDia,
    porDia.map((item) => etiquetaDia(item.fecha)),
    14,
  );

  pintarEvolucion(
    "grafica-mes",
    porMes,
    porMes.map((item) => etiquetaMes(item.mes)),
    12,
  );

  pintarClases(series.por_clase);
  pintarPerfil("grafica-edad", series.por_edad || [], "grupo");
  pintarPerfil("grafica-sexo", series.por_sexo || [], "sexo");
  pintarConfianza(series.confianza_positivos || []);
})();
