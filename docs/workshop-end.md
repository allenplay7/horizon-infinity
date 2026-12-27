# The End in Workshop

[Install the combined pack](workshop-full.md) · [Gateway finder](#find-your-return-gateway) · [Test results](../tests/workshop-end.json)

**Bring two wooden trapdoors and plenty of blocks.** In this build an Ender Pearl can enter an End gateway and leave you behind. We travelled both ways by crawling through the opening. The return gate can be far below your landing spot.

## Get through an End gateway

![An End gateway reached by an End Stone platform](images/workshop-gateway.png)

1. Build a wide platform level with the bedrock ledge under the opening. Extend it on both sides of your approach so you have room to land on the way back.
2. Face the opening. Place a wooden trapdoor on the **lower half of the side face** of the bedrock directly above it. The closed trapdoor should stick out towards you, one block above your floor.
3. Open the trapdoor against the bedrock. Walk up to it, close it over your head and move forward while crawling.
4. Keep track of the gateway on the far side. It can be above a void or below an island. Build a safe way to reach it and repeat the steps for the return trip.

The hand-placed trapdoor worked in Survival. We also used commands to make test platforms, approach the gates and reach the return gate below the island. The crawl itself carried the player between islands in both directions, twice.

**If a pearl stalls, avoid throwing more.** The first throw can still move you later when the destination becomes active. The gateway advancement alone does not confirm that you travelled. In [two-player Outlands](outlands-multiplayer.md#using-an-end-gateway), a teammate crawling through also brought the thrower along.

## Find your return gateway

Close the world or stop the server. From the extracted Horizon Infinity folder, give the checker the world folder containing `level.dat`.

```powershell
python integrations/worldgen/check_end_fight.py --links "C:\path\to\saves\InfinityHarvest"
```

The checker reads the saved End chunks without changing them. It lists inner ring coordinates on the left and outer gateway coordinates on the right. **Paired** means the saved blocks exist and point to each other. An unpaired gate has no recorded destination yet. A missing or one-way link needs a closer look. The checker cannot tell whether a given landing or approach is safe.

On seed 4242 the result was `(-92, 75, 29) <-> (-1133, 197, 359)`. The player landed at **Y 249**, 52 blocks above the return gateway. These coordinates depend on the world.

## Stronghold and dragon

On the same seed, the YUNG's Better Strongholds portal was centered at **1450, -20, 554**. We mined two stone brick stairs covering frames with a Refined Obsidian Pickaxe. All 12 Eyes of Ender went in and nine portal blocks lit up.

![Activated End portal in the stronghold](images/workshop-portal.png)

The portal opened onto a 5 by 5 obsidian platform. We destroyed ten crystals with a bow, opening the two cages with the pickaxe. The Refined Obsidian Sword registered 12 attack damage. The 46 damaging swings each used one durability. After the last hit the dragon flew back to the center and died.

![The dragon egg over the activated exit portal](images/workshop-exit.png)

The first exit showed the credits and returned the player to the Overworld. After a full restart the stronghold portal worked, the dragon stayed gone and the second exit returned directly. The player kept 7,200 XP. The two closed saves agreed on the victory flags, 20 active exit blocks, one egg and one paired gateway on the inner ring.

## What the test covers

This was a Windows solo test of Workshop with Outlands on Horizon `0342a42`. We used the existing prepared world, supplied materials, teleportation for positioning, healing, regeneration, resistance and slow falling. The player fought in Survival using actual bow and sword attacks. This run leaves unassisted gearing, combat balance, dragon resummoning and multiplayer untested. The [Better End Island templates](workshop-play.md#end-island) still did not replace the central arena.

- **Pearl travel** worked when we temporarily kept nine destination chunks active. We removed that setting and threw again from the same place with the same aim. The player stayed put until we reactivated the destination, then travelled without spending another pearl. We removed the test loads and confirmed none remained. The test suggests that the distant pearl can stop ticking. It does not isolate the exact engine cause.
- **Fight status** still showed `killed=false` on the client after victory. Both advancement checks passed. The [closed-world checker](../integrations/worldgen/check_end_fight.py) verified the persistent fight record, egg, portal and gateway. Its default mode expects this first-kill layout with the egg still present. Use `--links` for normal worlds.
