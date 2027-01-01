$(document).ready(function () {
  var t = window.msT || function (s) { return s; };

  // Theme-aware chart colors (light/dark). ct() is read at chart creation;
  // applyChartTheme() restyles live charts when the picker fires. Chart.js
  // can't use var(), so colors key off data-scheme (set by theme-boot.js
  // for every theme, including custom).
  function ct() {
    var light = document.documentElement.getAttribute("data-scheme") === "light";
    return light ? {
      axis: "rgba(0, 0, 0, 0.3)", grid: "rgba(0, 0, 0, 0.09)",
      gridFaint: "rgba(0, 0, 0, 0.055)", ticks: "rgba(35, 35, 40, 0.78)",
      ticksFaint: "rgba(35, 35, 40, 0.66)",
      gold: "rgba(140, 94, 0, 0.95)", goldBorder: "rgba(140, 94, 0, 0.5)",
    } : {
      axis: "rgba(255, 255, 255, 0.12)", grid: "rgba(255, 255, 255, 0.055)",
      gridFaint: "rgba(255, 255, 255, 0.035)", ticks: "rgba(224, 224, 224, 0.58)",
      ticksFaint: "rgba(224, 224, 224, 0.58)",
      gold: "rgba(245, 193, 84, 0.78)", goldBorder: "rgba(245, 193, 84, 0.4)",
    };
  }
  function applyChartTheme(ch) {
    if (!ch || !ch.options || !ch.options.scales) return;
    var TH = ct();
    Object.keys(ch.options.scales).forEach(function (k) {
      var sc = ch.options.scales[k];
      var gold = k === "yCumulative";
      var hidden = /,\s*0\)\s*$/;
      if (sc.ticks && sc.ticks.color && !hidden.test(sc.ticks.color)) {
        sc.ticks.color = gold ? TH.gold : TH.ticks;
      }
      if (sc.border && sc.border.color && !hidden.test(sc.border.color)) {
        sc.border.color = gold ? TH.goldBorder : TH.axis;
      }
      if (sc.grid && sc.grid.color) sc.grid.color = TH.grid;
    });
    ch.update();
  }
  document.addEventListener("ms-theme-change", function () {
    applyChartTheme(evChart);
    applyChartTheme(trendChart);
  });

  // ========== TREND CHART ==========
  var trendChart = null;

  var MONTH_NAMES = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  var pageLang = document.documentElement.lang || "en";

  // The short name of a month (1-12) in the page's language.
  function monthName(month) {
    if (pageLang === "en") return MONTH_NAMES[month - 1];
    return new Date(2000, month - 1, 1).toLocaleDateString(pageLang, { month: "short" });
  }

  function formatMonthLabel(monthStr) {
    var parts = monthStr.split("-");
    return monthName(parseInt(parts[1], 10)) + " '" + parts[0].slice(2);
  }

  // Champions in-game dates are daily ("2026-07-23" -> "Jul 23", "23 jul").
  function formatDayLabel(dateStr) {
    var parts = dateStr.split("-");
    var month = monthName(parseInt(parts[1], 10)), day = parseInt(parts[2], 10);
    return pageLang === "en" ? month + " " + day : day + " " + month;
  }

  // "usage": Smogon ladder usage % over months, zero-based axis.
  // "rank":  Champions in-game usage rank over days. The source publishes no
  //          percentages, so the axis is reversed to put #1 at the top and
  //          missing days are gaps rather than zeroes (rank 0 is meaningless).
  // gaps: places of the months the format was not played in.
  function initTrendChart(labelValues, trendData, pokemonName, kind, gaps) {
    if (trendChart) {
      trendChart.destroy();
      trendChart = null;
    }
    var canvas = document.getElementById("trendChart");
    if (!canvas || !labelValues || !trendData || labelValues.length === 0) return;

    var isRank = kind === "rank";
    var resolved, trimmed;

    if (isRank) {
      resolved = trendData.slice();
      trimmed = labelValues.slice();
    } else {
      // Fill interior nulls with 0% (format existed but Pokemon wasn't ranked),
      // and leave a hole in the line where there was no format to be ranked in.
      // Keep leading/trailing nulls as-is
      var first = -1, last = -1;
      for (var i = 0; i < trendData.length; i++) {
        if (trendData[i] !== null) { first = i; break; }
      }
      for (var j = trendData.length - 1; j >= 0; j--) {
        if (trendData[j] !== null) { last = j; break; }
      }
      if (first === -1) return;
      resolved = trendData.map(function(v, idx) {
        if (v !== null) return v;
        return (idx >= first && idx <= last && (gaps || []).indexOf(idx) === -1) ? 0 : null;
      });

      // Trim to just the range with data
      resolved = resolved.slice(first, last + 1);
      trimmed = labelValues.slice(first, last + 1);
    }

    if (resolved.length < 2) return;

    var labels = trimmed.map(isRank ? formatDayLabel : formatMonthLabel);
    var ctx = canvas.getContext("2d");

    trendChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: labels,
        datasets: [{
          label: pokemonName + " " + t(isRank ? "Rank" : "Usage"),
          data: resolved,
          borderColor: "rgba(245, 166, 35, 1)",
          backgroundColor: "rgba(245, 166, 35, 0.1)",
          borderWidth: 2.5,
          pointRadius: isRank && resolved.length > 14 ? 2.5 : 4,
          pointHoverRadius: 6,
          pointBackgroundColor: "rgba(245, 166, 35, 1)",
          tension: 0.3,
          // Filling a reversed axis shades the *worse* ranks, so line only.
          fill: !isRank,
          spanGaps: false,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: "rgba(12, 12, 12, 0.92)",
            borderColor: "rgba(255, 255, 255, 0.14)",
            borderWidth: 1,
            callbacks: {
              label: function(context) {
                var val = context.parsed.y;
                if (val === null) return "N/A";
                return isRank ? "#" + val : val.toFixed(3) + "%";
              }
            }
          }
        },
        scales: {
          y: {
            beginAtZero: !isRank,
            reverse: isRank,
            grace: isRank ? "15%" : 0,
            border: { color: ct().axis },
            grid: { color: ct().grid },
            ticks: {
              color: ct().ticks,
              font: { size: 11 },
              precision: 0,
              callback: function(value) {
                if (!isRank) return value + "%";
                // Ranks are whole numbers; drop fractional auto-ticks.
                return value % 1 === 0 && value >= 1 ? "#" + value : "";
              }
            }
          },
          x: {
            border: { color: ct().axis },
            grid: { color: ct().gridFaint },
            ticks: {
              color: ct().ticksFaint,
              font: { size: 10 },
              maxRotation: 45,
              autoSkip: true,
              maxTicksLimit: isRank ? 10 : 12,
            }
          }
        }
      }
    });
  }

  // ========== CHART ==========
  var evChart = null;
  var chartStats = [[], [], [], [], [], []];
  var statLabels = [
    "HP",
    "Attack",
    "Defense",
    "Sp. Attack",
    "Sp. Defense",
    "Speed",
  ];
  var graphDatasetIndexes = { usage: 0, cumulative: 1, reverseCumulative: 2 };
  var graphDatasetVisibility = {
    usage: true,
    cumulative: false,
    reverseCumulative: false,
  };


  function sortChartData(dataArray) {
    return dataArray.slice().sort(function (a, b) {
      return a[0] - b[0];
    });
  }
  function convertChartData(dataArray) {
    return dataArray.map(function (pair) {
      return { x: pair[0], y: pair[1] };
    });
  }
  function convertCumulativeChartData(dataArray) {
    var cumulative = 0;
    return dataArray.map(function (pair) {
      cumulative += pair[1];
      return { x: pair[0], y: Math.min(cumulative, 100) };
    });
  }
  function convertReverseCumulativeChartData(dataArray) {
    var cumulative = 0;
    return dataArray
      .slice()
      .reverse()
      .map(function (pair) {
        cumulative += pair[1];
        return { x: pair[0], y: Math.min(cumulative, 100) };
      })
      .reverse();
  }
  function calculateAxisLimits(dataArray) {
    if (!dataArray.length) {
      return { minX: 0, maxX: 1, maxY: 1 };
    }
    var xValues = dataArray.map(function (pair) {
      return pair[0];
    });
    var minX = Math.min.apply(null, xValues);
    var maxX = Math.max.apply(null, xValues);
    var yValues = dataArray.map(function (pair) {
      return pair[1];
    });
    var maxY = Math.max(1, Math.ceil(Math.max.apply(null, yValues) * 1.1));
    return { minX: minX, maxX: maxX, maxY: maxY };
  }

  function updateGraphToggleButtons() {
    Object.keys(graphDatasetVisibility).forEach(function (name) {
      var button = document.getElementById("graph-toggle-" + name);
      if (!button) return;
      button.classList.toggle("selected", graphDatasetVisibility[name]);
      button.setAttribute(
        "aria-pressed",
        graphDatasetVisibility[name] ? "true" : "false"
      );
    });
  }

  function applyGraphDatasetVisibility(redraw) {
    var cumulativeVisible =
      graphDatasetVisibility.cumulative ||
      graphDatasetVisibility.reverseCumulative;
    if (evChart) {
      Object.keys(graphDatasetIndexes).forEach(function (name) {
        evChart.setDatasetVisibility(
          graphDatasetIndexes[name],
          graphDatasetVisibility[name]
        );
      });
      evChart.options.scales.y.ticks.color = graphDatasetVisibility.usage
        ? ct().ticks
        : "rgba(224, 224, 224, 0)";
      evChart.options.scales.y.border.color = graphDatasetVisibility.usage
        ? ct().axis
        : "rgba(255, 255, 255, 0)";
      evChart.options.scales.yCumulative.ticks.color = cumulativeVisible
        ? ct().gold
        : "rgba(245, 193, 84, 0)";
      evChart.options.scales.yCumulative.border.color = cumulativeVisible
        ? ct().goldBorder
        : "rgba(245, 193, 84, 0)";
      if (redraw !== false) evChart.update();
    }
    updateGraphToggleButtons();
  }

  function initChart(graphDataString) {
    try {
      chartStats = JSON.parse(graphDataString);
    } catch (e) {
      chartStats = [[], [], [], [], [], []];
    }
    if (evChart) {
      evChart.destroy();
      evChart = null;
    }
    var canvas = document.getElementById("evChart");
    if (
      !canvas ||
      chartStats.every(function (s) {
        return s.length === 0;
      })
    )
      return;
    var currentChartData = sortChartData(chartStats[5]);
    var limits = calculateAxisLimits(currentChartData);
    var ctx = canvas.getContext("2d");
    evChart = new Chart(ctx, {
      type: "bar",
      data: {
        datasets: [
          {
            type: "bar",
            label: t("Usage"),
            data: convertChartData(currentChartData),
            backgroundColor: "rgba(75, 192, 192, 0.2)",
            borderColor: "rgba(75, 192, 192, 1)",
            borderWidth: 1,
            barPercentage: 1,
            categoryPercentage: 1,
            hidden: !graphDatasetVisibility.usage,
            yAxisID: "y",
            order: 2,
          },
          {
            type: "line",
            label: t("Cumulative"),
            data: convertCumulativeChartData(currentChartData),
            borderColor: "rgba(245, 193, 84, 0.95)",
            backgroundColor: "rgba(245, 193, 84, 0.12)",
            borderWidth: 2.5,
            cubicInterpolationMode: "monotone",
            pointHitRadius: 8,
            pointRadius: 0,
            pointHoverRadius: 3,
            tension: 0.35,
            fill: false,
            hidden: !graphDatasetVisibility.cumulative,
            yAxisID: "yCumulative",
            order: 1,
          },
          {
            type: "line",
            label: t("Reverse Cumulative"),
            data: convertReverseCumulativeChartData(currentChartData),
            borderColor: "rgba(180, 150, 255, 0.95)",
            backgroundColor: "rgba(180, 150, 255, 0.12)",
            borderWidth: 2.5,
            cubicInterpolationMode: "monotone",
            pointHitRadius: 8,
            pointRadius: 0,
            pointHoverRadius: 3,
            tension: 0.35,
            fill: false,
            hidden: !graphDatasetVisibility.reverseCumulative,
            yAxisID: "yCumulative",
            order: 1,
          },
        ],
      },
      options: {
        interaction: { mode: "index", intersect: false },
        layout: { padding: { top: 4, right: 2, bottom: 0, left: 0 } },
        plugins: {
          tooltip: {
            intersect: false,
            backgroundColor: "rgba(12, 12, 12, 0.92)",
            borderColor: "rgba(255, 255, 255, 0.14)",
            borderWidth: 1,
            displayColors: true,
            callbacks: {
              label: function (context) {
                var value = context.parsed.y || 0;
                return context.dataset.label + ": " + value.toFixed(1) + "%";
              },
            },
          },
          legend: { display: false },
        },
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            beginAtZero: true,
            display: true,
            max: limits.maxY,
            border: { color: ct().axis },
            grid: { color: ct().grid },
            ticks: {
              color: ct().ticks,
              font: { size: 11 },
              maxTicksLimit: 5,
              padding: 4,
              callback: function (value) {
                return value + "%";
              },
            },
          },
          yCumulative: {
            beginAtZero: true,
            display: true,
            max: 100,
            position: "right",
            border: { color: ct().goldBorder },
            grid: { drawOnChartArea: false },
            ticks: {
              color: ct().gold,
              font: { size: 11, weight: "bold" },
              padding: 4,
              stepSize: 25,
              callback: function (value) {
                return value + "%";
              },
            },
          },
          x: {
            type: "linear",
            position: "bottom",
            min: limits.minX,
            max: limits.maxX,
            border: { color: ct().axis },
            grid: { color: ct().gridFaint },
            ticks: {
              autoSkip: true,
              color: ct().ticksFaint,
              font: { size: 10 },
              maxRotation: 0,
              maxTicksLimit: 6,
              minRotation: 0,
              padding: 3,
              stepSize: 1,
              callback: function (value) {
                return Math.round(value);
              },
            },
            title: { display: false, text: statLabels[5] },
          },
        },
      },
    });
    applyGraphDatasetVisibility(false);
  }

  window.toggleGraphDataset = function (event, datasetName) {
    event.preventDefault();
    if (!Object.prototype.hasOwnProperty.call(graphDatasetVisibility, datasetName)) {
      return;
    }
    var nextVisibility = !graphDatasetVisibility[datasetName];
    var visibleCount = Object.keys(graphDatasetVisibility).filter(function (name) {
      return name === datasetName
        ? nextVisibility
        : graphDatasetVisibility[name];
    }).length;
    if (visibleCount === 0) {
      return;
    }
    graphDatasetVisibility[datasetName] = nextVisibility;
    applyGraphDatasetVisibility();
  };

  window.updateChartData = function (event, index) {
    event.preventDefault();
    if (!evChart) return;
    var newData = sortChartData(chartStats[index]);
    var limits = calculateAxisLimits(newData);
    evChart.data.datasets[0].data = convertChartData(newData);
    evChart.data.datasets[1].data = convertCumulativeChartData(newData);
    evChart.data.datasets[2].data = convertReverseCumulativeChartData(newData);
    evChart.options.scales.x.min = limits.minX;
    evChart.options.scales.x.max = limits.maxX;
    evChart.options.scales.x.title.text = statLabels[index];
    evChart.options.scales.y.max = limits.maxY;
    statLabels.forEach(function (label) {
      var btn = document.getElementById("stat-" + label);
      if (btn) btn.classList.remove("underline");
    });
    var activeBtn = document.getElementById("stat-" + statLabels[index]);
    if (activeBtn) activeBtn.classList.add("underline");
    evChart.update();
  };

  // Initialize charts on first load
  initChart(window.graphData);
  if (window.trendMonths && window.trendMonths.length > 0) {
    initTrendChart(
      window.trendMonths, window.trendUsage, window.currentPokemonName, window.trendKind,
      window.trendGaps
    );
  }

  // ========== EXPORT STATE ==========
  var currentPokemonName = window.currentPokemonName;
  var currentItem = window.currentItem;
  var currentAbility = window.currentAbility;
  var currentNature = "";
  var currentEVSpread = "";
  var currentIVs = "";
  var currentTeraType = "";
  var currentLevel = "";
  var currentMoves = window.initialMoves ? window.initialMoves.slice() : [];

  function toShowdownSpread(statsSpread) {
    var parts = String(statsSpread).split(":");
    var naturePart = parts[0];
    // Champions stat-point spreads ("32/0/2/32/0/0") aren't in Nature:EVs form.
    if (parts.length < 2) {
      return ["", statsSpread];
    }
    var evs = parts[1].replace(/\s/g, "").split("/");
    var evSpreadArr = [];
    if (evs[0] !== "0") evSpreadArr.push(evs[0] + " HP");
    if (evs[1] !== "0") evSpreadArr.push(evs[1] + " Atk");
    if (evs[2] !== "0") evSpreadArr.push(evs[2] + " Def");
    if (evs[3] !== "0") evSpreadArr.push(evs[3] + " SpA");
    if (evs[4] !== "0") evSpreadArr.push(evs[4] + " SpD");
    if (evs[5] !== "0") evSpreadArr.push(evs[5] + " Spe");
    return [naturePart, evSpreadArr.join(" / ")];
  }
  window.toShowdownSpread = toShowdownSpread;

  var statOrder = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"];

  function emptyStatValues() {
    return {
      HP: "0",
      Atk: "0",
      Def: "0",
      SpA: "0",
      SpD: "0",
      Spe: "0",
    };
  }

  function parseStatLabel(label) {
    var match = String(label)
      .trim()
      .match(/^(\d+)\s*([+-])?\s+(HP|Atk|Def|SpA|SpD|Spe)$/);
    if (!match) return null;
    return {
      value: match[1],
      diff: match[2] || " ",
      stat: match[3],
    };
  }

  function parseSpreadValues(spread) {
    var values = emptyStatValues();
    String(spread || "")
      .split("/")
      .forEach(function (part) {
        var parsed = parseStatLabel(part);
        if (parsed) values[parsed.stat] = parsed.value;
      });
    return values;
  }

  function formatSpreadValues(values) {
    var spreadParts = [];
    statOrder.forEach(function (stat) {
      var value = values[stat] || "0";
      if (parseInt(value, 10) > 0) {
        spreadParts.push(value + " " + stat);
      }
    });
    return spreadParts.join(" / ");
  }

  function parseEVCategorySelection(label) {
    var selection = {
      values: emptyStatValues(),
      affectedStats: [],
      natureStat: "",
      diff: " ",
    };
    String(label || "")
      .split("/")
      .forEach(function (part) {
        var parsed = parseStatLabel(part);
        if (!parsed) return;
        selection.values[parsed.stat] = parsed.value;
        selection.affectedStats.push(parsed.stat);
        if (parsed.stat !== "HP") {
          selection.natureStat = parsed.stat;
          selection.diff = parsed.diff;
        }
      });
    return selection;
  }

  function updateSpeedIVsForCurrentSpread() {
    if (window.isChampions) {
      currentIVs = "";
      return;
    }
    var values = parseSpreadValues(currentEVSpread);
    if (
      ["Brave", "Relaxed", "Quiet", "Sassy"].includes(currentNature) &&
      values.Spe === "0"
    ) {
      currentIVs = "\nIVs: 0 Spe";
    } else {
      currentIVs = "";
    }
  }

  function applyEVCategorySelection(label, clearSelection) {
    var selection = parseEVCategorySelection(label);
    if (selection.affectedStats.length === 0) return;

    var values = parseSpreadValues(currentEVSpread);
    selection.affectedStats.forEach(function (stat) {
      values[stat] = clearSelection ? "0" : selection.values[stat];
    });

    if (selection.natureStat) {
      currentNature = changeNature(
        currentNature,
        selection.natureStat,
        clearSelection ? " " : selection.diff
      );
    }
    currentEVSpread = formatSpreadValues(values);
    updateSpeedIVsForCurrentSpread();
  }

  function initExportState() {
    currentPokemonName = window.currentPokemonName;
    currentItem = window.currentItem;
    currentAbility = window.currentAbility;
    currentMoves = window.initialMoves ? window.initialMoves.slice() : [];
    currentNature = "";
    currentEVSpread = "";
    currentIVs = "";
    currentTeraType = "";
    currentLevel = "";

    if (window.initialSpread !== "") {
      var spreadResult = toShowdownSpread(window.initialSpread);
      currentNature = spreadResult[0];
      currentEVSpread = spreadResult[1];
    }
    if (window.isChampionsGame) {
      // Alignment (nature) is provided separately from the stat-point spread.
      currentNature = window.initialNature || "";
    }
    if (window.initialSpread !== "" && !window.isChampions) {
      var sp = window.initialSpread.split(":");
      var evs = sp[1].replace(/\s/g, "").split("/");
      if (
        ["Brave", "Relaxed", "Quiet", "Sassy"].includes(currentNature) &&
        evs[5] == "0"
      ) {
        currentIVs = "\nIVs: 0 Spe";
      } else {
        currentIVs = "";
      }
    }
    if (
      window.teraType &&
      window.teraType !== "" &&
      window.teraType !== "Nothing"
    ) {
      currentTeraType = "\nTera Type: " + window.teraType;
    } else {
      currentTeraType = "";
    }
    // The level Showdown plays the format at (munchstats/battle_rules.py). A
    // set that does not say is level 100.
    var level = (window.calcRules || {}).level;
    if (level && level !== 100) {
      currentLevel = "\nLevel: " + level;
    }
  }
  initExportState();

  // Convert a Champions stat-point spread ("32/0/2/32/0/0") to a readable
  // "32 HP / 2 Def / 32 SpA" string (non-zero stats only).
  function formatChampionsStatPoints(spread) {
    var labels = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"];
    var parts = String(spread || "").split("/");
    var out = [];
    for (var i = 0; i < labels.length; i++) {
      var v = parseInt(parts[i], 10);
      if (v > 0) out.push(v + " " + labels[i]);
    }
    return out.join(" / ");
  }

  function generateChampionsSet() {
    var s = currentPokemonName;
    if (currentItem && currentItem !== "Nothing") {
      s += " @ " + currentItem;
    }
    if (currentAbility) {
      s += "\nAbility: " + currentAbility;
    }
    s += "\nLevel: 50";
    var evs = formatChampionsStatPoints(currentEVSpread);
    if (evs) s += "\nEVs: " + evs;
    if (currentNature) s += "\n" + currentNature + " Nature";
    currentMoves.forEach(function (move) {
      s += "\n- " + move;
    });
    return s;
  }

  function generateShowdownSet() {
    if (window.isChampionsGame) {
      return generateChampionsSet();
    }
    // Only lines that say something, as Showdown writes them. Gens 1 and 2 have
    // no abilities or natures, though their stats fill one in, and the Let's Go
    // games have no abilities. Elsewhere "No Ability" is a real pick (Hackmons).
    var oldGame = (window.calcRules || {}).generation <= 2;
    var noAbility = oldGame || !currentAbility ||
      (currentAbility === "No Ability" && /letsgo/.test(window.selectedFormat));
    var showdownSet = currentPokemonName;
    if (currentItem && currentItem !== "Nothing") {
      showdownSet += " @ " + currentItem;
    }
    if (!noAbility) showdownSet += "\nAbility: " + currentAbility;
    showdownSet += currentLevel;
    showdownSet += currentTeraType;
    if (currentEVSpread) showdownSet += "\nEVs: " + currentEVSpread;
    if (currentNature && !oldGame) {
      showdownSet += "\n" + currentNature + " Nature" + currentIVs;
    }
    currentMoves.forEach(function (move) {
      showdownSet += "\n- " + move;
    });
    return showdownSet;
  }

  function updateShowdownSet() {
    var el = document.getElementById("showdown-set");
    if (el) el.value = generateShowdownSet();
  }
  updateShowdownSet();

  // ========== SEARCH INPUTS ==========
  var initialPokemonListItems = $("#pokemon-list li").get();

  $("#pokemonSearchInput").on("input", function () {
    var query = $(this).val().toLowerCase();
    var filteredItems = initialPokemonListItems.filter(function (item) {
      return $(item).text().toLowerCase().includes(query);
    });
    $("#pokemon-list").empty().append(filteredItems);
  });
  document
    .getElementById("pokemonSearchInput")
    .addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.keyCode === 13) {
        event.preventDefault();
      }
    });
  document
    .getElementById("metaSearchInput")
    .addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.keyCode === 13) {
        event.preventDefault();
      }
    });

  // ========== FORMAT LIST ==========
  // One box, three lists: today's formats, the formats of the old month on
  // screen, and past formats, each with the month it opens on. The page brings
  // the formats of its own month. The others come from /api/past-formats the
  // first time they are needed. The search looks in all of them.
  var formatViews = $('.source-sub[data-for="showdown"]');
  var formatView = formatViews.find(".active").attr("data-view") || "current";
  var pageFormats = [];
  var allFormats = null, allFormatsLoad = null, allFormatsFailed = false;
  var monthLabels = {};
  $("#month-select option").each(function () { monthLabels[this.value] = $(this).text(); });
  $("#meta-list li").each(function () {
    var button = this.querySelector("button");
    if (!button) pageFormats.push([$(this).text(), []]);
    else pageFormats[pageFormats.length - 1][1].push(
      [button.getAttribute("data-code"), $(button).text(), this.getAttribute("data-name")]);
  });

  function onOldMonth() {
    return !!window.latestMonth && currentMonth !== window.latestMonth;
  }

  function loadAllFormats() {
    if (!formatViews.length || allFormats || allFormatsLoad) return;
    allFormatsFailed = false;
    allFormatsLoad = msFetchJson("/api/past-formats").then(function (lists) {
      allFormats = lists;
    }).catch(function (error) {
      console.error(error);
      allFormatsFailed = true;
    }).then(function () {
      allFormatsLoad = null;
      renderFormatList();
    });
  }

  // The groups of one list, or null while they are not here yet.
  function formatGroups(view) {
    if (view === "past") return allFormats && allFormats.past;
    if (view === "current" && onOldMonth()) return allFormats && allFormats.current;
    return pageFormats;
  }

  function searchWords(text) {
    return text.normalize("NFD").replace(/[\u0300-\u036f'\u2019]/g, "").toLowerCase()
      .split(/[^a-z0-9]+/).filter(Boolean);
  }

  // Every word typed has to start a word of the name, in any order: "gen 9 ou"
  // finds "[Gen 9] OU" and not "Doubles". A single letter or digit has to be
  // the whole word: the "e" of "reg e" is not the one of "Mega Evolution".
  function formatMatches(text, words) {
    var names = searchWords(text);
    return words.every(function (word) {
      return names.some(function (name) {
        return word.length > 1 ? name.startsWith(word) : name === word;
      });
    });
  }

  function formatRowHTML(format, view) {
    var month = view === "past" ? format[3] : view === "current" ? window.latestMonth : currentMonth;
    var active = format[0] === currentFormatCode &&
      (view === "past" ? onOldMonth() : currentMonth === month);
    return '<li><button type="button" onclick="selectMeta(' + jsArg(format[0]) + "," +
      jsArg(month) + "," + jsArg(view) + ')" class="meta-button' + (active ? " active" : "") + '">' +
      esc(format[1]) +
      (view === "past" ? '<span class="format-month">' + esc(format[4]) + "</span>" : "") +
      "</button></li>";
  }

  function renderFormatList() {
    formatViews.find("button").each(function () {
      var view = this.getAttribute("data-view");
      $(this).toggleClass("active", view === formatView);
      if (view === "month") {
        this.hidden = !onOldMonth();
        this.textContent = monthLabels[currentMonth] || currentMonth;
      }
    });
    var words = searchWords($("#metaSearchInput").val()).filter(function (word) {
      return ["and", "usage", "stats"].indexOf(word) === -1;
    });
    var views = [formatView];
    if (words.length) {
      loadAllFormats();
      ["month", "current", "past"].forEach(function (view) {
        if (view === formatView || (view === "month" && !onOldMonth())) return;
        if (view !== "past" || formatViews.length) views.push(view);
      });
    }
    var titles = {
      current: t("Current formats"), past: t("Past formats"),
      month: monthLabels[currentMonth] || currentMonth,
    };
    var html = "", waiting = false;
    views.forEach(function (view) {
      var groups = formatGroups(view);
      if (!groups) {
        waiting = true;
        return;
      }
      groups.forEach(function (group) {
        var found = group[1].filter(function (format) { return formatMatches(format[2], words); });
        if (!found.length) return;
        html += '<li class="list-heading">' +
          esc((words.length ? titles[view] + " · " : "") + group[0]) + "</li>" +
          found.map(function (format) { return formatRowHTML(format, view); }).join("");
      });
    });
    if (waiting && allFormatsFailed) {
      html += '<li class="list-note">' + t("The past formats could not be loaded.") +
        ' <button type="button" class="list-retry">' + t("Try again") + "</button></li>";
    } else if (waiting) {
      loadAllFormats();
      html += '<li class="list-note">' + t("Loading past formats...") + "</li>";
    } else if (!html) {
      html = '<li class="list-note">' + t("No formats found.") + "</li>";
    }
    $("#meta-list").html(html).parent().scrollTop(0);
    if (!words.length) msShowActive(document.querySelector(".left > .meta-list"));
  }

  $("#metaSearchInput").on("focus", loadAllFormats).on("input", renderFormatList);
  $("#meta-list").on("click", ".list-retry", function () {
    allFormatsFailed = false;
    renderFormatList();
  });
  formatViews.on("click", "button", function () {
    formatView = this.getAttribute("data-view");
    $("#metaSearchInput").val("");
    allFormatsFailed = false;
    renderFormatList();
  });

  // After a load: stay on the list the visitor was using, if it still fits
  // what is on screen.
  function updateFormatList(data, view) {
    pageFormats = data.format_groups;
    window.latestMonth = data.latest_month;
    if (!view || (view === "month" && !onOldMonth()) || (view === "current" && onOldMonth())) {
      view = !onOldMonth() ? "current" : data.past_month && formatViews.length ? "past" : "month";
    }
    formatView = view;
    $("#metaSearchInput").val("");
    renderFormatList();
  }

  // The months this format was played in come first, then all the others.
  function updateMonthSelect(data) {
    function options(months) {
      return months.map(function (month) {
        return '<option value="' + esc(month) + '">' + esc(monthLabels[month] || month) + "</option>";
      }).join("");
    }
    var played = data.format_months.map(function (entry) { return entry[0]; });
    var others = data.available_months.slice().reverse().filter(function (month) {
      return played.indexOf(month) === -1;
    });
    $("#month-select").html(!played.length ? options(others)
      : '<optgroup label="' + esc(data.selected_format[1]) + '">' + options(played) +
        '</optgroup><optgroup label="' + esc(t("Other months")) + '">' + options(others) + "</optgroup>");
    var battles = 0;
    data.format_months.forEach(function (entry) {
      if (entry[0] === data.selected_month) battles = entry[1];
    });
    var note = data.past_month === data.selected_month
      ? t("Last busy month, {n} battles") : t("{n} battles");
    $("#month-note").prop("hidden", !battles || !!data.is_champions_game)
      .text(note.replace("{n}", battles.toLocaleString(document.documentElement.lang)));
  }

  // ========== SOURCE BUTTONS ==========
  // In-Game and Showdown are this page with other data, so those buttons load
  // it in place; each remembers the format last open there. Tournaments is a
  // page of its own, and the Pokemon being viewed goes along.
  $(".source-switch a").on("click", function (event) {
    if (!msPlainClick(event)) return;
    event.preventDefault();
    var format = this.getAttribute("data-format");
    if (!format) {
      location.href = this.getAttribute("href") + "?pokemon=" + encodeURIComponent(currentPokemonName);
    } else if (format !== currentFormatCode) {
      selectMeta(format, this.getAttribute("data-month"));
    }
  });

  function updateSourceSwitch(data) {
    var source = data.is_champions_game ? "ingame" : "showdown";
    var format = data.selected_format[0];
    $(".source-tab").each(function () {
      var on = this.getAttribute("data-source") === source;
      $(this).toggleClass("active", on);
      if (on) {
        this.setAttribute("aria-current", "page");
        this.setAttribute("data-format", format);
        // A past format is not in the month the other buttons lead to.
        this.setAttribute("data-month", data.past_month && onOldMonth() ? currentMonth : "");
      } else {
        this.removeAttribute("aria-current");
      }
    });
    $(".source-sub").each(function () {
      this.hidden = this.getAttribute("data-for") !== source;
    });
    $("a.source-sub-btn").each(function () {
      $(this).toggleClass("active", this.getAttribute("data-format") === format);
    });
    $(".left").toggleClass("ingame", source === "ingame");
    $("#info-month").toggle(source !== "ingame");
  }

  // The month list shows the month on screen, also after a load that failed.
  function syncMonthSelect() {
    var select = document.getElementById("month-select");
    if (select && currentMonth) select.value = currentMonth;
  }

  // ========== NATURE HELPER ==========
  function changeNature(currentNatureVal, stat, diff) {
    var attackNatures = ["Adamant", "Naughty", "Lonely", "Brave"];
    var defenseNatures = ["Relaxed", "Bold", "Impish", "Lax"];
    var spAttackNatures = ["Modest", "Mild", "Quiet", "Rash"];
    var spDefenseNatures = ["Sassy", "Gentle", "Calm", "Careful"];
    var speedNatures = ["Timid", "Hasty", "Jolly", "Naive"];
    var attackNaturesM = ["Bold", "Timid", "Modest", "Calm"];
    var defenseNaturesM = ["Lonely", "Hasty", "Mild", "Gentle"];
    var spAttackNaturesM = ["Adamant", "Impish", "Jolly", "Careful"];
    var spDefenseNaturesM = ["Naughty", "Lax", "Naive", "Rash"];
    var speedNaturesM = ["Brave", "Relaxed", "Quiet", "Sassy"];
    var naturesForStat = [];
    if (diff === "+") {
      if (stat === "Atk") naturesForStat = attackNatures;
      if (stat === "SpA") naturesForStat = spAttackNatures;
      if (stat === "Spe") naturesForStat = speedNatures;
      if (stat === "Def") naturesForStat = defenseNatures;
      if (stat === "SpD") naturesForStat = spDefenseNatures;
      var minusLists = [
        attackNaturesM,
        defenseNaturesM,
        spAttackNaturesM,
        spDefenseNaturesM,
        speedNaturesM,
      ];
      for (var i = 0; i < minusLists.length; i++) {
        if (minusLists[i].includes(currentNatureVal)) {
          var filtered = naturesForStat.filter(function (n) {
            return minusLists[i].includes(n);
          });
          return filtered.length ? filtered[0] : naturesForStat[0];
        }
      }
      return naturesForStat[0];
    }
    if (diff === "-") {
      if (stat === "Atk") naturesForStat = attackNaturesM;
      if (stat === "SpA") naturesForStat = spAttackNaturesM;
      if (stat === "Spe") naturesForStat = speedNaturesM;
      if (stat === "Def") naturesForStat = defenseNaturesM;
      if (stat === "SpD") naturesForStat = spDefenseNaturesM;
      var plusLists = [
        attackNatures,
        defenseNatures,
        spAttackNatures,
        spDefenseNatures,
        speedNatures,
      ];
      for (var j = 0; j < plusLists.length; j++) {
        if (plusLists[j].includes(currentNatureVal)) {
          var filtered2 = naturesForStat.filter(function (n) {
            return plusLists[j].includes(n);
          });
          return filtered2.length ? filtered2[0] : naturesForStat[0];
        }
      }
      return naturesForStat[0];
    }
    if (diff === " ") {
      if (
        stat === "Atk" &&
        (attackNatures.includes(currentNatureVal) ||
          attackNaturesM.includes(currentNatureVal))
      )
        return "Hardy";
      if (
        stat === "Def" &&
        (defenseNatures.includes(currentNatureVal) ||
          defenseNaturesM.includes(currentNatureVal))
      )
        return "Hardy";
      if (
        stat === "SpA" &&
        (spAttackNatures.includes(currentNatureVal) ||
          spAttackNaturesM.includes(currentNatureVal))
      )
        return "Hardy";
      if (
        stat === "SpD" &&
        (spDefenseNatures.includes(currentNatureVal) ||
          spDefenseNaturesM.includes(currentNatureVal))
      )
        return "Hardy";
      if (
        stat === "Spe" &&
        (speedNatures.includes(currentNatureVal) ||
          speedNaturesM.includes(currentNatureVal))
      )
        return "Hardy";
      return currentNatureVal;
    }
  }
  window.changeNature = changeNature;

  function natureSuffixForStat(stat, natureVal) {
    var boostedNatures = {
      Atk: ["Naughty", "Adamant", "Lonely", "Brave"],
      Def: ["Bold", "Relaxed", "Impish", "Lax"],
      SpA: ["Modest", "Mild", "Quiet", "Rash"],
      SpD: ["Calm", "Gentle", "Sassy", "Careful"],
      Spe: ["Timid", "Hasty", "Jolly", "Naive"],
    };
    var loweredNatures = {
      Atk: ["Bold", "Timid", "Modest", "Calm"],
      Def: ["Lonely", "Hasty", "Mild", "Gentle"],
      SpA: ["Adamant", "Impish", "Jolly", "Careful"],
      SpD: ["Naughty", "Lax", "Naive", "Rash"],
      Spe: ["Brave", "Relaxed", "Quiet", "Sassy"],
    };
    if (boostedNatures[stat] && boostedNatures[stat].includes(natureVal)) {
      return "+";
    }
    if (loweredNatures[stat] && loweredNatures[stat].includes(natureVal)) {
      return "-";
    }
    return "";
  }

  function currentStatPointLabels() {
    var values = parseSpreadValues(currentEVSpread);
    return [
      values.Atk + natureSuffixForStat("Atk", currentNature) + " Atk",
      values.SpA + natureSuffixForStat("SpA", currentNature) + " SpA",
      values.Spe + natureSuffixForStat("Spe", currentNature) + " Spe",
      values.HP +
        " HP / " +
        values.Def +
        natureSuffixForStat("Def", currentNature) +
        " Def",
      values.HP +
        " HP / " +
        values.SpD +
        natureSuffixForStat("SpD", currentNature) +
        " SpD",
    ];
  }

  // ========== HIGHLIGHT HELPERS ==========
  function updateMoveHighlights() {
    $(".export-button").each(function () {
      var data = JSON.parse($(this).attr("export-data") || "{}");
      if (typeof data.move === "string") {
        if (currentMoves.includes(data.move)) {
          $(this).addClass("selected");
        } else {
          $(this).removeClass("selected");
        }
      }
    });
  }
  function updateAbilityHighlights() {
    $(".export-button").each(function () {
      var data = JSON.parse($(this).attr("export-data") || "{}");
      if (typeof data.ability === "string") {
        if (data.ability === currentAbility) {
          $(this).addClass("selected");
        } else {
          $(this).removeClass("selected");
        }
      }
    });
  }
  function updateItemHighlights() {
    $(".export-button").each(function () {
      var data = JSON.parse($(this).attr("export-data") || "{}");
      if (typeof data.item === "string") {
        if (data.item === currentItem) {
          $(this).addClass("selected");
        } else {
          $(this).removeClass("selected");
        }
      }
    });
  }
  function updateSpreadHighlights() {
    $(".export-button").each(function () {
      var data = JSON.parse($(this).attr("export-data") || "{}");
      if (typeof data.spread === "string") {
        var temp = toShowdownSpread(data.spread);
        // Champions spreads have no nature attached — match on the spread alone.
        var matches = window.isChampionsGame
          ? temp[1] === currentEVSpread
          : temp[0] === currentNature && temp[1] === currentEVSpread;
        if (matches) {
          $(this).addClass("selected");
        } else {
          $(this).removeClass("selected");
        }
      }
    });
  }
  function updateNatureHighlights() {
    $(".export-button").each(function () {
      var data = JSON.parse($(this).attr("export-data") || "{}");
      if (typeof data.nature === "string") {
        if (data.nature === currentNature) {
          $(this).addClass("selected");
        } else {
          $(this).removeClass("selected");
        }
      }
    });
  }
  function updateEVHighlights() {
    var selectedStats = currentStatPointLabels();
    $(".export-button").each(function () {
      var data = JSON.parse($(this).attr("export-data") || "{}");
      if (typeof data.ev === "string") {
        if (selectedStats.includes(data.ev)) {
          $(this).addClass("selected");
        } else {
          $(this).removeClass("selected");
        }
      }
    });
  }
  function updateAllHighlights() {
    updateMoveHighlights();
    updateAbilityHighlights();
    updateItemHighlights();
    updateSpreadHighlights();
    updateNatureHighlights();
    updateEVHighlights();
  }
  updateAllHighlights();

  // ========== EXPORT BUTTON HANDLER (event delegation) ==========
  $(document).on("click", ".export-button", function () {
    var exportDataText = $(this).attr("export-data");
    var exportData = JSON.parse(exportDataText);
    if (typeof exportData.ev === "string") {
      applyEVCategorySelection(exportData.ev, $(this).hasClass("selected"));
      updateSpreadHighlights();
      updateNatureHighlights();
      updateEVHighlights();
    }
    if (typeof exportData.item === "string") {
      if ($(this).hasClass("selected")) {
        currentItem = window.currentItem;
      } else {
        currentItem = exportData.item;
      }
      updateItemHighlights();
    }
    if (typeof exportData.ability === "string") {
      if ($(this).hasClass("selected")) {
        currentAbility = window.currentAbility;
      } else {
        currentAbility = exportData.ability;
      }
      updateAbilityHighlights();
    }
    if (typeof exportData.nature === "string") {
      currentNature = exportData.nature;
      if (!window.isChampions) {
        var speed_evs = currentEVSpread.includes("Spe");
        if (
          ["Brave", "Relaxed", "Quiet", "Sassy"].includes(currentNature) &&
          !speed_evs
        ) {
          currentIVs = "\nIVs: 0 Spe";
        } else {
          currentIVs = "";
        }
      }
      updateSpreadHighlights();
      updateNatureHighlights();
      updateEVHighlights();
    }
    if (typeof exportData.tera === "string") {
      currentTeraType = "\nTera Type: " + exportData.tera;
    }
    if (typeof exportData.move === "string" && exportData.move != "Nothing") {
      if ($(this).hasClass("selected")) {
        var pos = currentMoves.indexOf(exportData.move);
        if (pos !== -1) currentMoves.splice(pos, 1);
      } else {
        currentMoves.push(exportData.move);
        if (currentMoves.length > 4) currentMoves.shift();
      }
      updateMoveHighlights();
    }
    if (typeof exportData.spread === "string") {
      var wasSelected = $(this).hasClass("selected");
      var srcSpread = wasSelected ? window.initialSpread : exportData.spread;
      if (srcSpread !== "") {
        var conv = toShowdownSpread(srcSpread);
        // Champions stat alignment is independent of the stat-point spread.
        if (!window.isChampionsGame) currentNature = conv[0];
        currentEVSpread = conv[1];
      }
      if (!window.isChampions) {
        var spreadToCheck = wasSelected
          ? window.initialSpread
          : exportData.spread;
        if (spreadToCheck) {
          var sp = spreadToCheck.split(":");
          var evs = sp[1].replace(/\s/g, "").split("/");
          if (
            ["Brave", "Relaxed", "Quiet", "Sassy"].includes(currentNature) &&
            evs[5] == "0"
          ) {
            currentIVs = "\nIVs: 0 Spe";
          } else {
            currentIVs = "";
          }
        }
      }
      updateSpreadHighlights();
      updateNatureHighlights();
      updateEVHighlights();
    }
    updateShowdownSet();
  });

  // ========== COPY BUTTON (event delegation) ==========
  $(document).on("click", "#copy-button", function () {
    var textToCopy = document.getElementById("showdown-set").value;
    navigator.clipboard.writeText(textToCopy).then(function () {
      document.getElementById("copy-button").textContent = t("Copied!");
    });
    setTimeout(function () {
      document.getElementById("copy-button").textContent =
        t("Copy Pokemon to Clipboard");
    }, 2000);
  });

  // ========== EV SELECTION ==========
  window.selectEVs = function (evType) {
    var evCategories = ["hp", "atk", "def", "spa", "spd", "spe"];
    evCategories.forEach(function (cat) {
      var elements = document.getElementsByClassName("evs_" + cat);
      for (var i = 0; i < elements.length; i++) {
        elements[i].hidden = true;
      }
    });
    var selectedElements = document.getElementsByClassName("evs_" + evType);
    for (var i = 0; i < selectedElements.length; i++) {
      selectedElements[i].hidden = false;
    }
    var evButtonIds = ["atk_evs", "spa_evs", "spe_evs", "def_evs", "spd_evs"];
    evButtonIds.forEach(function (id) {
      var btn = document.getElementById(id);
      if (btn) btn.classList.remove("underline");
    });
    var activeBtn = document.getElementById(evType + "_evs");
    if (activeBtn) activeBtn.classList.add("underline");
  };

  // ========== HTML ESCAPE HELPER ==========
  function esc(str) {
    if (str == null) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // A name inside an onclick="..." handler: written as a JavaScript string,
  // then escaped for the attribute, since the browser undoes them in the
  // opposite order.
  function jsArg(name) {
    return esc(JSON.stringify(String(name)));
  }

  // ========== DOM BUILDERS ==========
  function buildInfoPanelHTML(data) {
    var typesHTML = "";
    if (data.pokemon_types) {
      data.pokemon_types.forEach(function (type) {
        typesHTML +=
          '<div class="type-' + esc(type) + '">' + esc(type) + "</div>";
      });
    }
    var sprite = data.current_pokemon[3];
    // Usage/Rank/Rating don't apply to in-game Champions data (empty values /
    // no rating options) — omit each stat that isn't present.
    var statsHTML = "";
    var usage = data.current_pokemon[1];
    if (usage !== "") {
      // "31.0%", as the page itself writes it
      if (Number.isInteger(usage)) usage = usage.toFixed(1);
      statsHTML +=
        '<div class="info-stat"><span class="info-stat-label">' + t("Usage") + '</span><span class="info-stat-value">' +
        usage + "%</span></div>";
    }
    if (data.current_pokemon[2] !== "") {
      statsHTML +=
        '<div class="info-stat"><span class="info-stat-label">' + t("Rank") + '</span><span class="info-stat-value">#' +
        data.current_pokemon[2] + "</span></div>";
    }
    if (data.rating_options && data.rating_options.length > 0) {
      statsHTML +=
        '<div class="info-stat"><span class="info-stat-label">' + t("Rating") + '</span><span class="info-stat-value">' +
        esc(data.selected_rating) + "+</span></div>";
    }
    return (
      '<div class="info-pokemon-header">' +
      '<div class="info-pokemon-center">' +
      '<div class="image-pokemon" style="background-position: ' +
      sprite[1] * -40 + "px " + sprite[0] * -30 + 'px;"></div>' +
      '<div class="info-pokemon-name">' + esc(data.current_pokemon[0]) + "</div>" +
      '<div class="info-types">' + typesHTML + "</div>" +
      "</div>" +
      "</div>" +
      '<div class="info-stats-row">' + statsHTML + "</div>" +
      '<div class="info-format">' + esc(data.selected_format[1]) + "</div>"
    );
  }

  function buildRatingButtonsHTML(options, selected) {
    var html =
      '<input type="hidden" name="rating_value" id="selectedRating" value="' +
      esc(selected) +
      '">';
    options.forEach(function (rate) {
      html +=
        '<button type="button" onclick="selectRating(\'' +
        esc(rate) +
        '\')" class="rating-button' +
        (String(rate) === String(selected) ? " active" : "") +
        '">' +
        esc(rate) +
        "+</button>\n";
    });
    return html;
  }

  function buildPokemonListHTML(pokemonNames) {
    var html = "";
    pokemonNames.forEach(function (pokemon) {
      var sprite = pokemon[2];
      html +=
        '<li><button type="button" onclick="selectPokemon(' +
        jsArg(pokemon[0]) +
        ')" class="pokemon-button' +
        (pokemon[0] === window.currentPokemonName ? " active" : "") +
        '" style="padding: 2px 8px;">' +
        '<div class="image-pokemon" style="background-position: ' +
        sprite[1] * -40 +
        "px " +
        sprite[0] * -30 +
        'px;">' +
        '<span class="left-text" style="padding-left: 48px;">' +
        esc(pokemon[0]) +
        "</span>" +
        "</div>" +
        '<span class="right-text">' +
        (pokemon[3] === "up" ? '<span class="trend-up">&#9650;</span> ' :
         pokemon[3] === "down" ? '<span class="trend-down">&#9660;</span> ' :
         pokemon[3] === "same" ? '<span class="trend-same">-</span> ' : '') +
        pokemon[1] +
        (pokemon[1] && String(pokemon[1])[0] !== "#" ? "%" : "") +
        "</span>" +
        "</button></li>\n";
    });
    return html;
  }

  function buildBaseStatsHTML(stats) {
    if (!stats || stats.length === 0) return "<h2>" + t("Base Stats") + "</h2>";
    var labels = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"];
    var fills = ["hp", "atk", "def", "spa", "spd", "spe"];
    var html = "<h2>" + t("Base Stats") + "</h2>";
    labels.forEach(function (label, i) {
      html +=
        '<div class="bar-container">' +
        '<div class="left-container">' +
        '<span class="bar-text-left" style="width: 30px;">' +
        label +
        "</span>" +
        '<div class="bar-fill ' +
        fills[i] +
        '-fill" style="width: ' +
        (stats[i] / 255) * 81 +
        '%;"></div>' +
        "</div>" +
        '<span class="bar-text-right">' +
        stats[i] +
        "</span>" +
        "</div>";
    });
    return html;
  }

  function buildMovesHTML(moves) {
    if (!moves || moves.length === 0) return "";
    var html = "<h2>" + t("Moves") + "</h2><div class=\"Data\"><ul>";
    moves.forEach(function (move) {
      html +=
        '<li><button type="button" class="export-button has-tooltip" export-data=\'' +
        JSON.stringify({ move: move[0] }).replace(/'/g, "&#39;") +
        "' data-tooltip=\"" +
        esc(move[2]) +
        '">' +
        '<span class="left-text">' +
        esc(move[0]) +
        "</span>" +
        '<span class="right-text">' +
        move[1] +
        "%</span>" +
        "</button></li>";
    });
    html += "</ul></div>";
    return html;
  }

  function buildTeammatesHTML(teammates) {
    if (!teammates || teammates.length === 0) return "";
    var html = "<h2>" + t("Teammates") + "</h2><div class=\"Data\"><ul>";
    teammates.forEach(function (team) {
      var sprite = team[2];
      html +=
        '<li><button type="button" onclick="selectPokemon(' +
        jsArg(team[0]) +
        ')" class="pokemon-button" style="padding: 2px 8px;">' +
        '<div class="image-pokemon" style="background-position: ' +
        sprite[1] * -40 +
        "px " +
        sprite[0] * -30 +
        'px;">' +
        '<span class="left-text" style="padding-left: 48px;">' +
        esc(team[0]) +
        "</span>" +
        "</div>" +
        '<span class="right-text">' +
        team[1] +
        (team[1] && String(team[1])[0] !== "#" ? "%" : "") +
        "</span>" +
        "</button></li>";
    });
    html += "</ul></div>";
    return html;
  }

  function buildItemsHTML(items, abilities) {
    if (
      !items ||
      items.length === 0 ||
      !abilities ||
      abilities[0][0] === "Nothing"
    )
      return "";
    var html = "<h2>" + t("Items") + "</h2><div class=\"Data\"><ul>";
    items.forEach(function (item) {
      var sprite = item[3];
      html +=
        '<li><button type="button" class="export-button has-tooltip" export-data=\'' +
        JSON.stringify({ item: item[0] }).replace(/'/g, "&#39;") +
        "' data-tooltip=\"" +
        esc(item[2]) +
        '">' +
        '<div class="image-item" style="background-position: ' +
        sprite[1] * -24 +
        "px " +
        sprite[0] * -24 +
        'px;">' +
        '<span class="left-text" style="padding-left: 32px;">' +
        esc(item[0]) +
        "</span>" +
        "</div>" +
        '<span class="right-text">' +
        item[1] +
        "%</span>" +
        "</button></li>";
    });
    html += "</ul></div>";
    return html;
  }

  function buildAbilitiesHTML(abilities) {
    if (
      !abilities ||
      abilities.length === 0 ||
      abilities[0][0] === "Nothing"
    )
      return "";
    var html = "<h2>" + t("Abilities") + "</h2><div class=\"Data\"><ul>";
    abilities.forEach(function (ability) {
      html +=
        '<li><button type="button" class="export-button has-tooltip" export-data=\'' +
        JSON.stringify({ ability: ability[0] }).replace(/'/g, "&#39;") +
        "' data-tooltip=\"" +
        esc(ability[2]) +
        '">' +
        '<span class="left-text">' +
        esc(ability[0]) +
        "</span>" +
        '<span class="right-text">' +
        ability[1] +
        "%</span>" +
        "</button></li>";
    });
    html += "</ul></div>";
    return html;
  }

  function buildSpreadsHTML(spreads, isChampions) {
    if (!spreads || spreads.length === 0) return "";
    var html =
      "<h2>" +
      t(isChampions ? "Stat Point Spreads" : "EV Spreads") +
      "</h2><div class=\"Data\"><ul>";
    spreads.forEach(function (spread) {
      html +=
        "<li><button type=\"button\" export-data='" +
        JSON.stringify({ spread: spread[0] }).replace(/'/g, "&#39;") +
        "' class=\"export-button\">" +
        '<span class="left-text' + (spread[0].length > 26 ? " long-text" : "") + '">' +
        esc(spread[0]) +
        "</span>" +
        '<span class="right-text">' +
        spread[1] +
        "%</span>" +
        "</button></li>";
    });
    html += "</ul></div>";
    return html;
  }

  function buildNaturesHTML(natures) {
    if (!natures || natures.length === 0) return "";
    var html = "<h2>" + t("Natures") + "</h2><div class=\"Data\"><ul>";
    natures.forEach(function (nature) {
      html +=
        '<li><button type="button" class="export-button has-tooltip" export-data=\'' +
        JSON.stringify({ nature: nature[0] }).replace(/'/g, "&#39;") +
        "' data-tooltip=\"" +
        esc(nature[2]) +
        '">' +
        '<span class="left-text">' +
        esc(nature[0]) +
        "</span>" +
        '<span class="right-text">' +
        nature[1] +
        "%</span>" +
        "</button></li>";
    });
    html += "</ul></div>";
    return html;
  }

  function buildEvsHTML(evs, isChampions) {
    if (!evs || !evs[0] || evs[0].length === 0) return "";
    var categories = ["atk", "spa", "spe", "def", "spd"];
    var html =
      '<h2 style="margin-bottom: 5px;">' +
      t(isChampions ? "Top Points By Category" : "Top EVs By Category") +
      "</h2>";
    html +=
      '<button type="button" id="atk_evs" onclick="selectEVs(\'atk\')" value="atk" class="ev-button">ATK</button>';
    html +=
      '<button type="button" id="spa_evs" onclick="selectEVs(\'spa\')" value="spa" class="ev-button">SPA</button>';
    html +=
      '<button type="button" id="spe_evs" onclick="selectEVs(\'spe\')" value="spe" class="ev-button underline">SPE</button>';
    html +=
      '<button type="button" id="def_evs" onclick="selectEVs(\'def\')" value="def" class="ev-button">HP+DEF</button>';
    html +=
      '<button type="button" id="spd_evs" onclick="selectEVs(\'spd\')" value="spd" class="ev-button">HP+SPD</button>';
    html += '<div class="Data" style="height: 188px;"><ul>';
    evs.forEach(function (evCategory, idx) {
      var cat = categories[idx];
      var hidden = cat !== "spe" ? " hidden" : "";
      evCategory.forEach(function (evSet) {
        html +=
          '<li class="evs_' +
          cat +
          '"' +
          hidden +
          ">" +
          "<button type=\"button\" class=\"export-button\" export-data='" +
          JSON.stringify({ ev: evSet[0] }).replace(/'/g, "&#39;") +
          "'>" +
          '<span class="left-text">' +
          esc(evSet[0]) +
          "</span>" +
          '<span class="right-text">' +
          evSet[1] +
          "%</span>" +
          "</button></li>";
      });
    });
    html += "</ul></div>";
    return html;
  }

  function buildGraphHTML(graphData) {
    var isEmpty = graphData === "[[],[],[],[],[],[]]" || !graphData;
    var html = "<div" + (isEmpty ? ' style="display: none;"' : "") + ">";
    html += '<h2 style="margin-bottom: 5px;">' + t("Stats Graph (Beta)") + '</h2>';
    html +=
      '<div class="Data" style="max-height: 225px; height: 225px; margin-bottom: 0px; overflow: hidden;"><div>';
    html +=
      '<button type="button" class="stat-button" onclick="updateChartData(event, 0)" id="stat-HP">HP</button>';
    html +=
      '<button type="button" class="stat-button" onclick="updateChartData(event, 1)" id="stat-Attack">ATK</button>';
    html +=
      '<button type="button" class="stat-button" onclick="updateChartData(event, 2)" id="stat-Defense">DEF</button>';
    html +=
      '<button type="button" class="stat-button" onclick="updateChartData(event, 3)" id="stat-Sp. Attack">SPA</button>';
    html +=
      '<button type="button" class="stat-button" onclick="updateChartData(event, 4)" id="stat-Sp. Defense">SPD</button>';
    html +=
      '<button type="button" class="stat-button underline" onclick="updateChartData(event, 5)" id="stat-Speed">SPE</button>';
    html +=
      '</div><div class="graph-toggle-row">' +
      '<button type="button" class="graph-toggle-button selected" id="graph-toggle-usage" onclick="toggleGraphDataset(event, \'usage\')" aria-pressed="true">' + t("Usage") + '</button>' +
      '<button type="button" class="graph-toggle-button" id="graph-toggle-cumulative" onclick="toggleGraphDataset(event, \'cumulative\')" aria-pressed="false">' + t("Cumulative") + '</button>' +
      '<button type="button" class="graph-toggle-button" id="graph-toggle-reverseCumulative" onclick="toggleGraphDataset(event, \'reverseCumulative\')" aria-pressed="false">' + t("Reverse") + '</button>' +
      '</div><div id="chart-container"><canvas id="evChart"></canvas></div></div></div>';
    return html;
  }

  function buildTeraTypesHTML(tera) {
    if (!tera || tera.length === 0 || tera[0][0] === "Nothing") return "";
    var html = "<h2>" + t("Tera Types") + "</h2><div class=\"Data\"><ul>";
    tera.forEach(function (t) {
      html +=
        "<li><button type=\"button\" class=\"export-button\" export-data='" +
        JSON.stringify({ tera: t[0] }).replace(/'/g, "&#39;") +
        "'>" +
        '<span class="type-' +
        esc(t[0]) +
        '">' +
        esc(t[0]) +
        "</span>" +
        '<span class="right-text">' +
        t[1] +
        "%</span>" +
        "</button></li>";
    });
    html += "</ul></div>";
    return html;
  }

  function buildExportHTML(data) {
    var hasEvs = data.evs_list && data.evs_list[0] && data.evs_list[0].length > 0;
    if (!hasEvs && !data.is_champions_game) return "";
    var isChampions = data.is_champions;
    var html =
      '<h2>' + t("Export Pokemon") + ' <span class="fa has-tooltip" style="font-size: 14px; vertical-align: text-top; cursor: pointer;" data-tooltip="' +
      esc(isChampions
        ? t("Click on Moves, Items, Stat Point Spreads and Abilities to change the Export!")
        : t("Click on Moves, Items, EV Spreads and Abilities to change the Export!")) +
      '">&#xf059;</span></h2>';
    html +=
      '<textarea class="Export" id="showdown-set" spellcheck="false"></textarea>';
    html +=
      '<button type="button" class="copy-button" id="copy-button" style="text-align: center;">' + t("Copy Pokemon to Clipboard") + '</button>';
    return html;
  }

  function buildCountersHTML(counters) {
    if (!counters || counters.length === 0) return "";
    var html =
      "<h2>" + t("Checks and Counters") + "</h2><div class=\"Data\"><ul>";
    counters.forEach(function (counter) {
      var sprite = counter[2];
      html +=
        '<li><button type="button" onclick="selectPokemon(' +
        jsArg(counter[0]) +
        ')" class="pokemon-button" style="padding: 2px 8px;">' +
        '<div class="image-pokemon" style="background-position: ' +
        sprite[1] * -40 +
        "px " +
        sprite[0] * -30 +
        'px;">' +
        '<span class="left-text" style="padding-left: 48px;">' +
        esc(counter[0]) +
        "</span>" +
        "</div>" +
        '<span class="right-text">' +
        counter[1] +
        "%</span>" +
        "</button></li>";
    });
    html += "</ul></div>";
    return html;
  }

  function buildTrendHTML(data) {
    if (!data.trend_months || !data.trend_usage || data.trend_months.length === 0) return "";
    var nonNull = data.trend_usage.filter(function(v) { return v !== null && v > 0; });
    if (nonNull.length < 2) return "";
    var html = "<div>";
    html += "<h2>" + t(data.trend_kind === "rank" ? "Usage Rank Trend" : "Usage Trend") + "</h2>";
    html += '<div class="Data" style="max-height: 210px; height: 210px; margin-bottom: 0px; overflow: hidden;">';
    html += '<div id="trend-chart-container" style="width: 100%; height: 190px; position: relative;">';
    html += '<canvas id="trendChart"></canvas>';
    html += "</div></div></div>";
    return html;
  }

  function buildRightPanelHTML(data) {
    var html = "";
    // Base Stats
    html +=
      '<div class="Stats">' + buildBaseStatsHTML(data.base_stats) + "</div>";
    // Usage Trend
    var trendHTML = buildTrendHTML(data);
    if (trendHTML) html += trendHTML;
    // Moves
    var movesHTML = buildMovesHTML(data.moves_list);
    if (movesHTML) html += "<div>" + movesHTML + "</div>";
    // Teammates
    var teammatesHTML = buildTeammatesHTML(data.teammates_list);
    if (teammatesHTML) html += "<div>" + teammatesHTML + "</div>";
    // Items
    var itemsHTML = buildItemsHTML(data.items_list, data.abilities_list);
    if (itemsHTML) html += "<div>" + itemsHTML + "</div>";
    // Abilities
    var abilitiesHTML = buildAbilitiesHTML(data.abilities_list);
    if (abilitiesHTML) html += "<div>" + abilitiesHTML + "</div>";
    // Spreads
    var spreadsHTML = buildSpreadsHTML(data.spreads_list, data.is_champions);
    if (spreadsHTML) html += "<div>" + spreadsHTML + "</div>";
    // Natures
    var naturesHTML = buildNaturesHTML(data.natures_list);
    if (naturesHTML) html += "<div>" + naturesHTML + "</div>";
    // EVs
    var evsHTML = buildEvsHTML(data.evs_list, data.is_champions);
    if (evsHTML) html += "<div>" + evsHTML + "</div>";
    // Graph
    html += buildGraphHTML(data.graph_data);
    // Tera Types
    var teraHTML = buildTeraTypesHTML(data.tera_types_list);
    if (teraHTML) html += "<div>" + teraHTML + "</div>";
    // Tournament Teams
    if (data.has_tournament_data) html += buildTournamentTeamsSectionHTML();
    // Recent Replays
    if (data.has_replay_data) html += buildRecentReplaysSectionHTML();
    // Export
    var exportHTML = buildExportHTML(data);
    if (exportHTML) html += "<div>" + exportHTML + "</div>";
    // Counters
    var countersHTML = buildCountersHTML(data.counters_list);
    if (countersHTML) html += "<div>" + countersHTML + "</div>";
    return html;
  }

  // ========== DYNAMIC PAGE LOADING ==========
  var currentFormatCode = window.selectedFormat;
  var currentRatingValue = window.selectedRating || "";
  var currentMonth = window.selectedMonth || "";
  var isLoading = false;

  function decodeHtmlEntities(str) {
    var el = document.createElement("textarea");
    el.innerHTML = str;
    return el.value;
  }

  var loadingTimer = null;
  function showLoading() {
    clearTimeout(loadingTimer);
    loadingTimer = setTimeout(function () {
      var overlay = document.getElementById("loading-overlay");
      if (overlay) overlay.classList.add("active");
    }, 500);
  }
  function hideLoading() {
    clearTimeout(loadingTimer);
    var overlay = document.getElementById("loading-overlay");
    if (overlay) overlay.classList.remove("active");
  }

  // fromHistory: this is a Back or Forward. The browser has already moved to
  // that entry, so it must not be pushed again (that would trap Back and erase
  // Forward), and it replaces a load in progress instead of being ignored like
  // a click, or the page would not match the address bar.
  // month is the month to load: currentMonth only changes once it has arrived.
  var latestLoad = 0;
  // view is the format list the choice was made from (see FORMAT LIST).
  async function fetchPageData(format, rating, pokemon, month, fromHistory, view) {
    if (isLoading && !fromHistory) return;
    var thisLoad = ++latestLoad;
    isLoading = true;
    msClearLoadError();
    showLoading();
    try {
      var url =
        "/api/" +
        encodeURIComponent(format) +
        "/" +
        encodeURIComponent(rating) +
        "/" +
        encodeURIComponent(pokemon);
      if (month) {
        url += "?month=" + encodeURIComponent(month);
      }
      var data = await msFetchJson(url);
      if (thisLoad !== latestLoad) return;
      currentMonth = month;
      updatePage(data, view);
      var newUrl;
      if (data.is_champions_game) {
        newUrl =
          "/champions/" +
          data.champions_slug +
          "/" +
          encodeURIComponent(data.selected_pokemon);
      } else {
        newUrl =
          "/" +
          data.selected_format[0] +
          "/" +
          data.selected_rating +
          "/" +
          data.selected_pokemon;
        if (data.selected_month && data.available_months &&
            data.selected_month !== data.available_months[data.available_months.length - 1]) {
          newUrl += "?month=" + encodeURIComponent(data.selected_month);
        }
      }
      if (!fromHistory) {
        history.pushState(
          {
            format: data.selected_format[0],
            rating: data.selected_rating,
            pokemon: data.selected_pokemon,
            month: data.selected_month,
          },
          "",
          newUrl
        );
      }
      document.title =
        data.selected_pokemon +
        " | MunchStats | " +
        data.selected_format[1];
    } catch (e) {
      if (thisLoad !== latestLoad) return;
      syncMonthSelect();
      msLoadError(e, function () {
        fetchPageData(format, rating, pokemon, month, fromHistory, view);
      });
    }
    isLoading = false;
    hideLoading();
  }

  function updatePage(data, view) {
    // Update window globals
    window.graphData = data.graph_data;
    window.currentPokemonName = data.current_pokemon[0];
    window.currentItem =
      data.items_list.length > 0 ? data.items_list[0][0] : "";
    window.currentAbility =
      data.abilities_list.length > 0
        ? decodeHtmlEntities(data.abilities_list[0][0])
        : "";
    window.initialSpread =
      data.spreads_list.length > 0 ? data.spreads_list[0][0] : "";
    window.initialNature =
      data.natures_list.length > 0 ? data.natures_list[0][0] : "";
    window.selectedFormat = data.selected_format[0];
    window.selectedRating = data.selected_rating;
    window.isChampions = data.is_champions;
    window.isChampionsGame = !!data.is_champions_game;
    window.calcRules = data.battle_rules || {};
    updateSourceSwitch(data);
    var attribution = document.getElementById("champions-attribution");
    if (attribution) attribution.style.display = window.isChampionsGame ? "block" : "none";
    var updated = document.getElementById("champions-updated");
    if (updated) {
      updated.style.display = window.isChampionsGame ? "block" : "none";
      var updatedValue = document.getElementById("champions-updated-value");
      if (updatedValue) updatedValue.textContent = data.champions_updated || "";
    }
    window.teraType =
      data.tera_types_list.length > 0 ? data.tera_types_list[0][0] : "";
    window.initialMoves = data.moves_list
      .slice(0, 4)
      .filter(function (m) {
        return m[0] !== "Nothing";
      })
      .map(function (m) {
        return m[0];
      });

    // Update local state
    currentFormatCode = data.selected_format[0];
    currentRatingValue = data.selected_rating;
    if (data.selected_month) {
      currentMonth = data.selected_month;
      updateMonthSelect(data);
      syncMonthSelect();
      // Show/hide old month banner
      var banner = document.getElementById("old-month-banner");
      if (banner && data.available_months) {
        var latest = data.available_months[data.available_months.length - 1];
        if (data.selected_month !== latest) {
          banner.style.display = "block";
          var bannerMonth = document.getElementById("banner-month");
          if (bannerMonth) bannerMonth.textContent = monthLabels[data.selected_month] || data.selected_month;
          var bannerBtn = document.getElementById("banner-jump-btn");
          if (bannerBtn) {
            bannerBtn.setAttribute("onclick", "selectMonth('" + (data.past_month ? data.latest_month : latest) + "')");
            bannerBtn.textContent = data.past_month ? t("Go to current formats") : t("Jump to latest");
          }
        } else {
          banner.style.display = "none";
        }
      }
    }

    // Update info panel
    document.getElementById("pokemon-info-body").innerHTML =
      buildInfoPanelHTML(data);

    // Update rating buttons
    document.getElementById("rating-buttons-container").innerHTML =
      buildRatingButtonsHTML(data.rating_options, data.selected_rating);

    updateFormatList(data, view);

    // Update Pokemon list
    document.getElementById("pokemon-list").innerHTML = buildPokemonListHTML(
      data.pokemon_names
    );
    initialPokemonListItems = $("#pokemon-list li").get();
    document.getElementById("pokemonSearchInput").value = "";
    msShowActive(document.querySelector(".left > .pokemon-list"));

    // Update right panel
    document.getElementById("right-panel").innerHTML =
      buildRightPanelHTML(data);

    // Re-init charts
    initChart(data.graph_data);
    if (data.trend_months && data.trend_usage) {
      initTrendChart(
        data.trend_months, data.trend_usage, data.selected_pokemon, data.trend_kind,
        data.trend_gaps
      );
    }

    // Re-init export state and highlights
    initExportState();
    updateShowdownSet();
    updateAllHighlights();

    // Tournament Teams & Recent Replays
    window.hasTournamentData = !!data.has_tournament_data;
    window.hasReplayData = !!data.has_replay_data;
    window.isTransformed = !!data.is_transformed;
    if (window.hasTournamentData) {
      loadTournamentTeams(data.selected_pokemon, data.selected_format[0]);
    }
    if (window.hasReplayData) {
      loadRecentReplays(data.selected_pokemon, data.selected_format[0]);
    }
  }

  // ========== OVERRIDE SELECTION FUNCTIONS ==========
  window.selectPokemon = function (pokemonName) {
    fetchPageData(currentFormatCode, currentRatingValue, pokemonName, currentMonth, false, formatView);
  };
  window.selectMeta = function (metaCode, month, view) {
    // Carry the selected Pokemon into the new format; the server falls
    // back to the top-usage Pokemon when it isn't in that format.
    fetchPageData(metaCode, currentRatingValue, currentPokemonName, month || currentMonth, false, view);
  };
  window.selectRating = function (ratingType) {
    fetchPageData(currentFormatCode, ratingType, currentPokemonName, currentMonth, false, formatView);
  };
  window.selectMonth = function (month) {
    // Out of a past format, to today's: then today's list goes with it.
    var view = month === window.latestMonth ? "" : formatView;
    fetchPageData(currentFormatCode, currentRatingValue, currentPokemonName, month, false, view);
  };

  // ========== BROWSER HISTORY ==========
  window.addEventListener("popstate", function (event) {
    if (event.state) {
      fetchPageData(event.state.format, event.state.rating, event.state.pokemon,
                    event.state.month || "", true);
    }
  });
  // The page came with its month's formats, which the view of a past format
  // is not, and without the view their buttons belong to.
  if (formatView !== "current") renderFormatList();
  else msShowActive(document.querySelector(".left > .meta-list"));
  msShowActive(document.querySelector(".left > .pokemon-list"));
  // Set initial state so back button works correctly
  history.replaceState(
    {
      format: currentFormatCode,
      rating: currentRatingValue,
      pokemon: currentPokemonName,
      month: currentMonth,
    },
    ""
  );

  // ========== TOURNAMENT TEAMS & RECENT REPLAYS ==========

  function loadTournamentTeams(pokemonName, formatCode) {
    var container = document.querySelector("#tournament-teams-section .Data");
    if (!container) return;
    container.innerHTML = '<div class="section-loading">' + t("Loading tournament data...") + '</div>';

    fetch("/api/pokemon-teams/" + encodeURIComponent(formatCode) + "/" + encodeURIComponent(pokemonName))
      .then(function (res) { return res.json(); })
      .then(function (teams) {
        if (!teams || teams.length === 0) {
          container.innerHTML = '<div class="section-loading">' + t("No tournament data found") + '</div>';
          return;
        }
        renderTournamentTeams(container, teams);
      })
      .catch(function () {
        container.innerHTML = '<div class="section-loading">' + t("Could not load tournament data") + '</div>';
      });
  }

  var _topTeamsData = [];

  function formatTeamRecord(record) {
    if (!record || record.wins == null) return "";
    var text = " (" + record.wins + "-" + record.losses;
    if (record.ties) text += "-" + record.ties;
    return text + ")";
  }

  function renderTournamentTeams(container, teams) {
    _topTeamsData = teams;
    var html = "";
    for (var i = 0; i < teams.length; i++) {
      var entry = teams[i];
      var record = formatTeamRecord(entry.record);
      var placement = entry.placement ? '#' + entry.placement + ' ' : '';
      html += '<div class="team-entry" data-team-idx="' + i + '" style="cursor:pointer;">';
      html += '<div class="team-entry-header">';
      html += '<span class="placement">' + placement + esc(entry.player) + record + '</span>';
      html += '<span class="tournament-info">' + esc(entry.tournament_name) + '</span>';
      html += '</div>';
      html += '<div class="team-entry-sprites">';
      for (var j = 0; j < entry.team.length; j++) {
        var sp = entry.team[j].sprite;
        html += '<div class="image-pokemon" style="background-position: ' + (sp[1] * -40) + 'px ' + (sp[0] * -30) + 'px;"></div>';
      }
      html += '</div>';
      html += '</div>';
    }
    html += '<a class="section-more-link" href="/tournaments/">' + t("View all tournaments") + ' &rarr;</a>';
    container.innerHTML = html;

    container.querySelectorAll('.team-entry').forEach(function(entry) {
      entry.addEventListener('click', function() {
        var idx = parseInt(this.getAttribute('data-team-idx'), 10);
        openTeamModal(_topTeamsData[idx]);
      });
    });
  }

  function loadRecentReplays(pokemonName, formatCode) {
    var container = document.querySelector("#recent-replays-section .Data");
    if (!container) return;
    container.innerHTML = '<div class="section-loading">' + t("Loading replays...") + '</div>';

    fetch("/api/pokemon-replays/" + encodeURIComponent(formatCode) + "/" + encodeURIComponent(pokemonName))
      .then(function (res) {
        if (!res.ok) throw new Error(res.status);
        return res.json();
      })
      .then(function (replays) {
        if (!replays || replays.length === 0) {
          container.innerHTML = '<div class="section-loading">' + t("No replays found") + '</div>';
          return;
        }
        renderRecentReplays(container, replays, formatCode);
      })
      .catch(function () {
        container.innerHTML = '<div class="section-loading">' + t("Could not load replays") + '</div>';
      });
  }

  function renderRecentReplays(container, replays, formatCode) {
    var html = "";
    if (window.isTransformed) {
      html += '<div style="color: color-mix(in srgb, #b08d57 var(--ink-keep), #000); font-size: 11px; padding: 4px 8px; border-bottom: 1px solid var(--border-soft);">' + t("Replays show base form only and may not reflect this specific form.") + '</div>';
    }
    for (var i = 0; i < replays.length; i++) {
      var r = replays[i];
      // r = [id, rating, winner, players, sprite_index_team, score, uploadtime, usage_score, bo3_matches, format, teamused_brought, winner_index]
      var replayId = r[0];
      var rating = r[1];
      var players = r[3];
      var spriteTeams = r[4];
      var teamusedBrought = r[10];
      var bo3Matches = r[8];
      var title = players[0] + ' vs ' + players[1];

      html += '<div class="replay-entry" data-replay-id="' + esc(replayId) + '" data-replay-title="' + esc(encodeURIComponent(title)) + '"';
      if (bo3Matches && bo3Matches.length > 0) {
        html += ' data-bo3="' + esc(JSON.stringify(bo3Matches)) + '"';
      }
      html += '>';
      html += '<div class="replay-entry-header">';
      html += '<span class="players">' + esc(title) + '</span>';
      html += '<span class="rating">' + t("Rating") + ': ' + rating + '</span>';
      html += '</div>';
      html += '<div class="replay-entry-teams">';

      // Player 1 team
      html += '<div class="replay-entry-team">';
      for (var j = 0; j < spriteTeams[0].length; j++) {
        var idx = spriteTeams[0][j];
        var col = idx % 12;
        var row = Math.floor(idx / 12);
        var notBrought = teamusedBrought && teamusedBrought[0] && teamusedBrought[0][j] === false ? ' not-brought' : '';
        html += '<div class="image-pokemon' + notBrought + '" style="background-position: -' + (col * 40) + 'px -' + (row * 30) + 'px;"></div>';
      }
      html += '</div>';

      // Player 2 team
      html += '<div class="replay-entry-team">';
      for (var k = 0; k < spriteTeams[1].length; k++) {
        var idx2 = spriteTeams[1][k];
        var col2 = idx2 % 12;
        var row2 = Math.floor(idx2 / 12);
        var notBrought2 = teamusedBrought && teamusedBrought[1] && teamusedBrought[1][k] === false ? ' not-brought' : '';
        html += '<div class="image-pokemon' + notBrought2 + '" style="background-position: -' + (col2 * 40) + 'px -' + (row2 * 30) + 'px;"></div>';
      }
      html += '</div>';

      html += '</div>';
      html += '</div>';
    }
    html += '<a class="section-more-link" href="/replays/' + encodeURIComponent(formatCode) + '/">' + t("View all replays") + ' &rarr;</a>';
    container.innerHTML = html;

    // Attach click handlers for replay modal
    container.querySelectorAll('.replay-entry').forEach(function(entry) {
      entry.addEventListener('click', function() {
        var rid = this.getAttribute('data-replay-id');
        var rtitle = decodeURIComponent(this.getAttribute('data-replay-title'));
        var bo3 = this.getAttribute('data-bo3');
        openUsageReplayModal(rid, rtitle, bo3 ? JSON.parse(bo3) : null);
      });
    });
  }

  // ========== REPLAY MODAL (Usage Stats Page) ==========

  var currentUsageBo3 = null;

  function openUsageReplayModal(replayId, title, bo3Matches) {
    var modal = document.getElementById('replayModal');
    var iframe = document.getElementById('replayIframe');
    var titleEl = document.getElementById('replayModalTitle');
    var extLink = document.getElementById('replayExternalLink');
    var gamesEl = document.getElementById('replayModalGames');

    if (!modal || !iframe) return;

    if (bo3Matches && bo3Matches.length > 0) {
      // Start at game 1 — find the first valid match
      var firstValid = bo3Matches[0] || replayId;
      currentUsageBo3 = {
        matches: bo3Matches,
        title: title || t('Replay'),
        activeGame: 0
      };
      titleEl.textContent = currentUsageBo3.title + ' - ' + t('Game') + ' 1';
      extLink.href = 'https://replay.pokemonshowdown.com/' + firstValid;
      iframe.src = '/replays/watch/' + firstValid;
      renderUsageBo3Buttons();
    } else {
      currentUsageBo3 = null;
      if (gamesEl) gamesEl.innerHTML = '';
      titleEl.textContent = title || t('Replay Viewer');
      extLink.href = 'https://replay.pokemonshowdown.com/' + replayId;
      iframe.src = '/replays/watch/' + replayId;
    }

    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  }

  function renderUsageBo3Buttons() {
    var gamesEl = document.getElementById('replayModalGames');
    if (!gamesEl || !currentUsageBo3) { if (gamesEl) gamesEl.innerHTML = ''; return; }

    var html = '';
    for (var i = 0; i < currentUsageBo3.matches.length; i++) {
      var matchId = currentUsageBo3.matches[i];
      var isActive = (i === currentUsageBo3.activeGame);
      var isDisabled = (!matchId || matchId === '');
      var cls = 'replay-modal-game-btn';
      if (isActive) cls += ' active';
      if (isDisabled) cls += ' disabled';
      html += '<button class="' + cls + '" data-game-index="' + i + '">' + t('Game') + ' ' + (i + 1) + '</button>';
    }
    gamesEl.innerHTML = html;

    gamesEl.querySelectorAll('.replay-modal-game-btn:not(.disabled)').forEach(function(btn) {
      btn.addEventListener('click', function() {
        var idx = parseInt(this.getAttribute('data-game-index'));
        switchUsageBo3Game(idx);
      });
    });
  }

  function switchUsageBo3Game(gameIndex) {
    if (!currentUsageBo3) return;
    var matchId = currentUsageBo3.matches[gameIndex];
    if (!matchId || matchId === '') return;

    currentUsageBo3.activeGame = gameIndex;

    var iframe = document.getElementById('replayIframe');
    var titleEl = document.getElementById('replayModalTitle');
    var extLink = document.getElementById('replayExternalLink');

    titleEl.textContent = currentUsageBo3.title + ' - ' + t('Game') + ' ' + (gameIndex + 1);
    extLink.href = 'https://replay.pokemonshowdown.com/' + matchId;
    iframe.contentWindow.postMessage({ type: 'loadReplay', replayId: matchId }, '*');
    renderUsageBo3Buttons();
  }

  function closeUsageReplayModal() {
    var modal = document.getElementById('replayModal');
    var iframe = document.getElementById('replayIframe');
    var gamesEl = document.getElementById('replayModalGames');
    if (!modal) return;

    modal.classList.remove('active');
    if (iframe) iframe.src = 'about:blank';
    document.body.style.overflow = '';
    currentUsageBo3 = null;
    if (gamesEl) gamesEl.innerHTML = '';
  }

  // Modal event listeners
  var replayModalClose = document.getElementById('replayModalClose');
  if (replayModalClose) {
    replayModalClose.addEventListener('click', closeUsageReplayModal);
  }
  var replayModalOverlay = document.getElementById('replayModal');
  if (replayModalOverlay) {
    replayModalOverlay.addEventListener('click', function(e) {
      if (e.target === this) closeUsageReplayModal();
    });
  }
  document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      closeUsageReplayModal();
      closeTeamModal();
    }
  });

  // ========== TEAM DETAIL MODAL ==========

  function teamToShowdown(team) {
    var lines = [];
    team.forEach(function(slot) {
      var header = slot.pokemon;
      if (slot.item) header += " @ " + slot.item;
      lines.push(header);
      if (slot.ability) lines.push("Ability: " + slot.ability);
      if (slot.tera_type) lines.push("Tera Type: " + slot.tera_type);
      if (slot.nature) lines.push(slot.nature + " Nature");
      if (slot.moves) {
        slot.moves.forEach(function(m) { lines.push("- " + m); });
      }
      lines.push("");
    });
    return lines.join("\n").trim();
  }

  function openTeamModal(teamData) {
    var modal = document.getElementById('teamModal');
    var titleEl = document.getElementById('teamModalTitle');
    var bodyEl = document.getElementById('teamModalBody');
    if (!modal) return;

    var record = formatTeamRecord(teamData.record);
    var placement = teamData.placement ? "#" + teamData.placement + " " : "";
    titleEl.textContent = placement + teamData.player + record + " · " + teamData.tournament_name;

    // Same set-card layout as the Teams page viewer
    var html = '<div class="team-modal-grid">';
    teamData.team.forEach(function(slot) {
      html += '<div class="set-card">';
      html += '<div class="set-card-header">';
      if (slot.sprite) {
        html += '<div class="image-pokemon" style="background-position: ' +
          slot.sprite[1] * -40 + 'px ' + slot.sprite[0] * -30 + 'px;"></div>';
      }
      html += '<span class="set-card-name">' + esc(slot.pokemon) + '</span>';
      if (slot.item) {
        html += '<span class="set-card-item">';
        if (slot.item_sprite) {
          html += '<div class="image-item" style="background-position: ' +
            slot.item_sprite[1] * -24 + 'px ' + slot.item_sprite[0] * -24 + 'px;"></div>';
        }
        html += esc(slot.item) + '</span>';
      }
      html += '</div>';
      if (slot.ability) html += '<div class="set-line"><b>Ability:</b> ' + esc(slot.ability) + '</div>';
      if (slot.tera_type) html += '<div class="set-line"><b>Tera Type:</b> ' + esc(slot.tera_type) + '</div>';
      if (slot.nature) html += '<div class="set-line">' + esc(slot.nature) + ' Nature</div>';
      if (slot.moves && slot.moves.length > 0) {
        slot.moves.forEach(function(m) { html += '<div class="set-move">' + esc(m) + '</div>'; });
      }
      html += '</div>';
    });
    html += '</div>';
    bodyEl.innerHTML = html;

    // Header button persists across opens: assign (not add) the handler
    // so each open binds the current team without stacking listeners.
    document.getElementById('teamModalCopy').onclick = function() {
      var text = teamToShowdown(teamData.team);
      var btn = this;
      navigator.clipboard.writeText(text).then(function() {
        btn.textContent = t("Copied!");
        setTimeout(function() { btn.textContent = t("Copy Team"); }, 1200);
      });
    };

    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  }

  function closeTeamModal() {
    var modal = document.getElementById('teamModal');
    if (!modal) return;
    modal.classList.remove('active');
    document.body.style.overflow = '';
  }

  var teamModalClose = document.getElementById('teamModalClose');
  if (teamModalClose) {
    teamModalClose.addEventListener('click', closeTeamModal);
  }
  var teamModalOverlay = document.getElementById('teamModal');
  if (teamModalOverlay) {
    teamModalOverlay.addEventListener('click', function(e) {
      if (e.target === this) closeTeamModal();
    });
  }

  function buildTournamentTeamsSectionHTML() {
    return '<div id="tournament-teams-section">' +
      '<h2>' + t("Top Teams") + ' <span class="fa has-tooltip" style="font-size: 14px; vertical-align: text-top; cursor: pointer;" data-tooltip="' + t("High-rated replays where this Pokemon was used.") + '">&#xf059;</span></h2>' +
      '<div class="Data" style="height: auto; max-height: 210px;">' +
      '<div class="section-loading" id="tournament-teams-loading">' + t("Loading tournament data...") + '</div>' +
      '</div></div>';
  }

  function buildRecentReplaysSectionHTML() {
    return '<div id="recent-replays-section">' +
      '<h2>' + t("Recent Replays") + ' <span class="fa has-tooltip" style="font-size: 14px; vertical-align: text-top; cursor: pointer;" data-tooltip="' + t("High-rated replays where this Pokemon was used.") + '">&#xf059;</span></h2>' +
      '<div class="Data" style="height: auto; max-height: 210px;">' +
      '<div class="section-loading" id="recent-replays-loading">' + t("Loading replays...") + '</div>' +
      '</div></div>';
  }

  // Initial load tournament teams & replays
  if (window.currentPokemonName && !window.isCalcPage) {
    if (window.hasTournamentData) {
      loadTournamentTeams(window.currentPokemonName, window.selectedFormat);
    }
    if (window.hasReplayData) {
      loadRecentReplays(window.currentPokemonName, window.selectedFormat);
    }
  }
});
