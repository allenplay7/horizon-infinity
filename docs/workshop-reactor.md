# Power a Builder with Extreme Reactors

[Install Workshop with Outlands](workshop-full.md) · [Mod list](workshop-coverage.md) · [Recorded results](../tests/workshop-reactor.json)

**Use a construction card for this setup.** [Quarry cards can duplicate drops](limitations.md#quarry-output-in-workshop) on the installed Builder version.

A **3×3×3 basic reactor** ran an RFTools Builder directly and then charged a Powah Starter Energy Cell. The completed job and both energy buffers survived a full game restart.

![A Builder below a chest beside the reactor, with the three magenta wool blocks it placed](images/workshop-reactor.png)

## Build the reactor

This setup uses **Extreme Reactors 0.2.38**, **RFTools Builder 0.2.39** and **Powah 0.2.78**. We tested solo on Windows with supplied blocks, fuel and a configured card. Gathering every part in Survival, active cooling, fluid waste handling and a dedicated-server reactor still need testing.

1. Make a 3×3 floor of basic reactor casing. Use casing for all four corners of the middle layer and all eight outer blocks of the roof.
2. Put one fuel rod in the middle. Put the control rod in the roof directly above it.
3. Looking at the front, put a controller in the middle of that face. Use a solid access port on one side and an active FE power tap on the opposite side. Close the back with casing. The first configuration uses 22 casing blocks.
4. Place the Builder directly against the tap. Put a chest containing **three magenta wool** on top of the Builder. Leave at least five blocks of clear space east of the Builder.
5. Supply two Yellorium ingots through the access port. The controller should report 2,000 fuel, zero waste and a formed 3×3×3 reactor.

## Run a three-block job

Hold the default shape card in your main hand. In the disposable test world we used these commands to make a solid box three blocks wide, centered four blocks east of the Builder.

```text
/rftoolsbuilder shape box 3 1 1 solid
/rftoolsbuilder offset 4 0 0
```

Right-click the Builder with the card. Check that it reports **not enough power** while the fresh reactor is off. Right-click the reactor controller with an empty hand. The Builder should take the wool from the chest and place it three, four and five blocks east of itself.

| Observation | Reactor fuel / waste | Builder energy | Job cost | Chest | Placed |
| --- | --- | ---: | ---: | ---: | ---: |
| Starting up | 2,000 / 0 | 450 FE | 0 FE | 3 | 0 |
| Job complete | 1,999 / 1 | 3,056 FE | 1,500 FE | 0 | 3 |
| Before closing | 1,989 / 11 | 13,223 FE | 1,500 FE | 0 | 3 |
| After relaunch | 1,989 / 11 | 13,223 FE | 1,500 FE | 0 | 3 |

The tap supplied the energy. Each placement cost 500 FE. No energy command or cable was used. The Builder stayed at three placements after the restart.

## Add a second output

Replace the center back casing with a second active FE tap and put an empty Powah Starter Energy Cell against it. The reactor re-formed. We saw the cell climb from 171 FE to 48,752 FE. Setting rod insertion to 100% held fuel and waste steady while the reactor cooled. The cell finished at **55,125 FE** and reopened with the same charge. The Builder's stored energy stayed at 13,223 FE during these later readings. We haven't verified equal distribution between taps.

![Rear view showing the Powah cell on the second tap, the chest and the Builder](images/workshop-reactor-cell.png)

## Check a saved test world

These coordinates apply to our test rig. The controller faces north. Use the status commands with your own coordinates for a different layout.

| Part | X, Y, Z |
| --- | --- |
| Controller | 81, 221, 560 |
| Fuel rod and control rod | 81, 221, 561 and 81, 222, 561 |
| Access port | 80, 221, 561 |
| Active taps | 82, 221, 561 and 81, 221, 562 |
| Builder and chest | 83, 221, 561 and 83, 222, 561 |
| Powah cell | 81, 221, 563 |

```text
/bigreactors status 81 221 560
/rftoolsbuilder status 83 221 561
/rftoolsbuilder energy 83 221 561
/data get block 81 221 563 energy
/bigreactors insertion 81 221 560 100
```

For this exact test layout, wait for the cell reading to stabilize and close the game. Run the first command from the repository root. Reopen the world, check the machine readings, close again and run the second command. The script reads the saved block entities and three placed blocks in the Overworld. It leaves the world untouched.

```powershell
python integrations/energy/check_reactor.py WORLD > before.json
python integrations/energy/check_reactor.py WORLD --before before.json
```

## Collect Cyanite from a solid access port

Leave **the output slot clear** or keep a partial stack of Cyanite there. With automatic ejection, every 1,000 mB of waste produces one Cyanite ingot. Manual mode holds the waste. On this build the reactor keeps burning fuel even when both the reactor and external cell are full. Insert the rods fully to stop fuel use.

We tested a second basic reactor in the combined solo pack. The 5 by 5 by 5 shell contained 27 fuel rods with nine control rods on top. We used 32 supplied Yellorium ingots, a solid access port, an active FE tap and a Powah Basic Energy Cell. We used tick sprint to advance the simulation.

| Observation | Fuel (mB) | Waste (mB) | Output slot |
| --- | ---: | ---: | --- |
| Manual ejection | 30,951 | 1,049 | Empty |
| Automatic, 100% insertion | 30,934 | 1,066 | One cobblestone |
| Same settings with obstruction removed | 30,934 | 66 | One Cyanite ingot |
| After a second burn and full insertion | 29,814 | 186 | Two Cyanite ingots |
| After a full restart | 29,814 | 186 | Two Cyanite ingots |

Clearing the test obstruction released one ingot without losing the remainder. The next ingot stacked in the port. The Powah cell kept **4,000,000 FE** through the restart. The final 29,814 mB of fuel, 186 mB of waste and two ingots account for the original 32,000 mB. This test used commands for settings and slot changes. It did not test extracting the stack with a hopper.

[Controller and port readings](../tests/workshop-waste.json) · [Closed-save checker for this layout](../integrations/energy/check_waste.py)

## Blue Crystalite

Fresh Workshop with Outlands installations include a client model for Regions Unexplored's **Blue Crystalite** in `infinity-layers.zip`. The original port supplies six directional block states and no model. We use Minecraft's ice crystal as a visual fallback. The original artwork is unavailable in this port.

All six orientations rendered in the test world. The model warning disappeared on both launches. This test used placed blocks. [Natural region generation](workshop-terrain.md) remains limited.

![Five orientations of the pale blue crystal model against a deepslate wall](images/workshop-crystalite.png)
