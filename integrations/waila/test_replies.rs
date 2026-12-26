//! Exercise the shipped deferred reply queue without Horizon or the SDK.
use std::sync::OnceLock;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct PlayerRef { uuid: u128, handle: u32 }

impl PlayerRef {
    fn uuid(self) -> u128 { self.uuid }
}

#[derive(Debug, PartialEq, Eq)]
pub struct InfoRequest { target: i32 }

pub struct InfoReply { target: i32 }

pub trait ServerHost {
    fn answer(&mut self, player: PlayerRef, request: &InfoRequest) -> Option<InfoReply>;
    fn send(&mut self, player: PlayerRef, reply: &InfoReply);
}

#[derive(Default)]
struct Host {
    queries: Vec<(PlayerRef, i32)>,
    replies: Vec<(PlayerRef, i32)>,
}

impl ServerHost for Host {
    fn answer(&mut self, player: PlayerRef, request: &InfoRequest) -> Option<InfoReply> {
        assert!(PENDING.try_lock().is_ok(), "queue must be unlocked before reading the world");
        self.queries.push((player, request.target));
        (request.target >= 0).then_some(InfoReply { target: request.target })
    }

    fn send(&mut self, player: PlayerRef, reply: &InfoReply) {
        assert!(PENDING.try_lock().is_ok(), "queue must be unlocked before sending");
        self.replies.push((player, reply.target));
    }
}

struct ReplyToken;
impl ReplyToken {
    fn send(&self, host: &mut dyn ServerHost, player: PlayerRef, reply: &InfoReply) -> Result<(), ()> {
        host.send(player, reply);
        Ok(())
    }
}

static REPLY: OnceLock<ReplyToken> = OnceLock::new();

mod server {
    use super::{InfoReply, InfoRequest, PlayerRef, ServerHost};

    pub(super) fn answer(host: &mut dyn ServerHost, player: PlayerRef, request: &InfoRequest)
        -> Option<InfoReply>
    {
        host.answer(player, request)
    }
}

#[macro_export]
macro_rules! note {
    ($($t:tt)*) => {{ let _ = format_args!($($t)*); }}
}

mod log {
    pub use crate::note as warn;
}

include!("replies.rs");

fn player(uuid: u128, handle: u32) -> PlayerRef {
    PlayerRef { uuid, handle }
}

fn request(player: PlayerRef, target: i32) {
    enqueue(player, InfoRequest { target });
}

fn latest_for_exact_handle() {
    clear();
    let first = player(1, 10);
    let second = player(2, 20);
    let rejoined = player(1, 30);
    request(first, 111);
    request(second, 222);
    request(first, 112);
    request(rejoined, 333);

    let mut host = Host::default();
    answer_pending(&mut host, first);
    answer_pending(&mut host, first);
    assert!(host.queries.is_empty(), "the old handle must not consume a request");
    answer_pending(&mut host, second);
    answer_pending(&mut host, rejoined);
    answer_pending(&mut host, second);
    answer_pending(&mut host, rejoined);
    assert_eq!(host.queries, [(second, 222), (rejoined, 333)]);
    assert_eq!(host.replies, host.queries);

    request(rejoined, -1);
    answer_pending(&mut host, rejoined);
    answer_pending(&mut host, rejoined);
    assert_eq!(host.queries.last(), Some(&(rejoined, -1)));
    assert_eq!(host.queries.len(), 3);
    assert_eq!(host.replies.len(), 2, "a rejected request must not bypass the original answer checks");
}

fn cleanup_and_expiry() {
    clear();
    let first = player(1, 1);
    let second = player(2, 2);
    request(first, 11);
    request(second, 22);
    forget(first.uuid());
    assert!(take(first).is_none());
    assert_eq!(take(second), Some(InfoRequest { target: 22 }));

    request(first, 10);
    request(second, 20);
    for _ in 0..3 { expire(); }
    request(first, 11);
    expire();
    assert!(take(second).is_none(), "four expiry calls retire an unprocessed request");
    assert_eq!(take(first), Some(InfoRequest { target: 11 }), "replacement resets TTL");

    request(first, 30);
    request(second, 40);
    clear();
    assert!(take(first).is_none() && take(second).is_none());
}

fn bounded_queue_still_replaces_existing_requests() {
    clear();
    for uuid in 1..=256 {
        request(player(uuid, 1), uuid as i32);
    }
    let rejected = player(257, 1);
    request(rejected, 257);
    assert!(take(rejected).is_none());
    let rejoined = player(256, 2);
    request(rejoined, 258);
    assert!(take(player(256, 1)).is_none());
    assert_eq!(take(rejoined), Some(InfoRequest { target: 258 }));
    request(rejected, 259);
    assert_eq!(take(rejected), Some(InfoRequest { target: 259 }));
    for uuid in 1..256 {
        assert_eq!(take(player(uuid, 1)), Some(InfoRequest { target: uuid as i32 }));
    }
}

fn main() {
    assert!(REPLY.set(ReplyToken).is_ok());
    latest_for_exact_handle();
    cleanup_and_expiry();
    bounded_queue_still_replaces_existing_requests();
}
