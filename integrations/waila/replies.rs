/// Horizon Infinity: only the newest crosshair target per player matters.
/// Payload callbacks capture identity and plain request data, never a host.
static PENDING: std::sync::Mutex<Vec<(PlayerRef, InfoRequest, u8)>> = std::sync::Mutex::new(Vec::new());

fn enqueue(player: PlayerRef, req: InfoRequest) {
    let mut pending = PENDING.lock().unwrap_or_else(|e| e.into_inner());
    if let Some(slot) = pending.iter_mut().find(|slot| slot.0.uuid() == player.uuid()) {
        *slot = (player, req, 4);
    } else if pending.len() < 256 {
        pending.push((player, req, 4));
    }
}

fn take(player: PlayerRef) -> Option<InfoRequest> {
    let mut pending = PENDING.lock().unwrap_or_else(|e| e.into_inner());
    let index = pending.iter().position(|slot| slot.0 == player)?;
    Some(pending.swap_remove(index).1)
}

pub fn forget(uuid: u128) {
    PENDING.lock().unwrap_or_else(|e| e.into_inner()).retain(|slot| slot.0.uuid() != uuid);
}

/// The server calls this at the start and end of each tick, including frozen steps.
pub fn expire() {
    PENDING.lock().unwrap_or_else(|e| e.into_inner()).retain_mut(|slot| {
        slot.2 = slot.2.saturating_sub(1);
        slot.2 != 0
    });
}

pub fn clear() {
    PENDING.lock().unwrap_or_else(|e| e.into_inner()).clear();
}

pub fn answer_pending(host: &mut dyn ServerHost, player: PlayerRef) {
    let Some(req) = take(player) else { return };
    // The lock is released before any host call. The original responder checks
    // current level, distance, permissions, rate and container locks here.
    if let (Some(reply), Some(token)) = (crate::server::answer(host, player, &req), REPLY.get()) {
        if let Err(e) = token.send(host, player, &reply) {
            log::warn!("waila: reply not sent: {e:?}");
        }
    }
}
