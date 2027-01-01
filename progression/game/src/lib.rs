use mod_api::*;
use std::cell::RefCell;

mod world;
// ATLAS_TRAIL_BEGIN
mod trail;
// ATLAS_TRAIL_END
// ATLAS_RITUAL_BEGIN
mod ritual;
// ATLAS_RITUAL_END

const MOD_ID: &str = "infinity_local_world_registrations";
const OPEN_KEY: &str = "open_expedition_atlas";
const CARD: u32 = 0xff202d3a;
const OUTLINE: u32 = 0xff3b4d59;
const INK: u32 = 0xfff1e8d6;
const MUTED: u32 = 0xffacbfc6;
const GOLD: u32 = 0xffe9c584;
const AQUA: u32 = 0xff70d9d0;
const VIOLET: u32 = 0xffb499e2;
const TEAL: u32 = 0xff83d7bd;
const NAVY: u32 = 0xff101b28;

struct Chapter {
    title: &'static str,
    subtitle: &'static str,
    quests: &'static [Quest],
}

struct Quest {
    id: &'static str,
    title: &'static str,
    icon: &'static str,
    objective: &'static str,
    instructions: &'static str,
    reward_xp: u32,
    previous: Option<&'static str>,
    // ATLAS_TRAIL_BEGIN
    supplies: &'static [(&'static str, &'static str, u32)],
    // ATLAS_TRAIL_END
}

include!("quests.rs");

type Rect = [f32; 4];

#[derive(Default)]
struct Atlas;

#[derive(Default)]
struct State {
    chapter: usize,
    selected: usize,
    detail_page: usize,
    close_requested: bool,
    refresh_in: u8,
    layout: Option<Layout>,
    entries: Vec<Entry>,
    detail: Option<Detail>,
    node_titles: Vec<Vec<String>>,
    node_width: f32,
}

#[derive(Default)]
struct Entry {
    item: Option<ItemKey>,
    progress: Option<AdvancementProgress>,
    // ATLAS_TRAIL_BEGIN
    bag: Vec<trail::Supply>,
    // ATLAS_TRAIL_END
}

struct Detail {
    width: f32,
    objective: Vec<String>,
    instructions: Vec<String>,
}

thread_local! {
    static STATE: RefCell<State> = RefCell::new(State::default());
}

impl Quest {
    fn automatic(&self) -> bool {
        !self.id.starts_with("manual:") && !self.id.starts_with("planned:")
    }

    fn status(&self, entry: Option<&Entry>) -> (&'static str, u32) {
        if self.id.starts_with("manual:") {
            return ("Field check", GOLD);
        }
        if self.id.starts_with("planned:") {
            return ("Unavailable", MUTED);
        }
        match entry.and_then(|entry| entry.progress.as_ref()) {
            Some(progress) if progress.done => ("Complete", TEAL),
            Some(progress) if progress.completed_requirements > 0 => ("In progress", GOLD),
            Some(_) => ("Ready", MUTED),
            None => ("Awaiting sync", MUTED),
        }
    }
}

#[derive(Clone, Copy)]
struct Layout {
    panel: Rect,
    graph: Rect,
    details: Rect,
    previous: Rect,
    next: Rect,
    close: Rect,
    detail_previous: Rect,
    detail_next: Rect,
}

impl Layout {
    fn new([width, height]: [f32; 2]) -> Self {
        let panel_w = (width - 12.0).clamp(280.0, 640.0);
        let panel_h = (height - 12.0).clamp(188.0, 350.0);
        let x = (width - panel_w) / 2.0;
        let y = (height - panel_h) / 2.0;
        let graph_w = (panel_w * 0.53).floor();
        let body_y = y + 62.0;
        let body_h = panel_h - 81.0;
        let details = [x + graph_w + 10.0, body_y, panel_w - graph_w - 19.0, body_h];
        Self {
            panel: [x, y, panel_w, panel_h],
            graph: [x + 8.0, body_y, graph_w - 5.0, body_h],
            details,
            previous: [x + panel_w - 93.0, y + 35.0, 36.0, 16.0],
            next: [x + panel_w - 50.0, y + 35.0, 40.0, 16.0],
            close: [x + panel_w - 46.0, y + 10.0, 36.0, 16.0],
            detail_previous: [details[0] + 8.0, body_y + body_h - 20.0, 15.0, 13.0],
            detail_next: [details[0] + details[2] - 23.0, body_y + body_h - 20.0, 15.0, 13.0],
        }
    }

