//! Read-only client helpers for the field guide. Advancements remain authoritative.
use super::*;

pub(super) struct Supply {
    item: Option<ItemKey>,
    label: &'static str,
    minimum: u32,
    held: u32,
}

pub(super) fn tally(
    host: &dyn ClientHost,
    quest: &Quest,
    inventory: Option<&[Option<ItemStack>]>,
) -> Vec<Supply> {
    let Some(slots) = inventory else { return Vec::new() };
    quest.supplies.iter().map(|&(name, label, minimum)| {
        let item = Identifier::parse(name).ok().and_then(|id| host.item_key(&id));
        let held = slots.iter().flatten()
            .filter(|stack| Some(stack.item()) == item)
            .fold(0u32, |count, stack| count.saturating_add(stack.count()));
        Supply { item, label, minimum, held }
    }).collect()
}

// On narrow screens keep the paginated objective. The guide stays accessible
// with exactly the same page numbers regardless of what the player carries.
pub(super) fn draw_bag(draw: &mut dyn DrawContext, [x, y, w, h]: Rect, bag: &[Supply]) -> bool {
    if bag.is_empty() || bag.iter().any(|s| s.item.is_none()) || w < 133.0 {
        return false;
    }
    let spacing = ((h - 75.0) / bag.len() as f32).min(23.0).floor();
    if spacing < 16.0 {
        return false;
    }
    let ready = bag.iter().filter(|s| s.held >= s.minimum).count();
    let total = format!("In bag {ready}/{}", bag.len());
    let scale = fit_scale(draw, &total, w - 80.0, 0.82);
    let tx = x + w - draw.text_width(&total) * scale - 8.0;
    draw.text_scaled(&total, [tx, y + 38.0], AQUA, false, scale);
    for (i, s) in bag.iter().enumerate() {
        let top = y + 50.0 + i as f32 * spacing;
        let mid = top + (spacing - 2.0) / 2.0;
        let met = s.held >= s.minimum;
        let color = if met { TEAL } else { MUTED };
        let band = [x + 7.0, top, w - 14.0, spacing - 2.0];
        draw.fill(band, if met { 0xff18363c } else { 0xff202f41 });
        draw.fill([x + 7.0, top, 1.0, spacing - 2.0], color);
        let size = (spacing - 3.0).min(16.0);
        if let Some(item) = s.item {
            draw.item(item, [x + 18.0 - size / 2.0, mid - size / 2.0], size);
        }
        let quantity = format!("{}/{}", s.held.min(s.minimum), s.minimum);
        let q_width = draw.text_width(&quantity) * 0.82;
        let right = x + w - 12.0 - q_width;
        let label_scale = fit_scale(draw, s.label, right - x - 33.0, 0.9);
        draw.text_scaled(s.label, [x + 29.0, mid - 4.0 * label_scale], INK, false, label_scale);
        draw.text_scaled(&quantity, [right, mid - 3.3], color, false, 0.82);
    }
    true
}

const ACCENTS: [u32; 8] = [
    0xffffb777, 0xffa6d587, 0xffff9554, 0xff7ad9ed,
    0xfff4ca7e, 0xffc69af6, 0xff98bfd7, 0xff70f3cf,
];

pub(super) fn chapter_progress(
    draw: &mut dyn DrawContext, [x, y, w, _]: Rect, eligible: usize, complete: usize,
) {
    let span = (w - 2.0) / eligible.max(1) as f32;
    for i in 0..eligible {
        let color = if i < complete { TEAL } else { OUTLINE };
        draw.fill([x + 1.0 + i as f32 * span, y + 17.0, span - 1.0, 1.0], color);
    }
}

pub(super) fn socket(
    draw: &mut dyn DrawContext, [x, y, w, h]: Rect, chapter: usize, selected: bool, done: bool,
) {
    if h < 43.0 || w < 50.0 { return; }
    let cx = x + w / 2.0;
    let color = if done { TEAL } else { ACCENTS[chapter] };
    draw.fill([cx - 10.0, y + 3.0, 20.0, 18.0], 0xff122032);
    draw.fill([cx - 8.0, y + 2.0, 16.0, 20.0], 0xff122032);
    let width = if selected { 14.0 } else { 8.0 };
    draw.fill([cx - width / 2.0, y + 21.0, width, 1.0], color);
}

