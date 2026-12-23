// A small picture for each drawing tool, drawn for this app (20×20, currentColor): in the tool menus, the favourites
// bar and the object tree. A tool without its own gets its group's.
const PATHS: Record<string, string> = {
  trendline: "M4 16 16 4", ray: "M4 16 19 1", info_line: "M3 17 12 8M12 3h6v5h-6z", extended_line: "M1 19 19 1", trend_angle: "M3 16 15 5M3 16h12M9 16a6 6 0 0 0-1.6-4",
  hline: "M1 10h18", horizontal_ray: "M5 10h14", vline: "M10 1v18", crossline: "M10 1v18M1 10h18",
  channel: "M2 13 13 3M7 18 18 8", regression: "M2 15 18 5M2 10 18 0M2 20 18 10", flat_channel: "M2 5h16M2 16 18 9", disjoint_channel: "M2 7 18 3M2 13l16 4",
  pitchfork: "M2 10h16M7 4v12M7 4h11M7 16h11", schiff_pitchfork: "M2 12 18 9M7 4v12M7 5l11-2M7 16l11-2", modified_schiff_pitchfork: "M4 10h14M8 4v12M8 4h10M8 16h10", inside_pitchfork: "M7 10h11M7 5v10M7 5h11M7 15h11",
  fib_retracement: "M3 4h14M3 8h14M3 12h14M3 16h14", fib_extension: "M2 15l5-9 4 6M11 4h7M11 8h7M11 12h7M11 16h7", fib_circles: "M10 7a3 3 0 1 0 .1 0M10 3.5a6.500 6.500 0 1 0 .1 0", gann_box: "M3 3h14v14H3zM3 10h14M10 3v14", gann_fan: "M3 17 17 3M3 17l14-7M3 17l7-14",
  freehand: "M3 15c2-8 5-9 6-5s3 5 4 0 3-6 4-6", highlighter: "M4 16l3-1 9-9-2-2-9 9zM3 18h8", arrow_marker: "M3 13h8v3l6-6-6-6v3H3z", arrow: "M4 16 16 4M9 4h7v7", arrow_up: "M10 17V5M5 10l5-6 5 6", arrow_down: "M10 3v12M5 10l5 6 5-6",
  rect: "M3 5h14v10H3z", rotated_rect: "M3 10 11 3l6 6-8 8z", path: "M2 15l4-8 5 6 6-9M13 4h4v4", circle: "M10 3a7 7 0 1 0 .1 0", ellipse: "M10 5c-5 0-8 2.200-8 5s3 5 8 5 8-2.200 8-5-3-5-8-5", polyline: "M3 14l4-9 7 2 3 8z", triangle: "M10 4 17 16H3z", arc: "M3 15a8 8 0 0 1 14 0", curve: "M3 15C5 5 14 4 17 8", double_curve: "M2 14c4-12 7-8 8-4s5 7 8-5",
  text: "M4 5h12M10 5v11", anchored_text: "M3 4h9M7.500 4v8M14 9v8M11 14c0 2 1.500 3 3 3s3-1 3-3", note: "M4 3h12v10l-4 4H4zM7 7h6M7 10h4", anchored_note: "M3 3h9v7l-3 3H3zM15 10v7M12.500 15c0 1.300 1 2 2.500 2s2.500-.700 2.500-2", price_note: "M3 16l5-5M8 4h9v7H8z", pin: "M10 18v-6M10 3a4.500 4.500 0 1 0 .1 0", table: "M3 4h14v12H3zM3 8h14M3 12h14M9 4v12", callout: "M3 4h14v8H9l-4 5v-5H3z", comment: "M4 4h12v9H8l-4 4z", price_label: "M3 10l4-4h10v8H7z", signpost: "M10 18V4M10 5h6l2 2-2 2h-6", flag_mark: "M5 18V3h10l-3 4 3 4H5",
  image: "M3 4h14v12H3zM3 14l4-4 3 3 3-4 4 5", idea: "M7 13a5 5 0 1 1 6 0v2H7zM8 18h4", emoji: "M10 3a7 7 0 1 0 .1 0M7 12a3.500 3.500 0 0 0 6 0M7.500 8v.1M12.500 8v.1",
  long_position: "M3 4h14v7H3zM3 11h14v5H3zM10 9V6M8 7.500l2-2 2 2", short_position: "M3 4h14v5H3zM3 9h14v7H3zM10 11v3M8 12.500l2 2 2-2", position_forecast: "M3 15l6-6M9 9l7-5M12 4h4v4", bars_pattern: "M4 6v9M8 3v9M12 7v9M16 4v9", ghost_feed: "M3 13l4-4 3 3 4-6 3 3", sector: "M3 16 16 4M3 16l14-1M13 7a10 10 0 0 1 2 8",
  price_range: "M10 3v14M7 6l3-3 3 3M7 14l3 3 3-3", date_range: "M3 10h14M6 7l-3 3 3 3M14 7l3 3-3 3", measure: "M3 3h14v14H3zM10 6v8M6 10h8", ruler: "M3 14 14 3l3 3L6 17zM7 10l1.500 1.500M10 7l1.500 1.500",
  anchored_vwap: "M3 5v11M3 12c5 0 5-6 14-6", fixed_range_vp: "M3 3v14M3 5h6M3 8h11M3 11h8M3 14h4M17 3v14", anchored_vp: "M3 3v14M3 5h6M3 8h12M3 11h9M3 14h4",
  cyclic_lines: "M4 2v16M8 2v16M12 2v16M16 2v16", time_cycles: "M2 14a4 4 0 0 1 8 0 4 4 0 0 1 8 0M2 14h16", sine_line: "M2 10c2-9 5-9 8 0s6 9 8 0",
};
const GROUP: Record<string, string> = { fib: PATHS.fib_retracement, gann: PATHS.gann_box, patterns: "M2 15l4-9 4 6 4-8 4 9", elliott: "M2 16l3-6 3 3 4-9 3 5 3-3", pitchforks: PATHS.pitchfork, lines: PATHS.trendline, channels: PATHS.channel };
export function Glyph({ kind, group, size = 18 }: { kind: string; group?: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" aria-hidden fill="none" stroke="currentColor" strokeWidth={1.4} strokeLinecap="round" strokeLinejoin="round" style={{ flex: "none" }}>
      <path d={PATHS[kind] ?? GROUP[group ?? ""] ?? PATHS.trendline} />
    </svg>
  );
}