    fn node(self, index: usize) -> Rect {
        let [x, y, w, h] = self.graph;
        let column = index % 3;
        let row = index / 3;
        let column_w = (w - 12.0) / 3.0;
        let card_w = column_w - 6.0;
        let row_space = (h - 22.0) / 2.0;
        let card_h = (row_space - 5.0).min(54.0);
        [
            x + 9.0 + column as f32 * column_w,
            y + 21.0 + row as f32 * row_space + (row_space - card_h) / 2.0,
            card_w,
            card_h,
        ]
    }

    fn detail_rows(self) -> usize {
        ((self.details[3] - 68.0) / 10.0).floor().max(2.0) as usize
    }
}

impl State {
    fn navigate(&mut self, direction: isize) {
        let next = self.chapter.saturating_add_signed(direction).min(CHAPTERS.len() - 1);
        if next != self.chapter {
            self.chapter = next;
            self.entries.clear();
            self.node_titles.clear();
            self.refresh_in = 0;
            self.select(0);
        }
    }

    fn select(&mut self, index: usize) {
        self.selected = index;
        self.detail_page = 0;
        self.detail = None;
    }

    fn detail_pages(&self, layout: Layout) -> usize {
        let Some(detail) = &self.detail else { return 2 };
        let rows = layout.detail_rows();
        detail.objective.len().div_ceil(rows).max(1) + detail.instructions.len().div_ceil(rows).max(1)
        // ATLAS_RITUAL_BEGIN
            + ritual::pages(CHAPTERS[self.chapter].quests[self.selected].id).len()
        // ATLAS_RITUAL_END
    }
}

fn contains([x, y, width, height]: Rect, [mx, my]: [f32; 2]) -> bool {
    mx >= x && mx < x + width && my >= y && my < y + height
}

fn center([x, y, width, height]: Rect) -> [f32; 2] {
    [x + width / 2.0, y + height / 2.0]
}

fn frame(draw: &mut dyn DrawContext, [x, y, w, h]: Rect, border: u32, fill: u32) {
    draw.fill([x, y, w, h], border);
    draw.fill([x + 1.0, y + 1.0, w - 2.0, h - 2.0], fill);
}

fn centered(draw: &mut dyn DrawContext, label: &str, rect: Rect, color: u32) {
    let [x, y] = center(rect);
    let width = draw.text_width(label);
    draw.text(label, [x - width / 2.0, y - 4.0], color, false);
}

fn button(draw: &mut dyn DrawContext, rect: Rect, mouse: [f32; 2], title: &str, enabled: bool) {
    let hover = enabled && contains(rect, mouse);
    let border = if hover { GOLD } else { OUTLINE };
    let fill = if hover { 0xff405563 } else { 0xff293746 };
    frame(draw, rect, border, fill);
    centered(draw, title, rect, if enabled { INK } else { 0xff718694 });
}

fn fit_scale(draw: &dyn DrawContext, text: &str, width: f32, max_scale: f32) -> f32 {
    (width / draw.text_width(text).max(1.0)).min(max_scale)
}

fn wrap(draw: &dyn DrawContext, text: &str, width: f32) -> Vec<String> {
    let mut lines = Vec::new();
    for paragraph in text.lines() {
        let mut line = String::new();
        for word in paragraph.split_whitespace() {
            let extended = if line.is_empty() {
                word.to_string()
            } else {
                format!("{line} {word}")
            };
            if line.is_empty() || draw.text_width(&extended) <= width {
                line = extended;
            } else {
                lines.push(line);
                line = word.to_string();
            }
        }
        if !line.is_empty() {
            lines.push(line);
        }
    }
    lines
}

fn card_title(draw: &dyn DrawContext, title: &str, width: f32) -> Vec<String> {
    if draw.text_width(title) * 0.83 <= width {
        return vec![title.to_owned()];
    }
    let split = title
        .match_indices(' ')
        .min_by_key(|(offset, _)| {
            draw.text_width(&title[..*offset])
                .max(draw.text_width(&title[*offset + 1..])) as u32
        });
    match split {
        Some((offset, _)) => vec![title[..offset].to_owned(), title[offset + 1..].to_owned()],
        None => vec![title.to_owned()],
    }
}

