//! Delay the first crafting snapshot for about one second of live client ticks.

const SETTLE_TICKS: u8 = 20;

pub(crate) struct Settle(u8);

impl Default for Settle {
    fn default() -> Self {
        Self(SETTLE_TICKS)
    }
}

impl Settle {
    pub(crate) fn ready_on_tick(&mut self) -> bool {
        if self.0 == 0 {
            return true;
        }
        self.0 -= 1;
        false
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn times_out_without_a_recipe_notification() {
        let mut settle = Settle::default();
        for _ in 0..SETTLE_TICKS {
            assert!(!settle.ready_on_tick());
        }
        assert!(settle.ready_on_tick());
        assert!(settle.ready_on_tick());
    }

    #[test]
    fn each_invalidation_restarts_the_wait() {
        let mut settle = Settle::default();
        for _ in 0..2 {
            for _ in 0..SETTLE_TICKS - 1 {
                assert!(!settle.ready_on_tick());
            }
            settle = Settle::default();
        }
        for _ in 0..SETTLE_TICKS {
            assert!(!settle.ready_on_tick());
        }
        assert!(settle.ready_on_tick());
    }
}
