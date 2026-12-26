    // Infinity: an explicit vertical connection. Run after the controller has
    // been written back so both buffers participate in one host transaction.
    fn block_entity_tick_post(&self, host: &mut dyn ServerHost, event: &mut BlockEntityTickPostEvent<'_>) {
        if crate::rsnet::canon(event.block) != CONTROLLER { return; }
        let Some(pos) = event.entity.position(host) else { return };
        let Some(level) = event.entity.level(host) else { return };
        let Some(now) = level.game_time(host) else { return };
        let phase = i64::from(pos[0]) * 13 + i64::from(pos[2]) * 7 + i64::from(pos[1]);
        if (now + phase).rem_euclid(20) != 0 || !crate::energia::required(host) { return; }

        let below = [pos[0], pos[1] - 1, pos[2]];
        let Some(block) = level.block(host, below) else { return };
        if block.id(host) != "infinity_nexus_miner:miner" { return; }
        let Some(target) = level.capability(host, &ENERGY, pos, Some(Direction::Down)) else { return };
        // Boot a small network without emptying an adjacent machine into the
        // controller's 32,000 FE tank. Other sources can still fill the tank.
        let demand = 200u32.saturating_sub(target.amount(host)).min(100);
        if demand == 0 { return; }
        let Some(source) = level.capability(host, &ENERGY, below, Some(Direction::Up)) else { return };
        let _ = host.transaction(|h, tx| move_energy(h, &source, &target, demand, tx));
    }