fn check_mark(draw: &mut dyn DrawContext, x: f32, y: f32) {
    for (dx, dy) in [(0.0, 2.0), (1.0, 3.0), (2.0, 4.0), (3.0, 3.0), (4.0, 2.0), (5.0, 1.0), (6.0, 0.0)] {
        draw.fill([x + dx, y + dy, 1.5, 1.5], TEAL);
    }
}

fn draw_header(draw: &mut dyn DrawContext, layout: Layout, mouse: [f32; 2]) {
    let [x, y, w, _] = layout.panel;
    let ridge = x + w - 155.0;
    for (dx, height, width) in [(0.0, 4.0, 125.0), (24.0, 8.0, 101.0), (40.0, 14.0, 68.0), (53.0, 19.0, 42.0)] {
        draw.fill([ridge + dx, y + 31.0 - height, width, height], 0xff1c3545);
    }
    for (dx, dy, color) in [(7.0, 11.0, 0xff497185), (23.0, 17.0, 0xff567995), (87.0, 7.0, GOLD), (109.0, 16.0, VIOLET)] {
        draw.fill([ridge + dx, y + dy, 1.0, 1.0], color);
    }

    let gx = x + 16.0;
    let gy = y + 17.0;
    draw.fill([gx - 1.0, gy - 6.0, 2.0, 12.0], AQUA);
    draw.fill([gx - 6.0, gy - 1.0, 12.0, 2.0], AQUA);
    draw.fill([gx - 3.0, gy - 3.0, 6.0, 6.0], AQUA);
    draw.fill([gx - 1.0, gy - 1.0, 2.0, 2.0], 0xfff3fff3);
    draw.fill([gx + 5.0, gy - 7.0, 3.0, 1.0], VIOLET);
    draw.fill([gx + 6.0, gy - 8.0, 1.0, 3.0], VIOLET);
    let title = "Infinity Expedition Atlas";
    let scale = fit_scale(draw, title, w - 81.0, 1.26);
    draw.text_scaled(title, [x + 30.0, y + 12.0], INK, false, scale);
    draw.fill([x + 10.0, y + 30.0, w - 20.0, 1.0], 0xff3b5663);
    draw.fill([x + 10.0, y + 30.0, 24.0, 1.0], GOLD);
    button(draw, layout.close, mouse, "Close", true);
}

