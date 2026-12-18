// See https://observablehq.com/framework/config
export default {
  title: "CommodityPulse",
  root: "src",
  style: "style.css",
  pages: [
    {name: "Overview", path: "/"},
    {name: "Energy supply", path: "/supply"},
    {name: "Port supply", path: "/supply-port"},
    {name: "Ports map", path: "/ports"},
    {name: "Port detail", path: "/port"},
    {name: "Quarterly check", path: "/quarterly"},
    {name: "Methodology", path: "/about"}
  ],
  // Data loaders are plain Python run inside the project's uv environment
  interpreters: {".py": ["uv", "run", "--quiet", "python"]},
  // Top bar: brand + the main pages, so navigation stays visible with the sidebar folded.
  header: `<a class="brand" href="./">⚓ CommodityPulse</a>
<nav class="topnav">
  <a href="./">Overview</a><a href="./supply">Energy supply</a><a href="./ports">Ports map</a>
  <a href="./supply-port">Port supply</a><a href="./quarterly">Quarterly check</a><a href="./about">Methodology</a>
</nav>`,
  pager: false,
  // Sidebar folded by default: Framework opens it on wide screens unless this session chose otherwise.
  head: '<script>if (!sessionStorage.getItem("observablehq-sidebar")) sessionStorage.setItem("observablehq-sidebar", "false"); addEventListener("DOMContentLoaded", () => { const page = location.pathname.replace(/\\.html$/, "").split("/").pop(); for (const a of document.querySelectorAll(".topnav a")) if (a.getAttribute("href").slice(2) === page) a.classList.add("active"); });</script><link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>⚓</text></svg>">',
  footer: "Data: IMF PortWatch (AIS-based estimates) · Eurostat mar_go_qmc · SDES DiDo. Refreshed daily.",
  toc: false,
  search: false,
  linkify: true
};
