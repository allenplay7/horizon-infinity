use mod_api::{
    AddPackFindersEvent, Identifier, PackPosition, PackRegistration, PackType, Text,
};

const LOCATION: &str =
    "infinity_local_world_registrations:data/infinity_local_world_registrations/datapacks/silent_gems_features";

const POWAH_LOOT: &str = "infinity_local_world_registrations:data/infinity_local_world_registrations/datapacks/powah_ore_loot";
pub(super) fn add_pack_finders(event: &mut AddPackFindersEvent<'_>) {
    if event.packs.pack_type() == PackType::ClientResources {
        let location = Identifier::parse(
            "infinity_local_world_registrations:assets/infinity_local_world_registrations/resourcepacks/drawers",
        )
        .expect("drawer compatibility pack location");
        let mut pack = PackRegistration::new(
            location,
            PackType::ClientResources,
            Text::literal("Max Functional Storage drawer models"),
        );
        pack.always_active = true;
        pack.hidden = true;
        pack.position = PackPosition::Top;
        event.packs.add_pack_finders(pack).expect("drawer compatibility pack");
        return;
    }
    if event.packs.pack_type() != PackType::ServerData {
        return;
    }
    register(event, LOCATION, "Max Silent Gems feature compatibility", PackPosition::Bottom);
    register(
        event, POWAH_LOOT, "Max Powah ore loot compatibility", PackPosition::Top,
    );
}

fn register(
    event: &mut AddPackFindersEvent<'_>, location: &str, title: &str, position: PackPosition,
) {
    let mut pack = PackRegistration::new(
        Identifier::parse(location).expect("WorldReferences data-pack location"),
        PackType::ServerData,
        Text::literal(title),
    );
    pack.always_active = true;
    pack.position = position;
    event.packs.add_pack_finders(pack).expect("WorldReferences data pack");
}