fn draw_graph(draw: &mut dyn DrawContext, state: &mut State, layout: Layout, mouse: [f32; 2]) {
    let [x, y, w, _] = layout.graph;
    frame(draw, layout.graph, OUTLINE, 0xff182535);
    draw.fill([x + 1.0, y + 1.0, w - 2.0, 17.0], 0xff223447);
    let quests = CHAPTERS[state.chapter].quests;
    let node_width = layout.node(0)[2] - 10.0;
    if state.node_titles.is_empty() || state.node_width != node_width {
        state.node_width = node_width;
        state.node_titles = quests
            .iter()
            .map(|quest| card_title(draw, quest.title, node_width))
            .collect();
    }
    let eligible = quests.iter().filter(|quest| quest.automatic()).count();
    let completed = state.entries.iter()
        .filter(|entry| entry.progress.as_ref().is_some_and(|p| p.done))
        .count();
    // ATLAS_COOP_BEGIN chapter_title
    let title = "Chapter route";
    let title_x = x + 8.0;
    draw.text(title, [title_x, y + 6.0], INK, false);
    // ATLAS_COOP_END
    let count = format!("Milestones  {completed}/{eligible}");
    let count_width = draw.text_width(&count);
    // ATLAS_TRAIL_BEGIN
    trail::chapter_progress(draw, layout.graph, eligible, completed);
    // ATLAS_TRAIL_END
    // ATLAS_COOP_BEGIN chapter_count
    let count_right = x + w - 7.0;
    let count_left = title_x + draw.text_width(title) + 10.0;
    let scale = fit_scale(draw, &count, count_right - count_left, 0.9);
    draw.text_scaled(&count, [count_right - count_width * scale, y + 6.0], TEAL, false, scale);
    // ATLAS_COOP_END

    for (index, quest) in quests.iter().enumerate() {
        let node @ [nx, ny, nw, nh] = layout.node(index);
        let entry = state.entries.get(index);
        let (_, color) = quest.status(entry);
        let done = entry.and_then(|entry| entry.progress.as_ref()).is_some_and(|progress| progress.done);
        let selected = state.selected == index;
        let (border, fill) = if selected {
            (GOLD, 0xff353b42)
        } else if contains(node, mouse) {
            (0xff7b9aa8, 0xff2b4355)
        } else if done {
            (0xff477b74, 0xff203841)
        } else {
            (OUTLINE, CARD)
        };
        frame(draw, node, border, fill);
        // ATLAS_TRAIL_BEGIN
        trail::socket(draw, node, state.chapter, selected, done);
        // ATLAS_TRAIL_END
        if selected {
            draw.fill([nx, ny, 10.0, 2.0], GOLD);
            draw.fill([nx, ny, 2.0, 8.0], GOLD);
            draw.fill([nx + nw - 10.0, ny + nh - 2.0, 10.0, 2.0], GOLD);
            draw.fill([nx + nw - 2.0, ny + nh - 8.0, 2.0, 8.0], GOLD);
        }
        draw.text_scaled(
            &format!("{:02}", index + 1), [nx + 4.0, ny + 4.0],
            if selected { GOLD } else { MUTED }, false, 0.72,
        );
        if done {
            check_mark(draw, nx + nw - 11.0, ny + 5.0);
        } else {
            draw.fill([nx + nw - 7.0, ny + 5.0, 2.0, 2.0], color);
        }
        if let Some(item) = entry.and_then(|entry| entry.item) {
            draw.item(item, [nx + nw / 2.0 - 7.0, ny + 5.0], 14.0);
        }
        let lines = &state.node_titles[index];
        let label_y = ny + (nh - lines.len() as f32 * 9.0 - 3.0).max(18.0);
        for (row, label) in lines.iter().enumerate() {
            let scale = fit_scale(draw, label, node_width, 0.96);
            let label_w = draw.text_width(label) * scale;
            draw.text_scaled(label, [nx + (nw - label_w) / 2.0, label_y + row as f32 * 9.0], INK, false, scale);
        }
    }
}

fn draw_details(draw: &mut dyn DrawContext, state: &mut State, layout: Layout, mouse: [f32; 2]) {
    let [x, y, w, _] = layout.details;
    let quest = &CHAPTERS[state.chapter].quests[state.selected];
    let entry = state.entries.get(state.selected);
    let (status, color) = quest.status(entry);
    frame(draw, layout.details, OUTLINE, NAVY);
    let title_scale = fit_scale(draw, quest.title, w - 16.0, 1.0);
    draw.text_scaled(quest.title, [x + 8.0, y + 7.0], INK, false, title_scale);
    let status_x = if color == TEAL {
        check_mark(draw, x + 8.0, y + 20.0);
        x + 19.0
    } else {
        x + 8.0
    };
    draw.text_scaled(status, [status_x, y + 19.0], color, false, 0.9);
    if quest.reward_xp > 0 {
        let reward = format!("{} XP", quest.reward_xp);
        let width = draw.text_width(&reward);
        draw.text(&reward, [x + w - width - 8.0, y + 19.0], GOLD, false);
    }
    draw.fill([x + 8.0, y + 31.0, w - 16.0, 1.0], OUTLINE);
    let detail = state.detail.get_or_insert_with(|| Detail {
        width: w,
        objective: wrap(draw, quest.objective, w - 16.0),
        instructions: wrap(draw, quest.instructions, w - 16.0),
    });
    if detail.width != w {
        *detail = Detail {
            width: w,
            objective: wrap(draw, quest.objective, w - 16.0),
            instructions: wrap(draw, quest.instructions, w - 16.0),
        };
    }
    let rows = layout.detail_rows();
    let first_pages = detail.objective.len().div_ceil(rows).max(1);
    let pages = first_pages + detail.instructions.len().div_ceil(rows).max(1);
    // ATLAS_RITUAL_BEGIN
    let ritual_pages = ritual::pages(quest.id);
    let pages = pages + ritual_pages.len();
    if let Some(index) = state.detail_page.checked_sub(first_pages) {
        if let Some(page) = ritual_pages.get(index) {
            ritual::draw_page(draw, layout, mouse, *page, state.detail_page, pages);
            return;
        }
    }
    let first_pages = first_pages + ritual_pages.len();
    // ATLAS_RITUAL_END
    state.detail_page = state.detail_page.min(pages - 1);
    let (heading, lines, page) = if state.detail_page < first_pages {
        ("Objective", &detail.objective, state.detail_page)
    } else {
        ("Field guide", &detail.instructions, state.detail_page - first_pages)
    };
    draw.text(heading, [x + 8.0, y + 38.0], GOLD, false);
    // ATLAS_TRAIL_BEGIN
    let bag = entry.map_or(&[][..], |e| e.bag.as_slice());
    let show_bag = state.detail_page == 0 && first_pages == 1
        && trail::draw_bag(draw, layout.details, bag);
    // ATLAS_TRAIL_END
    for (row, line) in lines.iter().skip(page * rows).take(rows).enumerate() {
    // ATLAS_TRAIL_BEGIN
        if show_bag { break; }
    // ATLAS_TRAIL_END
        let scale = fit_scale(draw, line, w - 16.0, 0.93);
        draw.text_scaled(line, [x + 8.0, y + 50.0 + row as f32 * 10.0], INK, false, scale);
    }
    button(draw, layout.detail_previous, mouse, "<", state.detail_page > 0);
    button(draw, layout.detail_next, mouse, ">", state.detail_page + 1 < pages);
    let [_, by, _, bh] = layout.detail_previous;
    let page_label = format!("{} / {pages}", state.detail_page + 1);
    centered(draw, &page_label, [x, by, w, bh], MUTED);
}

