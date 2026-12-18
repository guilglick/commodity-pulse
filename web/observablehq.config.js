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
  head: '<link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>⚓</text></svg>">',
  footer: "Data: IMF PortWatch (AIS-based estimates) · Eurostat mar_go_qmc · SDES DiDo. Refreshed daily.",
  toc: false,
  search: false,
  linkify: true
};
