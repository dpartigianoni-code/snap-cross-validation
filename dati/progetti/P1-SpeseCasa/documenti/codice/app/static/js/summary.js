/* Grafico a torta dei totali per categoria.
   I dati arrivano dal server in JSON; la tabella sottostante resta
   l'alternativa testuale ed e' sempre presente. */
(function () {
  "use strict";

  var dataElement = document.getElementById("chart-data");
  var canvas = document.getElementById("category-chart");
  if (!dataElement || !canvas || typeof Chart === "undefined") {
    return;
  }

  var rows;
  try {
    rows = JSON.parse(dataElement.textContent);
  } catch (error) {
    return;
  }
  if (!Array.isArray(rows) || rows.length === 0) {
    return;
  }

  /* Ordine dei colori fisso: le fette adiacenti restano distinguibili anche
     con daltonismo. Se le categorie sono più di otto i colori si ripetono: la
     tabella qui sotto resta comunque la lettura completa e senza ambiguità. */
  var PALETTE = [
    "#2a78d6",
    "#eb6834",
    "#1baf7a",
    "#eda100",
    "#e87ba4",
    "#008300",
    "#4a3aa7",
    "#e34948"
  ];
  var SURFACE = "#fcfcfb";
  var INK = "#0b0b0b";

  var colors = rows.map(function (row, index) {
    return PALETTE[index % PALETTE.length];
  });

  new Chart(canvas, {
    type: "pie",
    data: {
      labels: rows.map(function (row) {
        return row.label;
      }),
      datasets: [
        {
          data: rows.map(function (row) {
            return row.value;
          }),
          backgroundColor: colors,
          borderColor: SURFACE,
          borderWidth: 2
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      animation: !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
      plugins: {
        legend: {
          position: "bottom",
          labels: {
            color: INK,
            boxWidth: 14,
            padding: 12
          }
        },
        tooltip: {
          callbacks: {
            label: function (context) {
              var row = rows[context.dataIndex];
              return row ? row.label + ": " + row.text : "";
            }
          }
        }
      }
    }
  });
})();