#[mod_api::horizon_mod]
impl Hooks for Atlas {
    fn add_pack_finders(&self, _: HostSide<'_>, event: &mut AddPackFindersEvent<'_>) {
        world::add_pack_finders(event);
    }

    fn register(&self, registrar: &mut dyn Registrar, _: &RegistrationContext) {
        registrar.register_key_mapping(
            KeyRegistration::new(OPEN_KEY, "key.keyboard.j")
                .label("Expedition Atlas")
                .context(KeyConflictContext::InGame),
        );
    }

    fn client_tick_post(&self, host: &mut dyn ClientHost, _: &mut ClientTickPostEvent) {
        let is_open = host.mod_screen() == Some(MOD_ID);
        if host.consume_click(MOD_ID, OPEN_KEY) && !is_open && host.mod_screen_open(MOD_ID) {
            STATE.with(|state| state.borrow_mut().refresh_in = 0);
        }
        if host.mod_screen() != Some(MOD_ID) {
            return;
        }
        let (close, refresh, chapter) = STATE.with(|state| {
            let mut state = state.borrow_mut();
            let refresh = state.refresh_in == 0;
            state.refresh_in = if refresh { 9 } else { state.refresh_in - 1 };
            (std::mem::take(&mut state.close_requested), refresh, state.chapter)
        });
        if close {
            host.mod_screen_close(MOD_ID);
        } else if refresh {
        // ATLAS_TRAIL_BEGIN
            let inventory = host.local_inventory();
        // ATLAS_TRAIL_END
            let entries = CHAPTERS[chapter].quests.iter().map(|quest| Entry {
            // ATLAS_TRAIL_BEGIN
                bag: trail::tally(host, quest, inventory.as_deref()),
            // ATLAS_TRAIL_END
                item: Identifier::parse(quest.icon).ok().and_then(|id| host.item_key(&id)),
                progress: quest.automatic().then(|| {
                    Identifier::parse(quest.id).ok().and_then(|id| host.local_advancement_progress(&id))
                }).flatten(),
            }).collect();
            STATE.with(|state| state.borrow_mut().entries = entries);
        }
    }

    fn client_disconnecting(&self, _: &dyn ClientHost, _: &mut ClientDisconnectingEvent) {
        STATE.with(|state| *state.borrow_mut() = State::default());
    }

