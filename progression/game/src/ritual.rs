use super::{button, centered, fit_scale, frame, DrawContext, Layout, GOLD, INK, MUTED, OUTLINE};

// One cell per block. North is up. G, C and W form the fixed pentacle.
// The outer bowls are suggested positions and may be moved within reach.
const PLAN: [&str; 9] = [
    "....B....",
    "...WWW...",
    "..W.W.W..",
    ".W.CWC.W.",
    "TWWWGWWWD",
    ".W.CWC.W.",
    "..W.W.W..",
    "...WWW...",
    "....H....",
];

const SYMBOLS: [(u8, &str, &str, u32, u32); 7] = [
    (b'G', "G", "Golden bowl", 0xfff6d085, 0xff5a421f),
    (b'C', "C", "Candle (4)", 0xffffad6e, 0xff542f31),
    (b'W', "W", "White chalk (24)", 0xfff3f4eb, 0xff38445e),
    (b'B', "B", "Bowl + brush", 0xffbcaff8, 0xff46355d),
    (b'T', "T", "Bowl + chest", 0xffbcaff8, 0xff46355d),
    (b'D', "D", "Bowl + dispenser", 0xffbcaff8, 0xff46355d),
    (b'H', "H", "Bowl + hopper", 0xffbcaff8, 0xff46355d),
];

pub(super) fn available(quest: &str) -> bool {
    quest == "manual:arcane_network"
}

fn label(draw: &mut dyn DrawContext, text: &str, x: f32, y: f32, width: f32, scale: f32, color: u32) {
    let scale = fit_scale(draw, text, width, scale);
    draw.text_scaled(text, [x, y], color, false, scale);
}

fn tile(draw: &mut dyn DrawContext, symbol: &str, x: f32, y: f32, cell: f32, ink: u32, shade: u32) {
    let size = cell - 1.0;
    draw.fill([x, y, size, size], shade);
    draw.fill([x, y + size - 1.0, size, 1.0], ink);
    let scale = (size / 9.0).min(1.0);
    let width = draw.text_width(symbol) * scale;
    draw.text_scaled(symbol, [x + (size - width) / 2.0, y + (size - 8.0 * scale) / 2.0], ink, false, scale);
}

pub(super) fn draw_page(
    draw: &mut dyn DrawContext, layout: Layout, mouse: [f32; 2], page: usize, pages: usize,
) {
    let [x, y, width, height] = layout.details;
    label(draw, "Foliot Janitor", x + 8.0, y + 37.0, width - 62.0, 1.0, GOLD);
    label(draw, "N ^   E >", x + width - 47.0, y + 38.0, 39.0, 0.82, MUTED);

    let top = y + 49.0;
    let space = height - 73.0;
    let cell = (space / 9.0).min((width - 72.0) / 9.0).floor().min(15.0);
    let left = x + 8.0;
    let side = cell * 9.0;
    frame(draw, [left - 1.0, top - 1.0, side + 1.0, side + 1.0], OUTLINE, 0xff121725);
    for (row, line) in PLAN.iter().enumerate() {
        for (col, token) in line.bytes().enumerate() {
            let tile_x = left + col as f32 * cell;
            let tile_y = top + row as f32 * cell;
            if let Some((_, symbol, _, ink, shade)) = SYMBOLS.iter().find(|entry| entry.0 == token) {
                tile(draw, symbol, tile_x, tile_y, cell, *ink, *shade);
            } else {
                let shade = if (row + col) % 2 == 0 { 0xff202739 } else { 0xff292f45 };
                draw.fill([tile_x, tile_y, cell - 1.0, cell - 1.0], shade);
            }
        }
    }

    let legend_x = left + side + 6.0;
    let line = (space / 8.5).min(13.0);
    let swatch = line.min(9.0);
    let text_x = legend_x + swatch + 3.0;
    let text_w = x + width - 7.0 - text_x;
    let scale = (line / 9.0).min(0.88);
    for (index, (_, symbol, name, ink, shade)) in SYMBOLS.iter().enumerate() {
        let row_y = top + index as f32 * line;
        tile(draw, symbol, legend_x, row_y, swatch, *ink, *shade);
        label(draw, name, text_x, row_y, text_w, scale, INK);
    }
    label(draw, "Outer bowls may move", legend_x, top + 7.2 * line, x + width - legend_x - 7.0, scale, MUTED);

    button(draw, layout.detail_previous, mouse, "<", page > 0);
    button(draw, layout.detail_next, mouse, ">", page + 1 < pages);
    let [_, button_y, _, button_h] = layout.detail_previous;
    centered(draw, &format!("{} / {pages}", page + 1), [x, button_y, width, button_h], MUTED);
}
