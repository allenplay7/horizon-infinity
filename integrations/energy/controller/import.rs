// The Miner and other machines can refuse insertion into their output slots.
// Use the host journal for both inventories. Never put a rejected stack back
// by hand. An explicitly configured void filter still consumes its excess.
pub(crate) fn import_slot(
    host: &mut dyn ServerHost, level: LevelRef, sources: &[Source],
    cap: &Capability<dyn ResourceHandler<ItemResource>>, index: usize,
    resource: &ItemResource, limit: u32,
) -> u32 {
    let Some(proto) = resource.to_stack(1) else { return 0 };
    let mut want = limit;
    for _ in 0..2 {
        let result = host.transaction(|h, tx| {
            let got = cap.extract(h, tx, index, resource, want);
            if got == 0 || got > want {
                return Err(0);
            }
            let stack = keep_count(proto.clone(), got).ok_or(0u32)?;
            match insert(h, level, sources, stack) {
                None => Ok(got),
                Some(rest) => Err(got.saturating_sub(rest.count())),
            }
        });
        match result {
            Ok(moved) => return moved,
            Err(0) => return 0,
            // Roll back both sides and try just the amount that fit, once.
            Err(fit) => want = fit,
        }
    }
    0
}
