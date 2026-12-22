// Draws the page from DATA, which Python writes into index.html.
const $ = (id) => document.getElementById(id);
const COLOR = { ink: "#0b1430", soft: "#56607c", blue: "#1238d6", yellow: "#ffd23f", pale: "#a9b6e8" };
const choice = { state: "All", category: "All" };

const viewFor = (state, category) => DATA.views[`${state}|${category}`];
const sum = (values) => values.reduce((a, b) => a + b, 0);
const lastYear = (view) => sum(view.history.slice(-12));
const added = (view) => sum(view.forecast) - lastYear(view);
const place = (state) => (state === "All" ? "Australia" : state);
const monthName = (date) => new Date(date).toLocaleDateString("en-US", { month: "long", timeZone: "UTC" });

function money(millions) {
  const size = Math.abs(millions);
  const text = size >= 1000 ? `$${(size / 1000).toFixed(1)}bn` : `$${Math.round(size)}m`;
  return millions < 0 ? `-${text}` : text;
}
function percent(share, signed = true) {
  const value = Math.round(share * 1000) / 10 || 0; // "|| 0" turns -0 into 0
  return `${signed && value > 0 ? "+" : ""}${value.toFixed(1)}%`;
}

const layout = (ink, grid, extra) => ({
  margin: { l: 52, r: 10, t: 34, b: 30 },
  paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
  font: { color: ink, family: "Inter Tight, system-ui, sans-serif", size: 14 },
  hoverlabel: { bgcolor: "#fff", bordercolor: COLOR.pale, font: { color: COLOR.ink } },
  legend: { orientation: "h", x: 0, y: 1.02, yanchor: "bottom" },
  yaxis: { gridcolor: grid, zerolinecolor: grid },
  ...extra,
});
const settings = { displayModeBar: false, responsive: true };

function drawSales(view) {
  const months = DATA.ahead;
  const big = Math.max(...view.high) >= 1000; // show large views in billions
  const unit = big ? "bn" : "m";
  const scale = (values) => values.map((v) => (big ? v / 1000 : v));
  const line = (x, y, name, color, width = 3) => ({
    x, y: scale(y), name, mode: "lines", line: { color, width, simplify: false },
    hovertemplate: `$%{y:,.${big ? 2 : 0}f}${unit}`,
  });
  const range = {
    x: [...months, ...[...months].reverse()], y: scale([...view.high, ...[...view.low].reverse()]),
    fill: "toself", fillcolor: "rgba(255,210,63,0.35)", line: { width: 0 }, name: "Likely range", hoverinfo: "skip",
  };
  const grid = "rgba(255,255,255,0.18)";
  Plotly.react("sales", [
    range,
    line(DATA.months, view.history, "Actual sales", "#fff", 2.5),
    line(months, view.forecast, "Forecast", COLOR.yellow, 3.5),
  ], layout("#dbe3ff", grid, {
    hovermode: "x unified",
    xaxis: { showgrid: false, hoverformat: "%B %Y" },
    yaxis: { gridcolor: grid, zerolinecolor: grid, tickprefix: "$", ticksuffix: unit, rangemode: "tozero" },
  }), settings);
}

function describePlan(view) {
  const total = sum(view.forecast);
  const top = Math.max(...view.forecast);
  const { typical, worst } = view.yearly_miss;
  const change = added(view);
  $("total").textContent = money(total);
  $("total-note").textContent = `to budget for the year. That is ${money(Math.abs(change))} ${change < 0 ? "less" : "more"} than the last 12 months, or ${percent(view.growth)}.`;
  $("peak").textContent = monthName(DATA.ahead[view.forecast.indexOf(top)]);
  $("peak-note").textContent = `is the busiest month, at ${(top / (total / 12)).toFixed(1)} times an average one. Plan stock and staff for ${money(top)}.`;
  $("buffer").textContent = `±${percent(worst, false)}`;
  $("buffer-note").textContent = `is a sensible margin. It is the biggest full-year miss in ${DATA.years.length} tested years. The average was ${percent(typical, false)}.`;
}