    fn screen_render_post(&self, host: &dyn ClientHost, event: &mut ScreenRenderPostEvent<'_>) {
        if host.mod_screen() != Some(MOD_ID) {
            return;
        }
        let draw = &mut *event.draw;
        let view = draw.size();
        let layout = Layout::new(view);
        let mouse = event.screen.mouse;
        draw.fill([0.0, 0.0, view[0], view[1]], 0xdd0b141e);
        let [x, y, w, h] = layout.panel;
        frame(draw, layout.panel, 0xff826f4d, 0xff142131);
        draw.fill([x + 1.0, y + 1.0, w - 2.0, 2.0], GOLD);
        draw_header(draw, layout, mouse);

        STATE.with(|state| {
            let mut state = state.borrow_mut();
            state.layout = Some(layout);
            let chapter = &CHAPTERS[state.chapter];
            // ATLAS_TRAIL_BEGIN
            trail::skyline(draw, layout, state.chapter);
            // ATLAS_TRAIL_END
            let label = format!("{} / {}  {}", state.chapter + 1, CHAPTERS.len(), chapter.title);
            let scale = fit_scale(draw, &label, w - 108.0, 1.0);
            draw.text_scaled(&label, [x + 10.0, y + 35.0], GOLD, false, scale);
            for (row, line) in wrap(draw, chapter.subtitle, (w - 108.0) / 0.84).iter().take(2).enumerate() {
                let scale = fit_scale(draw, line, w - 108.0, 0.84);
                draw.text_scaled(line, [x + 10.0, y + 45.0 + row as f32 * 8.0], MUTED, false, scale);
            }
            button(draw, layout.previous, mouse, "< Prev", state.chapter > 0);
            button(draw, layout.next, mouse, "Next >", state.chapter + 1 < CHAPTERS.len());
            draw_graph(draw, &mut state, layout, mouse);
            draw_details(draw, &mut state, layout, mouse);
            let selected = &chapter.quests[state.selected];
            let predecessor = selected.previous.and_then(|id| {
                CHAPTERS.iter().flat_map(|chapter| chapter.quests).find(|quest| quest.id == id)
            });
            let footer = predecessor.map_or_else(
                || "J or Esc to close".to_owned(),
                |quest| format!("Suggested after {}", quest.title),
            );
            let scale = fit_scale(draw, &footer, w - 20.0, 0.88);
            // ATLAS_TRAIL_BEGIN
            let (footer, scale) = trail::chapter_tabs(draw, layout, mouse, state.chapter, &footer, scale);
            // ATLAS_TRAIL_END
            draw.text_scaled(&footer, [x + 10.0, y + h - 13.0], MUTED, false, scale);
        });
    }

    fn screen_mouse_button_pressed_pre(
        &self,
        host: &dyn ClientHost,
        event: &mut ScreenMouseButtonPressedPreEvent<'_>,
    ) -> Flow {
        if host.mod_screen() != Some(MOD_ID) || event.button != 0 {
            return Flow::Continue;
        }
        let mouse = event.screen.mouse;
        STATE.with(|state| {
            let mut state = state.borrow_mut();
            let Some(layout) = state.layout else { return };
            // ATLAS_TRAIL_BEGIN
            if let Some(index) = trail::tab_at(layout, mouse) {
                trail::jump(&mut state, index);
                return;
            }
            // ATLAS_TRAIL_END
            if contains(layout.close, mouse) {
                state.close_requested = true;
            } else if contains(layout.previous, mouse) {
                state.navigate(-1);
            } else if contains(layout.next, mouse) {
                state.navigate(1);
            } else if contains(layout.detail_previous, mouse) {
                state.detail_page = state.detail_page.saturating_sub(1);
            } else if contains(layout.detail_next, mouse) && state.detail_page + 1 < state.detail_pages(layout) {
                state.detail_page += 1;
            } else if let Some(index) = (0..CHAPTERS[state.chapter].quests.len()).find(|i| contains(layout.node(*i), mouse)) {
                state.select(index);
            }
        });
        Flow::Cancel
    }

    fn screen_key_pressed_pre(&self, host: &dyn ClientHost, event: &mut ScreenKeyPressedPreEvent<'_>) -> Flow {
        if host.mod_screen() != Some(MOD_ID) {
            return Flow::Continue;
        }
        if host.mod_key(MOD_ID, OPEN_KEY).is_some_and(|(key, _)| key == event.key) {
            STATE.with(|state| state.borrow_mut().close_requested = true);
            return Flow::Cancel;
        }
        let direction = match event.key {
        // ATLAS_TRAIL_BEGIN
            key if trail::key(key) => return Flow::Cancel,
        // ATLAS_TRAIL_END
            "key.keyboard.left" => -1,
            "key.keyboard.right" => 1,
            _ => return Flow::Continue,
        };
        STATE.with(|state| state.borrow_mut().navigate(direction));
        Flow::Cancel
    }
}