// A stepped mountain pass, moon and signal tower behind the chapter controls.
pub(super) fn skyline(draw: &mut dyn DrawContext, layout: Layout, chapter: usize) {
    let [x, y, w, _] = layout.panel;
    if w < 354.0 { return; }
    let accent = ACCENTS[chapter];
    let edge = x + w - 51.0;
    let ground = y + 30.0;
    let mut block = |dx: f32, dy: f32, width: f32, height: f32, color: u32| {
        draw.fill([edge + dx, ground - dy - height, width, height], color);
    };
    block(-88.0, 0.0, 88.0, 26.0, 0xff142131);
    block(-74.0, 13.0, 9.0, 6.0, accent);
    block(-72.0, 11.0, 5.0, 10.0, accent);
    block(-69.0, 15.0, 5.0, 6.0, 0xff142131);
    for (sx, sy) in [(-85.0, 14.0), (-59.0, 21.0), (-38.0, 17.0), (-8.0, 21.0)] {
        block(sx, sy, 1.0, 1.0, INK);
    }
    for (i, h) in [3, 5, 7, 9, 12, 10, 8, 6, 5, 7, 9, 12, 15, 12, 8, 6, 5, 7, 8, 6, 3, 4].iter().enumerate() {
        block(-88.0 + i as f32 * 4.0, 0.0, 4.0, *h as f32, 0xff305066);
    }
    block(-44.0, 12.0, 4.0, 3.0, 0xff88abb4);
    block(-48.0, 10.0, 5.0, 2.0, 0xff88abb4);
    block(-26.0, 0.0, 18.0, 8.0, 0xff0d1a29);
    block(-23.0, 3.0, 9.0, 12.0, 0xff0d1a29);
    block(-25.0, 15.0, 13.0, 2.0, accent);
    block(-22.0, 17.0, 7.0, 2.0, accent);
    block(-20.0, 19.0, 3.0, 2.0, accent);
    block(-19.0, 21.0, 1.0, 2.0, INK);
    for dx in [-21.0, -18.0] {
        block(dx, 10.0, 2.0, 3.0, GOLD);
    }
    for dx in [-80.0, -59.0, -32.0, -5.0] {
        for i in 0..3 {
            let d = i as f32;
            block(dx - d, 6.0 - 3.0 * d, 2.0 + 2.0 * d, 3.0, 0xff0e2330);
        }
    }
}

fn tab(layout: Layout, index: usize) -> Rect {
    let [x, y, w, h] = layout.panel;
    let step = if w < 340.0 { 13.0 } else { 17.0 };
    [x + w - 6.0 - (CHAPTERS.len() - index) as f32 * step, y + h - 17.0, step - 2.0, 14.0]
}

pub(super) fn tab_at(layout: Layout, mouse: [f32; 2]) -> Option<usize> {
    (0..CHAPTERS.len()).find(|i| contains(tab(layout, *i), mouse))
}

pub(super) fn chapter_tabs(
    draw: &mut dyn DrawContext, layout: Layout, mouse: [f32; 2],
    current: usize, footer: &str, scale: f32,
) -> (String, f32) {
    let hover = tab_at(layout, mouse);
    for i in 0..CHAPTERS.len() {
        let rect = tab(layout, i);
        let active = i == current;
        let color = if active { ACCENTS[i] } else if hover == Some(i) { INK } else { MUTED };
        draw.fill(rect, if active { 0xff334757 } else { NAVY });
        centered(draw, &(i + 1).to_string(), rect, color);
        if active || hover == Some(i) {
            draw.fill([rect[0], rect[1] + 13.0, rect[2], 1.0], color);
        }
    }
    let txt = hover.map(|i| CHAPTERS[i].title).unwrap_or(footer);
    let width = tab(layout, 0)[0] - layout.panel[0] - 15.0;
    (txt.to_owned(), fit_scale(draw, txt, width, scale))
}

pub(super) fn jump(state: &mut State, to: usize) {
    state.navigate(to as isize - state.chapter as isize);
}

pub(super) fn key(key: &str) -> bool {
    STATE.with(|state| {
        let mut state = state.borrow_mut();
        match key {
            "key.keyboard.up" | "key.keyboard.page.up" => {
                state.detail_page = state.detail_page.saturating_sub(1);
            }
            "key.keyboard.down" | "key.keyboard.page.down" => {
                if let Some(layout) = state.layout {
                    if state.detail_page + 1 < state.detail_pages(layout) {
                        state.detail_page += 1;
                    }
                }
            }
            _ => {
                let Some(number) = key.strip_prefix("key.keyboard.")
                    .and_then(|n| n.parse::<usize>().ok())
                    .filter(|n| (1..=CHAPTERS.len()).contains(n))
                else { return false };
                jump(&mut state, number - 1);
            }
        }
        true
    })
}