function drawSources() {
  const { state } = choice;
  $("sources-title").textContent = `Where growth comes from in ${place(state)}`;
  const rows = DATA.categories.slice(1)
    .filter((category) => viewFor(state, category))
    .map((category) => ({ category, value: added(viewFor(state, category)) }))
    .sort((a, b) => b.value - a.value);
  const longest = Math.max(...rows.map((r) => Math.abs(r.value)));
  $("sources").innerHTML = rows.map(({ category, value }) => `<div>${category}<span>${money(value)}</span>
    <i class="${value < 0 ? "loss" : ""}" style="width:${Math.max((Math.abs(value) / longest) * 100, 0.5)}%"></i></div>`).join("");
}

function drawRecord(view) {
  const wins = view.error.filter((e, i) => e < view.baseline[i]).length;
  $("record").textContent = `In ${wins} of ${DATA.years.length} years, this forecast beat assuming sales repeat. Average monthly miss, by year ending April.`
    + (wins <= DATA.years.length / 2 ? " That is a weak record, so treat this one with care." : "");
  const bars = (y, name, color) => ({
    x: DATA.years, y, name, type: "bar", marker: { color, cornerradius: 3 },
    hovertemplate: `${name}: %{y:.1f}%<extra></extra>`,
  });
  Plotly.react("errors", [
    bars(view.baseline, "Same as last year", COLOR.pale),
    bars(view.error, "This forecast", COLOR.blue),
  ], layout(COLOR.soft, "#d3dbf5", {
    margin: { l: 40, r: 6, t: 34, b: 30 }, bargap: 0.3, bargroupgap: 0.08,
    xaxis: { dtick: 1 }, yaxis: { gridcolor: "#d3dbf5", ticksuffix: "%" },
  }), settings);
}

function cellColor(growth) {
  if (Math.abs(growth) < 0.0005) return "#eef0f6"; // rounds to 0.0%
  const strength = Math.min(Math.abs(growth) / 0.06, 1) * 0.5 + 0.05;
  return growth >= 0 ? `rgba(18,86,255,${strength})` : `rgba(239,125,45,${strength + 0.1})`;
}

function drawGrid() {
  const head = DATA.categories.map((c) => `<th scope="col">${c}</th>`).join("");
  const rows = DATA.states.map((s) => {
    const cells = DATA.categories.map((c) => {
      const view = viewFor(s, c);
      if (!view) return "<td></td>";
      const pressed = s === choice.state && c === choice.category;
      return `<td><button type="button" data-state="${s}" data-category="${c}" aria-pressed="${pressed}"
        style="background:${cellColor(view.growth)}">${percent(view.growth)}</button></td>`;
    }).join("");
    return `<tr><th scope="row">${s}</th>${cells}</tr>`;
  }).join("");
  $("grid").innerHTML = `<thead><tr><th></th>${head}</tr></thead><tbody>${rows}</tbody>`;
}

function show(state, category) {
  const view = viewFor(state, category);
  if (view) Object.assign(choice, { state, category });
  $("state").value = choice.state;
  $("category").value = choice.category;
  if (!view) {
    $("chart-title").textContent = `${category} isn't published for ${state}. Still showing the last choice.`;
    return;
  }
  $("chart-title").textContent = `${category === "All" ? "All retail" : category}, ${place(state)}`;
  drawSales(view);
  describePlan(view);
  drawSources();
  drawRecord(view);
  drawGrid();
}

function fillSelect(id, names, all) {
  $(id).innerHTML = names.map((n) => `<option value="${n}">${n === "All" ? all : n}</option>`).join("");
  $(id).addEventListener("change", () => show($("state").value, $("category").value));
}

fillSelect("state", DATA.states, "All states");
fillSelect("category", DATA.categories, "All categories");
$("grid").addEventListener("click", (event) => {
  const cell = event.target.closest("button");
  if (cell) show(cell.dataset.state, cell.dataset.category);
});
show("All", "All");
