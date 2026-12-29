# Battery Quest player guide

Find controls, practice circuits, and examples for Signal Island and the battery workbench. Start with [installation and your first circuit](../README.md) if you’re new to the game.

- [Signal Island](#signal-island), the [first circuit](#the-first-circuit), and [circuits with real jobs](#circuits-with-real-jobs)
- [Battery Watch](#battery-watch)
- [Sandbox](#sandbox), the [Logic board](#logic-board), and [Meter Bay](#meter-bay)
- [Parts and sample circuits](#try-a-circuit), [KiCad import](#kicad-import), and the [battery model](#how-the-calculation-works)
- [Record a walkthrough](#record-a-walkthrough) or find [developer commands](#code-and-checks)

## Home and settings

On first launch, choose **Campaign**, **Sandbox** or **Characters**. Click a mode or use the arrows and **Enter**. You can click the raised keys on the screen, too. Home also has separate buttons for **Battery Watch [W]** and **Logic board [L]**. On later visits the game opens on the campaign map. Choose **Home** to switch modes.

**Try a part.** In Characters, click any card or use the arrows and **Space**. Light the buoy, test the NOT gate, open the stage curtain, move the meter needle or launch the rocket. The NOT stays green while enabled. Give it a 1 and the output flips to 0. None of these switches change your saved circuits.

![All five guide switches on, including the enabled NOT with an input of 1 and an output of 0](../assets/guide-switches.png)

Choose the gear on Home or the campaign map to set **Reduced motion**, **Confirm result shortcuts** or **Entry animations**. During a circuit or measurement, press **F10** to pause in place. The large campaign and Logic boards also have **Settings** in **Tools**. Choose a row or use **Up / Down** and **Space**. Press **Esc** to return. If an option fails to save, press **R** to retry without changing it again.

## Signal Island

The [full playthrough](#record-a-walkthrough) includes the Sandbox battery test, the tutorial, 45 story levels, five Pier bonus levels, 20 Meter Bay levels, Clock practice, FPGA practice, and Battery Watch. Use the MP4 chapter menu or its matching Markdown file to find a level or practice.

For a closer look at the wiring, find the **Zoom** chapters. At the pier, follow both plugs on one jumper, then see how the blue row connects across the gaps. At **Balance bridge**, open **Circuit drawing** from Tools to add cargo to a scale. Choose where the black probe goes and compare a zero with **OPEN** on the real board. Look for the rings where each lead touches.

In **Boot camp**, spot the missing ground. In **Greenhouse pump**, wire a controller that waters the plants when asked and stops if the tank runs dry. Try a dry tank while the plants are still asking for water. The Nano pin map lets you try the same signal changes on a practice circuit without stopping the pump on your board.

In **Freeze frame**, watch the saved bit as the input changes. Pick an earlier move to see what the last Tick copied. In **Duet**, try a Tick with one missing input, then watch both practice chips save their bits together.

The [Aurora Atoll chapter list](aurora-playthrough.md) and the [original 40-level guide](signal-island-walkthrough.md) give times for older recordings.

### Circuits with real jobs

Find these levels on the campaign map as you unlock them. Try the comparisons in the lesson or on your own wired board.

- **Logic Grove · Level 13 · Quiet water.** Turn on request **C**, then start motor **A**. Stop it and try motor **B**. Watch the recorder switch between **Recording** and **Idle**. **Interference** means the recorder kept running while a motor was on. Use **Check** to trace the signal to the recorder.
- **Logic Grove · Level 16 · Radio check.** Find a message the receiver accepts. Flip one switch, then another, and compare **Accept** and **Resend**. The third switch, **C**, represents an extra bit sent with the message to help detect a change.
- **Clockwork Hall · Level 34 · Backbeat.** Start with a working board and L at 0. Press **Tick [T]** three times. The sensor takes a sample as its clock rises, gets ready as it falls, and takes the next sample on the third Tick. Compare the last event with the next expected one. A clock signal that stays high or low gives no new sample.
- **Aurora Atoll · Level 42 · Dock tag reader.** Use **A** to put a pass in the slot and **Tick** to save whether it’s there. Try taking the pass out and putting it back between Ticks. Then try again with a Tick while the slot is empty. Compare the reader’s response.

**No signal** means the device cannot read its input. A circuit can also send a valid **0 V** that leaves the recorder idle or tells the receiver to ask for a resend.

### Start and navigate

Choose **Campaign** on the home screen, then select the tutorial marker on the pier. Tralalero Tralala, a shark in three blue sneakers, needs your help bringing a ferry home. On the practice board, click a hole to see its five connected contacts. Choose **Bridge gap** to join both sides of that column, then try a neighboring column.

**See the circuit up close.** In any story lesson, click **Zoom** or press **Z**. The holes, switches, gates and labels double in size. Try a connection or flip a switch in this view. Press **Z** or **Esc** to bring the guide back with the same circuit and step.

Use **Left** and **Right** to choose a mode on Home or select levels on the map. A spark follows the path and a white ring marks the selected level. Use **Tab** and **Shift+Tab** to change worlds. **Enter** on a locked level finds a playable challenge. On a fresh save, pressing **Enter** on Home, on the pier and in the preview takes you straight into the tutorial.

**Click the keys along the bottom of a map** to use the same controls with the mouse. Up and Down scroll the route. Left and Right move the white ring. A gold arrow and a short message tell you when you’ve reached an edge. The words beside **Enter** name the level it will open or find.

![The Pier with the tutorial selected. The left arrow lights up beside First level.](../assets/map-keys.png)

Click an unlocked level or press **Enter** to preview its goal and see the lamp terminals or instrument. Choose the green **Play**, **Resume** or **Replay** button, or press **Enter** again. A quick double-click on the same level leaves the preview open. **Esc** cancels the preview. The gear lets you change **Entry animations** and use **Confirm result shortcuts** to control the popup for Next and Replay on result screens.

The tutorial’s **Resume** card names the next part to place. If a saved clock board has lost a signal, **Clock paused** shows the stored Q bits and names the D input that needs attention.

### Board controls

**The breadboard fills the window.** The line beside the level name tells you what to do next. Open **Tasks** (**F4**) for the full checklist and your guide’s advice. When the checklist calls for a button, you can use the input, **Tick** or **Check** at the bottom right with the checklist open. Open **Tools** (**F5**) for lessons, controls, datasheets and settings. The **Wire** menu below the board sets a color for new jumpers. Select an existing wire to change **Wire** to **Recolor**. Click outside a menu or press **Esc** to close it without dropping your loose wire.

**Read the buttons.** A gold edge shows where you’re pointing. A blue tab with a reversed arrow marks an open menu. Look for the mint button with a lightning bolt to check or run the circuit. The small red and green lamps beside **0** and **1** match powered inputs on the board. An unpowered button can still be held, so check its supply before you troubleshoot the wiring. **Clear** removes the wires on every board. **Undo** restores them. Dim controls have no edit to apply. If you’re holding a loose wire, **Ctrl+Z** cancels it first.

![Night watch with room between Tasks, Tools, Parts and Guide. The plus button beside Board 1 adds a board.](../assets/board-controls.png)

**Turn a page.** Click **+** beside **Board 1** to add a second board. The page arrows appear when there’s another board to visit. Switch boards with the arrows or **Page Up / Page Down**. The new board’s contacts are visible during the gold sweep. You can connect a loose wire or set down a probe as soon as the board changes. Look for the same edge in lessons, gate stock, the parts list, Recent builds and long truth tables. On the map, the current turn continues while you hold **Shift**, and **Tab** then turns back. **Reduced motion** makes the change instant.

**Read the story.** The guide’s dialogue appears letter by letter. Click the bubble or press **Space** or **Enter** to finish the current message. Press again to continue. **Back** shows the previous message in full. Completed messages stay fully visible when you revisit them in the same scene. Press **Esc** to skip the scene. With **Reduced motion**, the full message appears immediately.

**Untangle a busy board.** Open **Tools → Tidy** or press **Ctrl+L**. A plug can slide to a free hole on the same metal strip. A gold square briefly marks each plug that moved. The game keeps your connections, bend points and wire colors, so a wiring mistake is still yours to find. If a shortcut would hide another plug or add more crossings, Tidy leaves that layout alone. Press **Ctrl+Z** to put every plug back.

**Reshape a wire.** Select a wire, then choose **Tools → Reshape wire** or press **Q**. Click the board to add a bend and drag a square handle to move it. With the keyboard, use the arrows to aim and **Space** to add a bend. Press **Enter** to keep the route, **Esc** to cancel, or choose **Auto route** to let the board route it again. Use the wire's **Move** buttons to change where its plugs connect.

If **Find PWR [J]** was showing, you can still use it while the Tidy message is visible. Wait a moment to see the power clue again.

**Choose a wire color.** On the big board, press **C** or click **Wire**. The check mark shows the current color. Point at a button or use the arrow keys to preview the next color on a tiny jumper. **Enter** picks it and **Esc** closes the menu without changing it. For a shortcut, press **0** for Auto or **1–8** for a color while the menu is open. Select a wire before pressing **C** to recolor just that wire. **Undo** restores its old color. The circuit still works the same way.

**Choose a color while measuring.** With probes on the big board, click **Color** or press **C**. With **Guide** open, press **C**. The colors take the place of the lower toolbar, keeping the contacts and reading in view. Pick a color with **0–8** or browse with the arrows and press **Enter**. For example, **C** then **1** picks red for the next wire. Pressing **1** after the strip closes operates the first input again. **Esc** cancels the choice and keeps a lifted probe in hand.

**Open Parts** to place components without shrinking the board. Drag a card onto the board, or click the card and then a clear spot. The strip below the board shows what you’re carrying. Press **R** to turn a resistor. Its labeled contacts show exactly where it will land. A red outline means the spot is blocked. Choose another spot or press **Esc** to cancel. Leaving the window during a drag also cancels it.

**Place parts with the keyboard.** On the big Campaign or Logic board, press **F3** to open Parts. Use the arrow keys or **Tab** to browse and **Enter** to pick up a part. The arrows move the preview one hole at a time. Press **R** to turn a resistor, **Enter** to place or **Esc** to cancel. On a campaign card, **F** finds the mounted part’s pins without moving it. Use **Page Up** and **Page Down** to browse extra gate cards.

**Light the practice lamp.** Open **Controls** with **F1** on a campaign or Logic board, even halfway through a wire. In column 8, click one marked hole above the center gap and one below it. Each group of five holes shares a metal strip. A jumper between the strips completes the loop through the resistor and lights the lamp. If you pick two holes on the same strip, the first end stays put so you can try the other side.

![Night watch practice circuit with a jumper joining the two strips and a lit moon](../assets/wire-practice.png)

Follow the gold button below the practice board through **Aim**, **Start wire**, **Find** and **Connect**. With a keyboard, press **W**, **Enter**, **Tab**, then **Enter**. **R** resets the practice circuit. **Esc** returns to your original wire or part. With hand probes active, **F1** opens meter practice. **F10** lets you change motion in either exercise. Your score and hints stay the same.

**Relight a lamp.** After the practice lamp lights, choose **Repair [T]**. On the new board, pick two free holes to reconnect the lamp. Click either plug or press **Z** to lift an end. **Again [R]** clears the practice wire. **Back** returns to your own board.

**Aim at a contact.** Choose **Aim** beside the zoom buttons or press **W**. Gold corners mark your target. Click the arrows to move between holes, **Tab** to jump to the next pin or rail and **Enter** to place each end. The matching keyboard keys work too. Use **Shift+Tab** to go back or **Page Up** and **Page Down** to change boards. A dashed line previews the wire. Red warns of a conflict. Moving the mouse across the board keeps your aim. Press **W** over a different hole to aim there, or click a hole directly. **Esc** cancels a loose end or leaves aiming mode. Once you leave aiming mode, **Enter** checks the circuit.

**Check after a wire edit.** While you hold a loose end, the Check or Finish button shows a pause icon. Place the end or press **Esc** to cancel the edit, then check the board. With Aim active, **Enter** still places the end at the gold corners.

**Try Night watch.** Use **Place all** on a fresh board. Choose **Aim** and **Tab** to reach **A** on the button. Choose **Enter**, then **Tab**. Follow the dashed wire to **N1** on the NOT gate and choose **Enter** to connect it. If you placed the parts yourself, use **Tab** until you reach the named pin. You can also click the two pins directly.

![The gold Enter button is ready to connect A to N1. The dashed wire shows the proposed route.](../assets/aim-wire.png)

**Aim a probe.** The same buttons work with hand probes. If a tip is already in the hole, **Enter** dims and the last reading stays visible. Choose a different hole. **Esc** leaves aiming mode so you can use **Tab** to lift one tip.

**Compare boards.** In Sandbox, choose **Try NOT**. The meter reads 5.00 V. Click **+** beside the board number to add a board. Use the left arrow beside **B2/2** to return to B1. The small marker under the number shows your position.

1. Choose **Move black B1**. Point at the black tip on the blue rail and press **W**. Click the right arrow beside **B1/2** to aim at the matching hole on B2. The meter holds the old reading until you place the tip.
2. Choose **Enter**. The black probe now floats because B2 has its own rails. Press **Esc** to leave Aim. **Move red B1** and **Move black B2** show where the probes are.
3. Choose **Move black B2**. Point at the black tip, press **W**, return to B1 and choose **Enter**. The meter reads 5.00 V again. Press **Esc**, then **2** to raise EN. This time the gate output floats. Press **2** again to re-enable it.

![The green NOT gate on B1 is still driving its lamp. The black probe is on the free rail of B2.](../assets/probe-boards.png)

**Check a task mid-wire.** While the dashed wire points to **N1**, open **Tasks** with **F4**. The gold corners mark the pin you left. The strip below the board shows both ends. Use **Tab** or the arrows to choose a button and **Enter** to use it. Choose **Resume** or press **Esc** to return to N1, then **Enter** to connect. The same shortcuts open **Readings** and **Tools** on the Logic board.

![Night watch with Tasks open, gold corners around N1 and the Resume button beside the two pin addresses](../assets/resume-wire.png)

**Guide** or **F2** opens the library, live diagrams and detailed readings beside the board. **Big board** or **F2** brings the board back to full width. You keep your zoom, loose wire and measurements. The board pauses a resize while you hold a part or pan. If a circuit check finds a problem, the guide can open alongside the marked wire.

With **Guide** open, the large row above the board shows your current task. Select **Tasks** or press **F4** to see all the steps together. Hover over a pin to see it at **2×** and find out what it does. For example, the **+** and **−** labels show where current enters and leaves a lit LED. Choose the gold arrow for the current step or press **Esc** to return to the same circuit.

### The first circuit

**Try a bridge.** In the first lesson, click a hole or use the arrow keys. The five holes on that clip turn green. Press **Space** to bridge the center gap and join all ten. Move one column sideways. Which five holes are connected now? **Enter** advances the lesson and **Backspace** returns to the previous page. **Esc** takes you straight to the board. **F10** lets you change motion settings without losing your place.

The shark sets out a 330 Ω resistor and a lantern for your first circuit. Click one marked contact to start a wire, then click the second to connect it. An exposed hole on the same strip works too. Choose **Check circuit** before you finish to find the next open link.

**Find a contact.** In the tutorial, **Find** or **J** aims at the next gold contact, even on another board. Click it or press **Enter** to choose that end. Use **J** again to preview the other end, then **Enter** to connect. Right-click or press **Esc** to release a loose wire. The guide confirms the cancellation and keeps your connected jumpers in place. When the lantern lights, press **Esc** to leave aiming, then **Enter** to check the circuit.

![A wire preview from R2 to A with the first connection checked and the next pair in gold beneath the breadboard](../assets/first-jumper.png)

The three pairs below the big board show the whole loop. Open **Guide** while wiring. The **Dock light** picture shows the three connections. A green check counts a joined pair, including two legs that already share a strip. The gold arrow suggests the next connection. You can put the lamp first or reverse the resistor. Click a small pin in the picture to zoom to it, even on another board. Your loose wire stays in your hand. Click the actual pin or a free hole on its strip to finish the connection.

A red preview shows that the two contacts need to stay separate. Move the loose end to a gold ring. If you have already made the connection, the picture shows the two ends to check. Choose **Check circuit** and **Remove wire** to keep the rest of your build.

The LED lights up as soon as the circuit works. Choose **Check circuit** to follow the current. On your first finish, the **Spare lantern** moves the parts to a different board and covers their labeled holes. Use one jumper between two empty holes to relight it. **Show strip [H]** outlines the metal strip under your pointer or aiming cursor. Click a plug or use **Undo [Z]** to try a different hole. **Finish tutorial** opens Level 1 once the spare lantern is lit. Press **F1** on your regular board for illustrated controls and separate practice.

In **Light the pier**, the lamp and the 330 Ω resistor need to share one path. If you connect both lamp legs straight to the rails, the picture shows the shortcut. **Check circuit** can find a wire to lift. If the resistor also has its own path between the rails, check again after lifting the first wire.

### Diagnose a circuit

**Which way does the lamp face?** If a lamp is backwards, choose **Explain [H]** and then **Next**. Compare the two rows. The circles show the power supply. The rectangles show the lamp’s own **+** and **−** legs. Watch what changes when the supply switches sides. Tap either row or press **1** or **2** for a clue from your guide.

If the lamp is missing a resistor in its path, **Explain** lets you compare three examples. The switch stays open in the first one. Can you trace a path around the resistor? Try **2** and **3** to see how the same current passes through both parts in either order.

**Watch your guide.** In a practice diagram, a **?** invites you to try another idea. A **!** points out something to check. A **light bulb** means you found something worth remembering. You can keep experimenting without spending stars. **Reduced motion** keeps the expressions and symbols still.

**Which rows meet?** If **Check circuit** marks a short, open **Explain [H]**. When the marker points to a long power row, try the example with the power off. Tap **1**, **2** or **3** to move the gold dot. Which two spots sit on a different strip of metal from the star? Look closely at the blank between groups of holes.

Find the brackets on the long strip. The larger picture below shows those same holes. The metal underneath connects all 25 holes in this row, even across the gaps between groups. Choose **Zoom [Z]** to compare the marked hole with your board.

Choose **Next** to return to your wiring. Where there’s room, **Your row** magnifies the metal under the marked hole. If one wire joins the top + and − rows on Board 1, **Your wire** shows both plugs in the wire’s color. Close the guide and use **Tab** on the big board or **Find** in the side panel to inspect the other end.

If it lands in a column, the guide names the five holes that share one metal strip. For example, **A17 to E17** connect above the center gap. **F17 to J17** connect below it.

**See the same hole up close.** On the last page of a strip explanation, choose **Zoom** or press **Z**. Match the ring on your board to the ring in the diagram. You can do this even when the board is too crowded for the small picture. For an **OPEN** probe, look for its color and sign. Choose **Board** or press **Z** again to return to the same clue. Your wiring, probes, board zoom and stars stay put.

**Follow a wire.** If a short circuit has a marked jumper, look for **Other end** in Zoom. Click it or press **Tab** to see where that same wire lands, even on another board. What else touches that strip? Press **Tab** again to look back at the first hole.

**Is it plugged in?** In the row or column diagram, look for a round dot with a white center. At least one wire ends there. A wire can pass over a square hole without plugging in. A silver tab marks a part pin. If a wire plugs into that pin, you’ll see both symbols together.

**Where does the wire go?** A number in a dark circle is the board at the other end. On the breadboard, click the number to follow that wire. Click the number at the far end to come back.

**Read the pins on your gate.** When **Check** marks a missing input, power connection or enable signal at a gate pin, open **Explain** with **H**. Try the practice switches. On the last page, choose **Zoom** when available. The large pins follow the order on your real chip and show what reaches each one. A **0** is a low signal. A **?** means the value is unknown. If another wire sets **OUT**, trace it before adding power. Press **Z** to return.

In **Optical link**, try **Add 220 Ω** in the lesson. The transmitter’s red LED leaves 3.1 V across the resistors. Adding the second resistor changes its drive from 31 mA to the bench target of 9.69 mA. The beam appears in both cases. On the board, compare the live drive before pressing **Check circuit**. Choose **Move** at either end of a marked wire. **Find** locates the missing resistor while you hold the wire, even on another board. After the first click, use **Find** to locate either side of the last gap.

In **Drawbridge**, choose **Open switch** above **Check circuit**. The little gold arm lifts, the circuit opens and the bridge lamp goes dark. Choose **Check task** to record it. Then choose **Close switch** and check the lit lamp. You can also click the physical slider or press **1**. The button and shortcut still work while you look at another board.

![The Drawbridge lamp is dark. The raised switch contact shows the gap, and Check task is ready.](../assets/drawbridge-switch.png)

**Did the short clear?** After removing a wire, look below the board. A gap between + and − means the short cleared. If a line still joins them, use **Check circuit** again to find another connection. A lamp can still be dark after a short clears. Check its path through the resistor. **Undo** and **Redo** let you compare the results.

**Two button signals** appears in **Explain** after a check finds two powered button outputs sharing a wire or strip. Try the big buttons or their usual number keys. Can you get 5 V on just the left, then just the right? Even when both readings match, one button can change on its own. Keep their outputs apart. **Done** takes you back to the marked spot with your real buttons and wires untouched.

**Switch paused** keeps the current repair in view. If the game marks a wire joining the red and blue rails, choose **Remove wire**. Both completed checks return if that was the only change. If the switch itself joined the rails, open it to break the connection. **Resume** shows the bridge, switch position and number of tasks checked.

In **Drawbridge**, open **Task help** on a working loop. Choose **Open switch** or press **1** and watch the lamp go dark. Press **Enter** to return to the board.

If **Check circuit** finds a path around the Drawbridge switch, choose **Explain** and try the switch in the checked circuit copy. Follow the lit path from **+** to **−**. Press **Esc** to return to your checked board and try a repair.

In the **Twin buoys** lesson, click a switch or press **1** for red and **2** for green. Open both paths and close just one. Watch which buoy lights up and follow its current back to the blue rail. The two switches are for practice. On the board, connect each buoy through its own resistor. The first working branch stays visible while you wire the other one.

### Part sheets and practice

**Inspect the dock.** On the last page of the **Two keys** lesson, choose **Dock inspection [I]**. Change the keys and use **Test** to compare both doors. After fitting a controller, **Verify all four** checks every key setting. Press **V** to switch between **Live doors** and **Test results**. Both views follow your current keys, and the checked results stay available until you fit a different controller or retry. **Esc** returns to the same lesson page.

**Which part am I looking at?** In the **Mini datasheet**, open **Choose a part [F3]**. Match the picture and the letters on your board. If two AND gates look alike, check the output letter. On a lamp, **+** and **−** mark the two legs. Click a card or use the arrows and **Enter**. **Esc** takes you back to the same experiment. Choosing a different part starts its own practice example.

**Does an unpowered button send 0?** Choose **Buttons** in the **Mini datasheet**. Tap a practice button or press its number. Follow the line to **1** at 5 V or **0** at 0 V. Choose **Cut power [P]**. You can still hold or release the button, but **?** means it sends no signal. Turn the power back on to see which signal returns. **Copy board** brings the real settings into practice without changing your wiring.

**Does it matter which side the resistor goes on?** Select a lamp in a logic or memory level’s **Mini datasheet**. Look for its **+** and **−** legs. The practice diagram uses a separate 5 V loop, so the light can be on here while it’s dark on your board. Click the striped resistor or press **R** to move it. Compare the current in milliamps (mA). Click the switch or press **Space** to open a gap. What happens to the reading?

**Which way does the resistor go?** Pick a striped resistor in the **Mini datasheet**. This practice loop has no lamp. Click the resistor or press **R** to swap its ends. Watch the current, then click the red **+** or press **1** to halve the supply from 5 V to 2.5 V. Which change makes the current smaller? Open the switch with **Space** to see what a gap does. Your breadboard stays as you left it.

Open **Current practice** with **Try current [C]** in a Pier lesson with a light. You can also select a lamp or resistor in a Mini datasheet and choose **Current practice [C]**. Aim for the green band first with one resistor and then with two. Tap a numbered value or press **1**, **2** or **3** to swap a wire for a resistor. The meter uses the selected LED's typical voltage drop in a separate 5 V loop. If you remove every resistor, the practice switch opens. Add one before pressing **S** to close the switch.

**H** explains the reading one step at a time. **Tab** changes the lamp when two are available. **R** resets this activity. **Esc** returns to the same lesson or part sheet without changing your build.

**Try a break** in levels 1, 2, 4 and 6 and **Reef lights**. Once you’ve built a complete, protected circuit, press **B** to see what stays lit if a resistor disconnects. Click either copy of a resistor or press its number to open or reconnect it. Press **R** to restore all and **Esc** to return. The preview leaves your wiring and stars alone. In **Twin buoys**, a break should leave one buoy lit. If both go dark, compare your path with the goal. On the big board the free test appears above **Check circuit**. During the repair, **Find** zooms in on the rail while you hold the other end of the wire.

If **Check circuit** finds parallel resistors in **Optical link**, choose **Compare paths [B]**. Open either resistor and watch which drawing keeps its beam. Return to the board to make your repair.

**Split the loop.** If the two buoys share a single loop, choose **Check circuit**. When the middle wire separates two lamp and resistor pairs, the game marks it. Choose **Move** at either end, then **Find** to locate the correct power rail. Connect it to light one buoy. Close the last gap to light the other. If both resistors are together at one end, change the wiring so each branch includes its own resistor.

**Count the gold lights** beside the center LED in **Coral fork** and **Reef lights**. Each marks a path carrying current. In the Reef lights drawing, press **T** to open the 1 kΩ branch. The pearl stays lit with one gold light beside it. Choose **Repair a board** and restore the other path. Press **B** and open the shared 100 Ω resistor to see why both paths go dark.

**Check both uses at Coral Fork.** After you repair the parallel circuit, **Check circuit** opens a test copy. Compare the live current with the targets for the inspection light and the boat signal. Click a branch resistor or use **1** or **2** to disconnect or reconnect it. Each **Test** button keeps a reading that fits its target. Once both readings are logged, choose **Finish level**. **Esc** returns to your saved board and **Map** saves your place in the test.

Open **Tasks** or **Hints** to see the price before you spend a star. Choose **Get a hint** for a clue. The second hint shows one wiring example. On gate puzzles, read the red **+ 5 V** row and blue **− 0 V** row to see which pins share a rail. Each chip’s pins line up vertically.

**Try a gate on the Mini datasheet.** Tap the large switches on the left or press **1** and **2** to change the practice inputs. For NOT, **E** turns the gate on or off. Follow the colored lines to the output. **0** means the gate sends 0 V. **?** means it sends no signal. Compare that result with the real chip on the right. When **Copy inputs [B]** appears, it brings the board’s inputs and enable setting into practice. Your wiring stays put.

**Want a closer look at a gate?** Select it in **Mini datasheet** and open **Gate practice [G]**. Try **1** or **2** to flip an input. Guess the output before you tap another row or use **Up** and **Down**. A dash means you haven't tried that row yet. On a NOT gate, press **E** to compare an output of **0** with **?** when the gate is off. The bottom strip shows the real signals on a mounted gate. Use **Copy [B]** when available to try those inputs in practice. **Esc** brings your practice inputs back to the sheet. Your wiring and saved bits stay put.

**What happens inside?** Hover over a two-input gate in **Gate practice** for a peek. Click the gate or press **X** to keep the switch model open while you change inputs. Match a switch's label to close it. Can you trace a gold path from **1** to the output? If every gold path has a gap, the gate sends **0** through the blue path. That's a real 0 V signal. Press **X** again to return to the symbol.

**Why is the output a ?** If **Check circuit** marks a gate’s missing power or return, press **H** for a free practice copy. Press **1** for power, **2** for the return (or the NOT gate’s low enable signal) and **3** to change the sample inputs. Compare a real **0** with **?**. The practice switches leave your wiring and stored bits alone.

The guide speaks below the board, keeping the lower rails and marked repairs visible. **Pause** or **P** holds a timed hint. Switching windows pauses it too. Choose **Resume** when you’re ready, or use **Back** and **Next** to read at your own pace. The arrow keys work too. Choose **Done** or press **Esc** to return. With reduced motion on, the guide waits for you to advance.

Once the wiring works, **Task help** or **Reading help** explains the next step for free. In **Tasks**, use the left and right arrows to reread a saved tip without closing the checklist. On Drawbridge, **Find switch** brings the switch into view if you zoomed past it or left it on another board. Click the switch itself to open or close it.

![The pier map with a main route and five bonus levels](../assets/signal-island.png)

The tutorial leads into **45 story levels**. Five optional Pier bonus levels and 20 Meter Bay levels bring the total to **70 scored levels**. Your earlier builds and stars stay with their original puzzles. If you reached a later puzzle in an older save, you can return to the new levels for more stars.

| Destination | What you build |
| --- | --- |
| The pier · levels 1–6 | An LED loop, a switched lamp, independent parallel branches and a voltage divider |
| Sandbox · available from the start | Freeform breadboards, the full component library, battery testing and a separate logic board |
| The pier · five bonus levels after level 6 | A series-parallel light, a 1 V divider, a signal mixer, a balanced bridge and an eight-pin voltage follower |
| Logic Grove · levels 7–26 | Start with a button and an LED. Combine gate answers, repair a mooring signal, route calls, and build a half adder and a voting circuit. |
| Clockwork Hall · levels 27–31 | Power a microcontroller, load a program for the exit sign, and decide which stage signals can raise the curtain. |
| Memory Stage · levels 32–40 | Store one bit, make a light toggle, pass a signal between two bits and build the lighthouse finite state machine. |
| Aurora Atoll · levels 41–45 | Spot changes and rising edges, store an SOS and synchronize two launch beacons under storm control. |
| Meter Bay · 20 measurement levels | Use a digital multimeter and an oscilloscope on prewired circuits, from a 5 V supply to a low-pass filter |

Scroll down or drag the scrollbar to explore later levels in each world. The map brings the active or next level into view when you return from a level.

### Campaign routes and scores

**Continue after a win.** Click a destination to go there immediately. To read your score first, press **Space** or click **Enter** while it says **Skip**. Once it says **Select**, **Enter** opens the highlighted choice. Use the arrows or **Tab** to move the gold corners, then select the new choice right away. **Shift+Tab** moves backward. Click the raised keys below the score or use your keyboard. **Reduced motion** shows the score immediately. **Esc** cancels a preview or returns to the map.

**Try again.** Choose **Replay** to revisit the finished setup with its hint cost. Choose **Start over** for a fresh attempt without the hints. The game asks before clearing your setup and keeps your best score. You can also use the arrows to choose a bonus route or **Retry save** if a save fails.

After level 6, take the **Ferry to Logic Grove** on the map or follow the gold trail to the five Pier bonus levels. Finish **Echo station** in the fifth bonus level to head straight to your next story level. Choose **Map** to stay at the pier. The first crossing to Logic Grove, Clockwork Hall, Meter Bay and Aurora Atoll includes a welcome from that world's guide. Choose **Continue** or **Skip** to land early. The game saves your welcomes so later trips use a brief ferry animation. **Reduced motion** shows a still welcome on the first visit and makes return trips immediate. Switch off **Entry animations** to travel instantly.

After level 28, choose **Ferry to Meter Bay** on the victory screen to start measuring. Return to Clockwork Hall to continue with the memory levels. **Up next** points to the next unfinished story level and offers any remaining Pier bonus levels after Aurora launch. Choose a completed level on the map to replay it.

**Read the board.** In Twin buoys, the port buoy uses A1 and K1. The starboard buoy uses A2 and K2. Hover over a lamp, its library card or its live picture to highlight both contacts and the matching ON/OFF display. **?** means an output is undefined. A red **!** flags a short circuit or an unprotected lamp. Choose **Check circuit** to locate the problem. Hover over a gate to see its input names, output and rule. Use the round contacts to wire it.

**Look closer.** Once the parts are placed in a campaign level, rest the pointer on a lamp or resistor. Follow the arrows from **+** to **−** on a glowing LED. A resistor works either way around. The close-up shows socket names when there’s room beside the part. On a busy board it can use the task area above the wires. Move to a pin to return to wiring.

**Watch a connection settle.** Small corners close around a new contact or a part you just placed. Two white marks travel out to the ends of a wire as it snaps in. They show which jumper changed. Choose **Check circuit** to follow the actual signal. **Reduced motion** keeps the result visible and skips the movement.

**Preview a wire.** Click a pin or hole, then hover over the other end. The strip below the board shows both contacts and flags shortcuts across a switch, LED or resistor. Clicking an existing wire's two ends selects it. Choose **Cancel** or press **Esc** to drop a loose wire. **Ctrl+Z** or **Cmd+Z** cancels an unfinished wire or move first. With no preview active it undoes the last edit. Press **Ctrl+Y** to redo, or hold **Shift** with the undo shortcut.

**Check in the layout you chose.** A campaign check keeps Wide or Guide open. Follow the marked contact and address, or choose **Explain** to work through the issue with the guide. In Wide, a mounted meter shows its reading above the board beside the current instruction.

**Move one end.** Select a wire in a level or on the Logic board. Press **Tab** to find each end and see its hole number or rail name. Try pointing at each **Move** button. In the little wire picture, the gold square lifts and the blue ring stays in place. Match those shapes on the board. Click **Move** or press the matching **Left** or **Right** arrow key.

**Picked the other end?** Press **X** or click **Other end**. The square and ring switch places. The two labels stay in the same order. Click a new hole to move the gold end. Your wire keeps its color. **Esc** or a right-click puts the preview away and restores your view. **Undo** reverses a completed move.

**Read a crowded board.** Pause over a gate until its diagram opens. Its live wires stay bright, with gold around a high signal and cyan around a low signal. Move away to see the original colors. When Check circuit flags a wire, the dotted outline stays bright while you look for the contact to fix.

**Correct a supply wire.** If **Check circuit** highlights a **Move** button in green, lift that end. **Aim** or **J** points to a suggested socket when the guide knows which one you need. The dashed path is a preview. Press **Enter** or click the socket to make the connection.

In **Harbor relay**, keep F− attached and move the other end to the blue 0 V rail. In **Echo station**, keep pin 4 attached and move its ground lead to **Z** for −5 V. The old reading stays on the meter while you decide. Switching ends and aiming cost no stars.

![A gold square marks the loose supply end. A blue ring stays on F− and a dashed line leads to 0 V.](../assets/repair-wire.png)

**Reconnect the moon.** In **Night watch**, a green NOT with **0** at OUT is working. A **?** at L means the signal has yet to reach the lamp. If the lamp wire is missing and its resistor and return are connected, choose **Check circuit**, **Start at L**, then **Find OUT**. Click N on the gate to finish the wire. Press **1** to see the moon switch on and off while the gate stays green.

If A feeds both IN and EN, A can turn the whole gate off. Use the green **Move** button to take just the EN wire off A and connect it to blue **−**. The input wire stays on A.

**Resume a wiring check.** On the pier and the logic islands, **Resume** shows the circuit you left, including a fault marked by **Check circuit**. The pictures show which lamps are lit. Look for a single gold light beside the pearl in **Reef lights** if only one branch works. Return to the same end of a wire, even if you used **Find** to follow it to another board. For a missing supply or input, **Start at** picks up the first end. You choose where to connect it. **Esc** cancels the wire and brings the marker back. Press **Esc** again to dismiss it.

**Come back to a failed test.** If you leave the board while the guide is pointing to a wrong logic result, **Resume** shows the tested inputs, the lamp picture for that test and the first wrong bit. The board reopens at the marked pin. Your real buttons and stored bits stay where you left them. If you close the diagnosis with **Esc** before leaving, the marker stays closed.

**Find one jumper.** When the tested contact has just one lead, choose **Select wire** below **Check circuit**. The button names the pin and gives the actual hole, even on a different board. The two **Move** buttons let you choose which end to change. Press **Esc** before placing it to return to the same test.

In **Light the pier**, make your first connection and press **F2** to see the picture below the hint button. The picture follows whichever part you put first. Checkmarks show the links you’ve made. Hover over a second contact to see a possible link in dashes. The lamp stays dark until you close all three gaps.

**Try the goal.** Before wiring **Ferry bell**, **Flag match** or **Curtain call**, press **1**, **2** or **3** to test an input. In **Flag match**, turn the watcher on, then raise both flags. Can you light the signal with both flags down? **R** resets the example. **Enter** takes you back to your circuit.

![The signal lights when both flags are up and the watcher is on.](../assets/flag-match.png)

In the **Lighthouse FSM** goal preview, press **T** once to light West (**L0**). Press **2** to pause, then **T** again. **Held 01** means the lights stayed put. Turn Pause off and tick again to light East (**L1**).

### Aurora Atoll

**Reach Aurora Atoll.** Finish level 40 to unlock the last world. Six Seven starts by asking you to compare a live signal with a stored one. In the free lesson, change the buttons and compare **Now** with **After Tick**. Tick copies the next values at D into the stored values at Q. Experiment here without changing your build or score.

**Follow the saved bit.** In the five Aurora Atoll lessons, the flip-flops below the pictures match the chips on the board. **D0** shows the bit waiting for the next Tick. **Q0** shows the last bit you saved. Press **T** and watch the saved bit travel out of the chip. In Polar orbit and Aurora launch, both chips copy their inputs on the same Tick. Read the left chip first.

**Find the next lamp.** In Polar orbit, look above the big board for **Find L0** or **Find L1**. The little picture shows the lamp’s state after the next Tick. Click the key, or point at it and press **F**, to bring both contacts into view. Click **Tick** to advance the orbit, or press **T** when the forecast shows **[T]**. The forecast moves to the other lamp.

![The big board highlights Find L1 as the next Tick lights the satellite and reaches 11.](../assets/orbit-forecast.png)

**Catch a flash.** Once the wiring works in levels 41–43, the board shows the same two pictures. Change A and look at **Now** before pressing **T**. The comet flashes for either change. The sun only rises when A goes from 0 to 1. In SOS cache, **After Tick** shows whether your call will survive the next press.

**Recover a missed step.** If the checklist says **Restore Q0**, follow the guide and tick once to put the old bit back. Then try the highlighted task. Your earlier checks stay safe. After you earn a Tick check in Aurora Atoll, the **Resume** preview shows your saved buttons, memory and lights.

**Trace a missed tick.** When **Tick [T]** appears, you can test a fully connected circuit even if it produces the wrong result. In **Aurora launch**, use **1** for the launch request and **2** for the storm. Check D1 and D0 in **Mini datasheet** before pressing **T**. If D gives the wrong next value, compare **Stored** and **Goal** at the top of the big board. Choose **Trace last tick [H]** to see the inputs the circuit sampled and which pin to check. Press **H** again once **Explain** appears to open the free walkthrough. The **Tested** readings show the original inputs to memory, even when the new row passes. If the signal skipped a chip, use **Find unused [H]** to locate its output. These free controls leave the new value in memory. You can leave for the map or close the game and resume the trace.

**Compare clock edges.** Open **Testbench** after a missed Tick. The gold arrow points to **Last**, the inputs the clock sampled. **Live** shows what the board holds now. Choose **Trace last tick** to find the faulty signal even after running all cases. Click another failed row to investigate it. The arrow follows your choice and the stored bits stay put.

**Practice a clock step.** A green check confirms what changed on that tick. **Retry step** restores the starting bits for the current example. **Skip step** loads the next example. Use **Exit practice** to return to your board. In Polar orbit, follow the four pairs clockwise around the planet. The highlighted pair shows what is stored now.

**Read both flippers.** In **Polar orbit**, Six Seven raises the left mitten for L1 and the right for L0. Copy the four poses as the satellites cycle through `00 → 01 → 11 → 10 → 00`. On a working board, compare **Now** and **After Tick** before touching the clock. Click a lamp in either picture to find its two pads. Click the planet to find the satellite that will change.

**Bring the ferry home.** In **Aurora launch**, A requests takeoff and B reports a storm. Test the storm first. Turn both buttons on and press **T** to check that the lights reset to `00`. Turn B off for a clear launch. Each Tick advances the pair one step. The weather key above the big board shows **Storm**, **A off** or **Clear** and the current value of E. Click it to zoom in on E at the Nano. The instruction beside it shows which input to change and what the next Tick will do. The lights stay as they were until the next Tick resets them. Keep your checked tasks and follow Six Seven’s directions to reach the next pair.

![The Storm key reads E=0 while the rocket stays lit and the next Tick shows 00.](../assets/launch-forecast.png)

In **Free play**, try a storm when the lights show `01`. With A on and B off, **After Tick** shows `11`. Turn B on and the prediction changes to `00`. The right beacon stays lit until you press **T**.

The Atoll story follows the sky ferry from its first sighting to the ice dock. Look for its reflection at dawn, then its SOS on the radio. After the last launch, the landing lights repeat your four pairs as the ferry touches down. Use **Back** to replay the arrival or **Esc** to go to the map. With reduced motion the ferry is already parked and all four pairs remain visible.

The testbench underlines the individual bits that differ from the target. If the clock pauses, look for the missing D signal. Both memory chips wait for the same tick. Restoring your previous wiring also restores the tasks you checked with it.

**Repair or build.** Open a Pier bonus level and choose **Repair board** or press **R** to troubleshoot a circuit the crew left behind. Choose **Start empty** or press **Enter** to design your own. Both routes accept equivalent wiring and use the same star rules. The **Circuit drawing** stays available as you work. A glowing LED can hide a broken parallel path, so trace each branch by hovering over its holes. You can start a repair on a fresh board. **Ctrl+Z** undoes it in one step.

In a repair, choose **Check circuit** to mark a fault. Use **Find** or **Tab** to visit each contact of the marked jumper. Choose **Move** with the contact’s name to lift that end. **X** switches which end is loose. **Esc** returns to the same diagnosis and view. Red + and blue − labels match the printed power rows. **Remove wire** shows the marked jumper’s color and lifts both ends. **Undo** puts it back. Once the wiring is fixed, open **Tasks** to check for any remaining measurements.

**Check a surprising zero.** In **Balance bridge** and **Echo station**, a direct wire between the two measurement points also gives 0 V. The meter shows the reading, and the checklist stays open. **Resume** labels this reading **Preview only** and returns to the same pair. If an extra jumper changed a circuit you already measured, **Check circuit** can mark the wire to remove. The guide tells you when removing it will recover the readings.

**Read the meter.** In level 5, tap the lower resistor in the lesson to change its value. Watch the meter move from half the supply to two thirds. The larger meter on the breadboard shows the same voltage as the side display. Its bar shows the magnitude up to 5 V. The number shows the sign. **OPEN** means the probes lack a reference, **SHORT** flags a short circuit, and **0.00 V** is a measured zero.

With hand probes in Half tide, Tide sensor, Balance bridge and Echo station, the small station display shows red’s voltage above ground as soon as you touch a pin. The meter waits for both probes to show red minus black. If red reads **OPEN**, use **Clear tips** or **Backspace** and try a powered rail.

**Why does my probe say OPEN?** Both tips need a known voltage for the meter to compare them. If you zoom away from an open tip, press **H** or select **Find red** or **Find black** on the board or in **Tasks [F4]**. This keeps your zoom and releases keyboard Aim. Once you see **Explain [H]**, try the free practice board. Move the gold wire with **1**, **2** or **3**. Can you make the meter read **0.00 V**?

Choose **Next** to return to your real probe. Where there’s room, a close-up shows the metal strip under the tip. The gold ring marks the socket. **OPEN** means the tip’s voltage is unknown. **0.00 V** means the two known voltages match. Practice leaves your wires, tips and readings in place.

**Read the station.** In Half tide, wire M to ground and watch the pointer drop. Undo and try the 5 V rail. Aim for the red mark halfway up the ruler. In Half tide and Tide sensor, each resistor shows the voltage across its ends. **OPEN** means an end is floating. **Bypass** means both ends are wired together. Click either pin name to find it on the board.

**Compare three readings.** If both resistors form a divider in Half tide but M still reads 0 V or 5 V, choose **Check circuit**, then **Explain [H]**. On the second page, tap the three dots or use **1**, **2** and **3**. The red lead moves in the example while the black lead stays at ground. Your wiring stays put. Which point gives half the supply voltage? Use **Next** to find M again. This visit costs no stars.

When Check finds one wire going directly from M to a rail or to an unused strip, choose **Select M wire [S]** to locate it. Both plugs stay seated until you lift one. **Esc** puts a lifted end back and reopens the same checked result.

**Lost the ring while zooming?** If **Check circuit** marked a pin or hole that’s now offscreen, press **H** or tap **Find** on the board or in **Tasks [F4]**. The button names the spot, such as **Find D0**. The ring comes back into view at your current zoom. If you’re using **Aim**, the cursor follows it. Once you see **Explain**, press **H** again for a closer look with your guide. Both steps are free and leave your wires in place.

**Try a different choice.** In a free **Explain [H]** diagram, point to a button to see which part of the picture it controls. You can also point to a clickable part to highlight its button. The white keycap shows the keyboard shortcut. For example, **3** on the single memory chip sets the input to **1**. Press **T** to copy it. Read the guide’s reply, then try another choice. Your own board stays put. With reduced motion on, the reply and picture appear together and stay still.

**Read the flip-flop.** Look at the three numbers on the chip. From left to right they show the input **D**, the bit saved beside the clock symbol, and the output **Q**. In **Blink buoy**, turn on A. Remember D and press **Tick [T]**. The saved bit matches the D you saw just before Tick. The output loops back through a gate, so D can already be different. Hover over Q or use **Aim [W]** to compare **Saved** and **Next**.

**What did the chip save?** If the game pauses **Tick** because a memory input has no signal, open **Explain [H]**. Try a new value on the copy. On the last page choose **Zoom [Z]**. Compare the actual input **D** with the saved bit **Q**. A **?** means there’s no clear 0 or 1 at that pin. Even a connected wire can carry an unknown signal. When two chips share a Tick, the game waits for both inputs before updating either saved bit.

**Follow a practice Tick.** Choose **0** or **1** and watch the blue input pin. The gold pin shows the saved bit. Predict what will happen, then press **Tick [T]**. Read the newest column under the green heading from top to bottom. The arrow shows when the chip copied the input. Two pause bars mean the chip kept its old bit. The chart keeps the last six moves.

**Review a move.** Click any filled column to read your guide’s explanation. The gold arrows point to the input, the clock and the result. The green heading stays on the newest move. **R** starts there and steps back through the chart. **Shift+R** goes forward. Choose an input or press **Tick** to continue from the current practice values.

**Spot the change.** After a failed logic test, open **Explain [H]** and choose **Next**. In **Spot the change**, the top row keeps the failed test. Tap a bit in **Try** or press its number. Gold borders show what you changed. Compare your lamp or memory input with the goal. A check mark means that one output matches for those settings. Purple Q chips let you try other saved bits without ticking the real board. **R** resets the example.

If there’s more than one output, look below **Try**. Each button shows a check or a cross for that row. **1 / 2** means one of the two matches. Tap a button or press **Tab** to compare that output on both rows. **Shift+Tab** goes back. The gold button shows which output you’re looking at. **R** returns to the first mismatch. Even if every output matches in **Try**, your original test and wires stay as you left them.

**Is the rail connected?** If **Check circuit** marks an **OPEN** rail feeding a power pin, choose **Explain [H]**. On the practice board, click a numbered hole or press **1**, **2** or **3** to move the gold wire. Look for two ways to change the lower reading. A printed sign stays the same even when the connection changes. **0 V** means connected to ground here, while **OPEN** means the supply is missing.

**Can a button send a bit?** If **Check circuit** marks the button power pin, choose **Explain [H]**. In the practice picture, toggle the supply with **1** and press or release the button with **2**. Try all four combinations. Which ones give a number, and which give a question mark? The button on your own board stays where you left it.

**Check a lamp.** If **Check circuit** finds a reversed lamp or a path without a resistor, choose **Explain [H]**. Try the two directions with **1** and **2**, or compare the three resistor paths with **1**, **2** and **3**. Can you spot a shortcut around the resistor? The guide leaves the unsafe example switched off.

Choose **Next**. When **Zoom [Z]** appears, use it to see your lamp beside its **+** and **−** legs. Match the letters and hole numbers. A mint outline groups a spare hole with the lamp leg on its metal strip. **Board [Z]** brings the whole view back without moving any wires or spending a star.

**Is it really zero?** If **Check circuit** marks an open input on a powered gate, choose **Explain [H]** and then **Next**. Try **Open**, **Low** and **High** with keys **1**, **2** and **3**. Look at **Output**. A **0** means the gate sends a low signal. A **?** has a clue underneath. If it says **Check O2**, follow O2 back to its source. A wire can be in place while the gate feeding it still needs a signal. Your real wires stay put.

**What if both inputs show ?** Pick **Low** or **High** for the first input. Tap **0** or **1** for the other input, or press **4** to cycle through the choices. Tap **?** to reset that input. These choices only affect the practice copy. Choose **Next** and **Zoom [Z]** to compare it with your board.

**Why is NOT quiet?** When **Check circuit** marks the enable connection on a powered NOT gate, choose **Explain [H]**. On the practice chip, press **1** for EN Low and **2** for EN High. Use **3** to flip the input. The green dot means the gate is enabled. Compare a real 0 V at the output with a disconnected output. Which one can send a bit to the next chip?

**Trace a shared resistor.** In Twin buoys, both lamps can light even if they share the same resistor. If **Check circuit** marks the two lamps sharing both ends, open **Explain [H]**. For a simple split with a common resistor, the guide draws your two paths. Tap either buoy or press **1** or **2**. The gold line traces that route without switching off the other light. Which parts are on both paths?

If both buoys share both resistors, choose **Try a break [B]** after Check. Compare **As built** with **Preview** while opening either resistor with **1** or **2**. **R** reconnects both in the preview. **Esc** returns to the same checked board.

**Find a reading.** Click a reading or point to it and press **F**. The board zooms to the pin or the hole holding that probe, even on another board. The picture always points to the instrument’s own pins. Try the two halves of the bridge for F1 and F2 or the speakers for pins 3 and 6. You can keep a loose wire or a lifted probe in hand. Choose **Fit** to see the whole board again.

**Take a measurement.** Press **M** or choose **Probe holes**. Click one hole for red and another for black. On the big board, read both voltages relative to ground above the circuit. Lifting one tip marks its number in gold. When it lands, a white dash moves toward the minus sign. The meter subtracts black from red. **OPEN** means a tip has no reference. Two points at the same voltage give **0.00 V**.

**Try the hand meter.** While the probes are active, choose **Try [F1]** above the board or press **F1**. This opens a separate practice board. Press **Enter** to place the tips and **S** to swap them. Watch the red and black signs trade places as the reading changes from 5.00 V to −5.00 V.

Choose **Move black** and click a hole below the rails. The display reads **OPEN**. Choose **Move black** again and put it on a different hole along the same blue rail as red. Now both tips have a reference and the reading is **0.00 V**. You can also use **1** through **4** to try the examples in any order. **Esc** returns with your original tips and any unfinished move in place.

![The practice hand meter shows which tip has lost its reference](../assets/hand-probes.png)

**Adjust one tip.** With both probes down on the pier or in Sandbox, click the colored ring at the hole or its **+** or **−** handle to move that tip. The other probe and the last reading stay in place until you choose a new contact. Press **Esc** to cancel. Click a free contact to start a new pair. You can also choose **Move red** or **Move black** from the controls.

**Move one probe.** The meter keeps your last reading until you choose a new contact. In Logic Sandbox, **Last reading** stays above the voltage while the footer names the probe to place. While a tip is lifted, **Swap tips**, **Clear tips** and **Wire** dim. Two gold bars show when **Run**, **Check** or **Finish level** is paused. If you try one, a gold frame points to **Cancel move**. Place the probe or press **Esc**, then try again.

![Pier bonus level 4 shows the lifted black probe, the last reading of 2.50 V and the pause symbol on Check circuit.](../assets/check-paused.png)

A gold outline marks a useful control. **Tab** picks up the suggested tip or starts with red. Press **Tab** again to switch. **Ctrl+Z** cancels the move. With both tips down, **S** swaps them, **Backspace** clears the pair and **M** returns to wiring. To take the requested reading directly on a working board, use **V** in Tide sensor, Balance bridge or Echo station.

In **Tide sensor**, open **Circuit drawing** and choose **Try fault**. A wire puts both ends of one resistor at ground. Only one path carries current, and M rises to 1.67 V. Click that resistor or press **T** to reconnect it. Now click **5 V** on the drawing or press **V** to move black there. M stays 1 V above ground and the meter reads −4 V.

On your board, **Swap tips** reverses the sign. In **Balance bridge** and **Echo station**, either probe order works. Measure across the two indicated points. Two tips on the same strip also read zero and won’t count.

In **Balance bridge**, open **Circuit drawing**. Press **1**, **2**, or **3** to choose the 330 Ω resistor, wire, or gap. Click the middle link to cycle through them. Choose **Add cargo [T]** or click the lower-left resistor to change the load. Black starts on the right tap. With the wire in place, the meter can show 0 V between the taps while current flows through the wire. Choose **Black to 0 V [G]** and try adding or lifting cargo again. Press **V** to return black to the right tap.

After winning **Balance bridge**, choose **Try scale bench [B]** to investigate two copies of your bridge in a freight scale. Switch docks with **1 / 2** and try **Empty [E]** or **Cargo [T]**. Use **R / B** to pick the red or black probe. Click a post or use **Left / Right**, then **Space** to place it. **Enter** saves the reading. You can measure between the taps or measure each tap from **0 V** and compare the two. Check both docks under cargo before selecting a repair. **Esc** takes you back to your original result with its wiring and stars intact.

If your board says **Taps joined**, choose **Check circuit** to locate the shortcut. Practice leaves your board and stars intact.

In **Radio mixer**, open **Circuit drawing** and press **1**, **2** or **3** to compare a flat signal, a missing ground and a working mix. Click a crest or trough on either moving wave to hold both readings. **Up** and **Down** do the same. **V** releases them. The drawing is free and leaves your wiring and readings alone. On the working board, hold the crest first, then the trough. A ring marks the accepted point on the scope. The next instruction stays visible while you hover over the transmitter to compare W and M.

In the **Echo station** drawing, click the amplifier triangle or press **G**. The yellow input stays at 2.50 V while the purple output rises to 3.75 V. Press **G** again to return to the original 1× circuit.

On your board, hover over the W transmitter or its card to see W and M on one voltage scale. Move off W to return to M. Once wired correctly, press **Up** then **Down**, or click the scope labels or gold rings, to record the high and low points in order. **V** returns to the moving wave (the midpoint with reduced motion) and keeps both records. If you’re probing other contacts, choose **Return to meter** first.

**Follow a signal.** Change a button and watch the traces inside each gate on the board. A gold **1** means high, a cyan **0** means low, and **?** means the signal is unknown. An outlined number is an input. The filled number shows the output. The digits update immediately. In **One ticket**, follow the square from XOR along your wire to OR. A solid square carries 1 and a hollow square carries 0. **Reduced motion** keeps the values and paths visible without moving pulses.

**Try a loose lead.** Open the **First signal** lesson. Choose **Hold A** or press **1** to light the berry. Release A to see a connected 0 V. Now press **J** to lift the jumper and watch the lamp reading change to **?**. Both look dark. Only the connected wire carries a known low signal. Hold A and reconnect the jumper to light the lamp again.

**Read the gate.** In **Night watch**, press **E** to enable the four-pin NOT. Press **Z** to see all four terminals up close. Use **Left** and **Right** to compare its two rows. The case stays green while enabled. The moon follows the output, so it shines only when A is low.

![The green NOT gate flips a low input to a high output, lighting the moon. The marker sits over the first row.](../assets/logic-lesson.png)

**Try the lock.** In **Two keys**, click a row or use **Up** and **Down** to move the gold arrow. Press **1** for A or **2** for B. Each 1 closes one switch in the AND gate. When the gold path reaches L, the padlock opens. On the next page, the rows sit side by side. Use **Left** and **Right** to compare them. Practice leaves your wiring and inputs alone.

**Read a gate.** The outlined boxes show the inputs. Look for the output in the filled box on the right. A **?** means the signal is unknown. Point at a round pin or use **Aim [W]** to read it. A button can send a **1** to an input. The power pin needs the **5 V rail**.

**Follow the switches.** Hover over a gate or one of its pins on **Big board**. Read the inputs, gate and output above the wires. Try **Guide [F2]** for a larger view with labels on each switch. Press **F2** again to return.

**Spot the missing input.** In **Two keys**, turn A on and hover over AND before you connect B to P2. If the gate has power, gold reaches the gap. The orange square and **?** mark the missing input. Connect B with its button up. Now P2 reads **0** and the raised switch blocks the path. Turn B on to complete the gold path. A cross at the start of the path means you should check the gate’s supply leads.

**Follow two gates.** In **One ticket**, press **1** and **2** to make a tie. XOR sends 0. Press **3** to let the crew open boarding through OR. In **Quiet water**, press **3** to request a recording. Use **1** and **2** to start either motor. A working controller stops the recorder when either motor runs. The lesson uses the same gates as the board, with numbered buttons and a picture for each input.

**Repair the mooring.** Level 12 starts with one rope tied. Choose **Check**, then change a rope with **1** or **2** and check again. Compare warning output P with N1, the input to the ramp’s NOT gate. A match in one setting only tells you what worked in that test. If Check marks a lead, keep the N1 end seated and choose **Move** for the other end. Try the two checks after the repair. In the lesson, **J** compares a driven input with a floating one on a practice copy.

**Enable NOT.** In **Night watch**, connect **N+** (power) to red **+** and **N−** (enable) to blue **−**. The gate lights green. Send a 0 to **N1** (input) to get a 1 at **N** (output). Try a 1 and watch the output change to 0 while the gate stays green. The trainer has an internal ground reference. In Sandbox you can drive **EN** with a button. A low signal enables the gate. High or disconnected EN leaves the output floating.

**Recover an enable wire.** After **Check circuit**, **Start at N−** helps you begin at an unwired enable pin. If Check finds one jumper to an empty strip, choose **Select N− wire [S]**. Choose the end on the empty strip and move it while the **N−** end stays seated. Press **Esc** to put a lifted end back. When there are several possible paths, use **Explain** and follow the marked connection.

**Trace the moon lamp.** If the gate is green and **L** shows **?**, look at the signal at **N**. A 0 at N is a real signal. When the lamp already has a resistor and a return to ground, **Check circuit** marks the loose pin on the lamp path. Follow the gap back to OUT.

**Follow both flips.** In the **Night watch** and **Harbor relay** lessons, press **1** to change A or **E** to toggle enable. In Harbor relay, **E** affects only the second gate. The boat follows the first flip. The dock light follows the second and matches A. On the board, point at either readout above the boat and dock to trace its wire. Click the readout or press **F** for a close-up of that gate. A green case with **0** is enabled and sending a low signal. A dark case with **?** has no output signal.

**Test requests and messages.** In **Workshop fan**, two requests keep the fan running. In **Radio check**, A and B carry the two message bits and C carries the check bit. Use **1**, **2** and **3** to test the receiver. One changed bit makes an accepted message ask for a resend. Try changing a second bit and compare with the first message. Click a chip reading to see its terminals. If an input reads **?**, look below the buttons for the pin that needs a signal.

**Try the harbor signals.** Use **1** and **2** in the lessons. In **Fog warning**, both shores must report clear skies for the lamp to go out. In **Empty berth**, a boat in either space turns the light off. Both circuits finish with NOT. In **Tide lock**, hold A on and change B. Only B goes through NOT, so high tide can close the lock even with the request still on. Press **E** to disconnect or restore the blue enable lead. Green means enabled, **0** means low, and **?** means a signal is missing. Practice leaves your board alone.

**Trace a wire from a reading.** On the six standard two-gate boards from **Harbor relay** to **Tide lock**, point at an input in the live readings to see what feeds it. A small arrow joins the readings when the chips are wired together. If **Check circuit** marks a missing link with a red **×**, the bits can still look the same. Look for the source above the parts, then click a reading or press **F** to zoom in. You can keep the first end of a jumper in hand while you find the other pin.

**Watch the third switch.** In **Flag match**, A and B raise two pennants. The eye shows whether the watcher is looking. Connect **C+** to red **+** to power the watcher’s button. **C** carries its signal. With C on, try both flags down as well as both up. The **=** lamp lights for either match. In **Sample feeder**, A and B request a sample and **3** changes the tray-full sensor. Compare the readings for OR, NOT and AND while a request stays on. The protected L signal commands the separately powered motor. Click a gate reading for a close-up, or press **E** in the lesson to unplug just the enable lead.

**Release the last request.** In **Workshop fan**, A, B and C request air for different benches. Try C alone, then keep it pressed and add A. The fan should keep running until the last request turns off. L and K are the two contacts of the driver LED. The fan has its own power and responds to the signal at L. The LED shows that signal.

**Look inside a gate.** Finish or cancel your wire, then hold the pointer over the gate body. Its signal wires light up and the side panel shows the current values. The two-input gates also show how the switches work. Once the inputs are connected, press the number keys shown in the panel or click the input buttons. Each switch closes when its input matches the label. Follow the gold path from 1. In **Two keys**, both switches must close before the output lights. Scroll over the chip to zoom in and click **Fit** to see the whole board again.

**Read the Nano.** In **Boot camp** practice, press **Enter** for power and **1** to change A. Follow the moving bit through D2 (I) to the processor and back out through D4 (E). When A sends 0, the beacon goes dark and the Nano stays powered.

**Follow a signal.** On the breadboard, read the number below each letter. The arrows point in at **I** and **J** and out at **E**. In **Greenhouse pump**, try changing B while A stays on. Watch J, E and the pump together. **Stopped** means the driver LED is off with a known signal. **No signal** means the simulator cannot read its input. Hover over a pin or use **Aim [W]** to read its status. Press **D** there to open the Mini datasheet.

**Check the two power pins.** Look just above **V** and **G** on the Nano. A check mark means that pin has the right supply. A **?** means the supply is missing. A red **×** means the wire leads to the wrong source. Trace and remove that connection before adding a wire. If both pins show **!**, use **Check circuit** to find the conflict. An open row has no reading. **0 V** is a real reading.

**Find a pin.** When **Explain [H]** points to a Nano pin, choose **Next**. The gold box shows which row the game enlarged. A button like **I / D2** gives two names for one pin. **I** is the game label and **D2** is the name on the Nano. Tap a ring, its letter or the matching button to see what that pin does. You can also use the number on the button.

On the last page, choose **Zoom [Z]**. Match the ring on your board to the ring on **Nano now**. Read the value below the pin name. **?** means unknown. **0** is a real signal. Zoom shows your current button settings, even if **Check** tried a different combination. Choose **Board [Z]** to return to your board view.

**Explore the Nano pin map.** Select the Nano on the **Mini datasheet** and press **N**. In **Board [B]**, tap a pin or use the left and right arrows to read about its connection. An open switch in the power diagram shows a missing supply path. A red X flags a wrong source. If two signals conflict, the map names them and pauses its readings.

In **Practice [P]**, collect the readings under E. Gold marks the current reading. Green marks each one you found. Press **1** for input I, **2** for the optional block input J, or **V** and **G** for the two power leads. Disconnecting either lead pauses the test signals. A question mark means unknown. Try the large pin cards or their matching pads. Practice leaves your wiring and program alone. **Esc** returns to the same sheet.

**Find a pin.** On the Clockwork Hall boards at levels 27–31, connect 5V (V) to + and GND (G) to −. Point at a reading below the parts to trace its wire. Click it or press **F** to zoom in, even with a wire in hand. **Fit** shows the whole board again. In **Greenhouse pump**, check which button feeds D2 (I) and D3 (J). The LED represents the light-based signal into the separately powered pump driver. The game models its on/off command and water availability.

**Program the exit sign.** In the lesson, press **P** to cycle through Copy, Invert and Always on. Press **1** to try each with A on or off. Your practice choices leave the board unchanged. On the board, **P** opens Program MCU. Compare the two sign pictures in each row, then click a row or use the arrow keys and Enter to load it. If Check circuit says A reaches I, compare the programs before moving any wires. Undo restores the previous program.

**Check the Nano header.** Hover over the mounted Nano or one of its pins and press **D**. You can also pause there and click **Try Nano** below the board. Compare **Practice** with **Board B1** or the page where you put the Nano. Press **1** or tap **I / D2** to change the practice input. When the Nano has a block switch, use **2** or **J / D3**. Watch the signal travel to the Nano and the result leave **E / D4**.

**Next input** cycles through the combinations. **Copy board [B]** appears when the mounted Nano has power and known inputs that differ from practice. It copies those inputs into practice. Your wires and program stay the same. In **Exit sign**, compare the lamp on the board with the target. In **Radio relay**, see how the OR gate can light the lamp even when E is low.

**Compare the two stages.** In **Curtain call**, try Start, Stop and Clear with **1**, **2** and **3**. A stop holds the curtain shut even with a clear stage. In **Radio relay**, C has a separate path to the radio. Set A and B to 1, watch D4 stay at 0, then press **3** to send a rescue call.

**Practice for free.** Open **Lesson** or **Circuit drawing** to watch the whole circuit. In **Mini datasheet**, select a part and try its inputs. Practice leaves your board and score alone.

**Count crates with Strawberry Elephant.** In **Cargo count**, try the left and right cards to learn what each light is worth. In the half adder, **1** toggles A and **2** toggles B. Start with either button. Try both together, then release one. Watch the crates move between Ones and Twos. **Show me** demonstrates a step. **Back** lets you revisit your own choice. On the board, open **Truth table** and hover over a row or use the arrow keys to compare the goal with your lamps. Click the row or press **Enter** to try it.

**Try a logic gate.** Tap each switch in **Practice gate** or press **1** and **2**. Watch the bits travel into the symbol and read the output. Try **E** on a NOT gate. A disabled output shows **?** because it has no signal. An enabled gate can send a real **0**. The gold row follows the **Board** or **Example** settings printed above the target table. With known board inputs, press **B** to copy the signals reaching the gate into practice.

**Try a row [Z].** In a memory level’s **Mini datasheet**, click any target row or press **Z** for the highlighted one. Compare the lights **Now** and **After Tick**. Use **1** or **2** to change a switch if there is one. Press **T** to copy the waiting D bits into Q together. The lights follow the level’s goal, even if your board has a missing wire. Use **Left** and **Right** for a different starting row, **R** to restore the first one you opened, and **Esc** to return. Your actual circuit and your practice chip stay unchanged.

**Try three kinds of memory.** Select a **D flip-flop** in **Mini datasheet** and open **Clock practice [C]**. Pick a chip with the arrow keys. Change an input with **1** or **2**, then press **T** for one rising clock edge. Can you match the four lights with each chip? Watch the last five results. **R** resets just the selected chip. **Esc** returns to the same practice part.

**Predict the next bit.** Press **P** in Clock practice to hide the preview. Choose the inputs, then guess **0 [3]** or **1 [4]**. Press **T** and compare your guess with the bit the chip saved. A guess never changes what the chip stores. Try leaving both J and K on for two ticks. What changes the second time?

**Replay ticks [W].** Click a column or press **Left** or **Right** to review any of your last five ticks. Read down from the inputs to the green up arrow. That’s when the chip reads its inputs and updates Q. Compare the old light, saved light, goal and guess. A check or cross in the history shows whether the saved light matched the goal. **Esc** takes you back without another tick. You can revisit the practice screen while the same datasheet is open. Closing the sheet ends that practice session.

**What if? [C]** Pick a Tick in Replay. Can two different JK settings light the same lamp? Change a switch with **1** or **2**, or click a card under the diagram. Press **Tick copy [T]** to test it. Each try starts from the same old Q. The cards show what you’ve tested so far. **Esc** returns to the recording with your real history, guess and pattern untouched.

Clock practice uses ideal rising-edge flip-flops and built-in status lights. The practice circuit draws on sequential circuits and display exercises in the [ECE 270 lab archive](https://github.com/RobertoBeltran7/ECE270) and the [ECE 270 virtual FPGA board](https://github.com/norandomtechie/ece270-simulator). The slow animation helps you follow a capture. It does not measure chip timing.

### FPGA practice and Signal Yard

**Program a chip with Pip.** Select **FPGA practice [F]** from the story map or Clock practice. In **Signal deck**, flip **A** or **B** and watch the highlighted row. **Now** follows that row. **Tick [T]** copies Now to **Saved** on the clock’s rising edge. Can you get the two lights to disagree?

**Which row did Tick read?** In the first four missions, click the card below **Saved** or press **V** after a Tick. Violet lines mark the A and B values at that moment. The green outline follows your switches now. Even if you load a different rule, the card remembers what happened until you tick again.

In the next three missions, the four lamp settings form a lookup table. Click a **Draft** button or press **1** through **4** to edit a row. **Load [L]** copies the draft into the chip. Flip the switches to visit each pair and **Check row [C]** in any order. Only changed rows need a new check. Pip points out a mismatch and **H** cycles through three clues. Press **Space** or tap the speech bubble to finish a line.

In **Catch the edge**, try catching a pulse and then missing one. Either switch turns **Now** on. Each move adds a column to the graph. Follow the dotted line down at each rising clock edge to see which value **Saved** copies. The graph shows the last six actions in order. Take as long as you like between moves.

**Compare the two pulses.** After you finish the mission, press **V** or click **Compare**. The two drawings keep your first catch and the Tick that missed the pulse, even after those moves scroll away. Follow each dotted line from **Now** to **Saved**. Was the pulse still high when the clock rose? Press **V** again for the live graph. Flipping a switch or pressing **Tick** also brings it back.

After a win you can keep testing the chip or choose **Next [Enter]**. Pip reports the current row while your completion stays recorded. An earlier Tick receipt says **Before Load** after you load a different rule. After the fifth mission, **Replay all** starts the set again. **R** resets this mission and **Esc** returns to your previous screen. Practice stays available during the session and leaves your campaign saves alone. This simplified FPGA models one programmable lookup table and a separate flip-flop. Loading the table leaves the flip-flop alone. The animations show the sequence of events at reading speed.

**Visit Signal Yard.** Open **FPGA practice [F]** and choose **Workshop [W]**. Rest the pointer over a building or sign, or use **Left** and **Right** to move the train. Press **H** to step through Pip’s pictures. Tap the speech bubble or press **Space** to finish a line. Previews leave your work alone. Click a station, press **1–6** or use **Enter** to visit the selected stop. Try the stations in any order.

| Station | What to try |
| --- | --- |
| Swap on Tick | Each chip remembers one bit at **Q**. Follow the crossed wires to the two **D** inputs. Predict the next pair and press **T**. Both chips sample at the same instant, even if you guessed wrong. |
| Route counter | Each row is a ferry stop. Tap the big draft digits or use **1–8** to choose where each stop leads. **L** loads a changed plan and starts a fresh trip from the current stop. **T** reads both digits on the chip together. Visit four different stops and return home on the fourth Tick. Six routes work. |
| Fix the display | Use **Left** and **Right** to choose a draft digit. Tap the bars or press **1–7**. **L** changes the sign without moving the counter. **T** advances the counter and checks the displayed digit. |
| Parcel ferry | Choose serial input **0** or **1**. On **Tick [T]**, D enters Q2 and the earlier bits move one berth toward Q0, all on the same rising edge. Either ferry can go first. Select it with **A** or **B** and **Send [P]** when its code matches the saved bits. A mismatch leaves your parcels in place. **Reset [R]** clears this practice board to `000`. |
| Clock tower | Set **T0 [A]** and **T1 [B]**, then press **Tick [T]**. A 0 keeps a bit and a 1 flips it. Both T flip-flops read the old bits on the same rising edge. Move one mark per Tick for a full lap in either direction. Changing a setting starts a fresh lap from the current number. |
| Firefly grove | Press **J** or **K** to change a switch. Guess what the firefly will do, then press **Tick [T]**. The gold frame marks the next test. Try all four pairs with the light starting off and again with it on. Each pair reveals its rule after both tests. |

**Replay a swap.** After a Tick in **Swap on Tick**, press **V**. Choose **From Q1 [A]** or **From Q0 [B]** to follow one wire. **C** shows both. The wires cross without joining. Step with **Left** and **Right** to see the old bits, the instant both chips read their inputs, and the pair they saved. **Esc** or **V** returns to your next guess without ticking again.

**Test a route.** In **Route counter**, press **V** to try both plans before loading. Two practice ferries start at your current stop. The top one follows the chip and the bottom one follows your draft. Press **T** or **Right** for one Tick, **Left** to review a previous step and **R** to restart both practice trips. **Esc** or **V** returns to your real ferry. Practice leaves your trip and badge unchanged.

**Zoom in on a digit.** In **Fix the display**, press **V**. Choose a number with **Left** or **Right**. Tap a bar to change it in your draft. Press **Esc** to go back. The live sign stays the same until you press **L**.

**Follow one parcel.** After a Tick in **Parcel ferry**, press **V**. Click a parcel or press **Tab** to tag it. Use **Left** and **Right** to follow it through the recorded Ticks. Can you spot your parcel when two carry the same number? Press **C** to show all four paths.

**Predict the next stop.** After a Tick in **Clock tower**, press **V**. If the hand stays put, skips a mark or turns back, you can also click **Last Tick**. The two arrows show which windows held or flipped. **More help [H]** highlights what to check. In Replay, step through **Before → One Tick → Predict next** with **Right**. Pick a number from **0–3**. Try another guess or go back with **Esc**. The clock hand stays where you left it.

**Compare the two starting lights.** Press **V** in **Firefly grove**. Choose a switch pair with **Left** or **Right**. **A** selects a light that started off and **B** selects one that started on. Replay a test you’ve done or flag a blank box to try in the grove. Only a real Tick fills it in.

Pip offers three clues with **H**. **Space** reveals the full line. **R** restarts one station. **Esc** returns to the yard, then to the same Signal Deck exercise. Each station earns one badge in `fpga-workshop.json`. Badges survive a restart and are separate from campaign stars. Unfinished practice stays available for this session.

**Follow the light.** Find **+** and **−** on the lamp’s pins. The marks stay put even if you wire the lamp backwards. Hover over the lamp to see the path below the board. When it lights, current enters at **+** (anode) and leaves at **−** (cathode).

**Why is it dark?** On a campaign logic lamp, **0** means a real low signal. **?** means the lamp can’t read a signal yet. Hover over it for a clue, or open **Guide [F2] → Tasks [F4]** for a closer look. **1** means the lamp is lit. If you see **!**, check for a short or a missing resistor.

**Move the resistor.** Select a lamp in **Mini datasheet**. Press **R** to put the resistor on the other side of the lamp. Watch the current reading, then press **Space** to open the switch. What changed?

**Try a clock edge.** Choose a D flip-flop in **Mini datasheet**. **D** is the incoming bit. **Q** is the bit the chip remembers. Click D or press **1**, press **Tick [T]**, then flip D again. Which number stayed put? Read the last four moves from left to right. Each up arrow shows when Q copied D. Hover over an earlier column to see both numbers at that moment.

**Compare the same chip.** On the left, follow the arrow from D1 to Q1. **Tick [T]** only changes the practice chip. On the right, find Q1 in gold under **Your board**. Compare **Now** with **After Tick** to predict the next real lights. In a lesson, the right side shows **Next practice Tick** instead.

**Try the board’s values.** **Copy [B]** starts a fresh trace when the board’s D or Q differs from practice. **Sample D** means the chip has no input to copy. In **Duet**, the board stores both bits together. A missing D signal pauses both. In **Backbeat**, the board feeds the opposite bit back to D after each Tick, while the practice input stays where you set it.

**Compare practice with your board.** In **Night watch**, hold A on and open **Mini datasheet**. The green NOT on the right sends 0 V. Press **E** to disable the practice gate on the left. Its output changes to **?** while the mounted gate stays green. Choose **Copy to practice** to restore its inputs. You can compare mounted buttons and logic gates this way on every board. A missing input stays marked **?** on the board.

**Check both AND gates.** In **Aurora launch**, select each AND in the parts list. Below the 16 target rows, the board shows which signal reaches each pin. The storm should make E go low at both T1 and P1. If one reads **From A** while the other reads **From E**, follow the wire that bypasses the Nano. The board keeps its real inputs while you experiment on the left.

Use the practice keys at the bottom of the sheet. **1** and **2** change the selected gate’s inputs, **E** controls enable on NOT and **P** toggles the button bank’s power. In **Harbor relay**, select the second NOT to see the signal that actually reaches F1.

When current passes through a resistor, an orange zigzag follows it and a few pixels of heat rise from the part. The resistor converts electrical energy to heat. The same current enters and leaves it. The glow illustrates this process without measuring temperature.

**Follow both lamps.** In **Two beacons**, send A to green L1 and follow the second path through NOT to red L0. A dot joins paths. A gap at a crossing keeps them separate. Press **E** in the lesson to open EN. L0 changes to **?** while L1 still follows A.

**One call, two lamps.** In **Split channel**, press **1** to send a call with A. Press **2** to change which lamp B picks. Now switch A off. The gold path still shows the selected lamp, even with both lights off. Press **G** to see the gates with the same switches. Try **E** to open EN. L0 now reads **?** while L1 can still receive a call.

**Sort parcels.** Choose **Sort parcels** after finishing **Split channel**. The gold route and **B [2]** show the selected bay. Load a parcel with **A [1]** and press **Enter** to send it using the board’s current outputs. If it reaches the wrong bay, you can change the route and try again. Use **Back** to return to the victory screen or **Sort again** to replay the job.

**Count crates.** In **Cargo count**, click a card or use the **Left** and **Right** arrows to flip the twos and ones bits. Press **Enter** to check. In the adder, **1** and **2** change inputs A and B. One crate lights L0 via XOR. A pair lights L1 via AND and clears L0. Read L1 first, so two crates show as `10`.

On all three boards, point at a reading above a lamp to trace its signal. Click the reading or press **F** there to zoom in on the button or chip that actually feeds it. Click the picture to find the lamp. Give each lamp its own resistor. If **Check circuit** reports swapped signals, choose **Try tested inputs [I]** when available to see the failing combination. Swap the leads at the two named contacts.

In **Cargo count**, choose **Select L1 wire [S]** and then **Move L1** with the arrow shown on its button. Point to **Swap L1 and L0** to preview both dashed routes. Choose **Swap [S]** to trade the two gold ends, leaving both blue ends attached. **Undo** puts both wires back. The game offers this action when it can identify the two leads and exchanging them fixes every row. It also works with D1 and D0 and with a resistor before a lamp.

**Try every pair.** In **Crew vote**, use **1**, **2** and **3** in the lesson to raise the birds’ wings. Any two votes pass. Compare the birds with the ballot on your board. If one vote lights it, check the four output readings. Click the reading for a bypassed gate to find that exact chip, even when two gates share one library card.

**Two inputs, one lamp.** In **Choose a route**, the selector C picks which input the lamp copies. Turn on A alone. With C off, the lamp follows A. Press **3** and it follows B. Turn both inputs on and switch C again. The lamp stays on while the gold path changes.

**Look inside.** Hover over the slanted multiplexer symbol to reveal its gates. Move away to close the X-ray, or press **X** to keep it open while you try **1**, **2** and **3**. Follow the mint lines from C. NOT flips C so only one AND passes its input. The gold path goes through OR to the lamp, even when the chosen input is 0. You can also hover over either example in the **Selector key**.

**Inspect the relay.** After checking both routes, choose **Inspect relay**. Use **1**, **2** and **3** to set up an experiment, then **Test** to compare the reference lamp and the relay. The numbers beside **Last test** are the settings that produced those two readings. After a useful test, choose a lead to reconnect and verify all eight settings. **H** shows the selector key if you want it. **Esc** returns to your original selector board. Reopening the game starts a fresh relay test with your saved campaign wiring and observations available.

**Watch the clock.** In the Memory Stage lessons, use **1** for A and **2** for B. Try changing D and watch Q hold its value. Click **Tick** or press **T** to send one pulse. The green arrow marks the rising edge, when the clock goes from 0 to 1. Both flip-flops in a two-bit circuit copy D into Q at the same instant. If you go a step too far, **R** retries the current practice step. **Backspace** returns to the previous one. Your actual build stays put.

**Follow one bit.** On the big board, hover over a **DFF** chip or either pin. Read the strip above the wires from left to right. **From A** tells you where the signal starts. **D** shows the input now. **Q** shows the bit the chip remembers. Try **Backbeat**. After Tick you can see **D0=0**, **Read 1** and **Q0=1** together. The clock read 1 before the NOT gate flipped the input back to 0. The sensor takes a sample as Q makes L rise.

**Compare both chips.** Tick copies D into Q on both chips at once. Look at **Stored** and **Next**. A rising arrow on a chip means 0 changed to 1. A falling arrow means 1 changed to 0. An equals sign means the bit stayed the same. Press **F2** while pointing at the chip to compare **Last Tick** and **Next Tick** in Guide.

**Replay a Tick.** After a board Tick, choose **Replay Tick [V]** below the board or in **Mini datasheet**. Use **1**, **2** and **3** to see what Q held before, what D sent when the clock rose, and what is waiting now. **Enter** steps through the pictures. Click the speech bubble to finish the line. **Esc** returns to the same board or practice chip. Replay never sends a second clock pulse.

Try **Inspection belt** from `00` with A on and B off. The first Tick saves `01`. Follow the loop from Q0 to D1. D1 now reads 1, but Q1 copied the earlier 0. Changing a button updates **Board now** while the first two pictures keep the original signals. The replay lasts until another Tick, a circuit rebuild or a fresh load.

**When the clock pauses.** If any D input shows a question mark, both chips keep their stored bits. When **Check circuit** shows **Tick paused**, it names the open D inputs and shows what Q still holds. Press **Space** to show the result on the board. If a checked memory wire ends on an empty strip, choose **Select D0 wire** or **Select D1 wire [S]**. Pick which end to move, then choose where it goes. Restore the signal and press **T** to sample the inputs. In **Radio scanner**, if the controller needs power, choose **Start at V** and click the top red rail. The clock also pauses while you hold a wire or a part. Choose **Paused** or press **T** to see what’s holding the clock. Your wire and stored bits stay in place. Finish the edit or press **Esc** before the next Tick.

**Find a memory pin.** From **Freeze frame** through **Radio scanner**, click **D0** or **Q0** on the flip-flop card to zoom to that pin. A question mark at D0 means there’s no bit to save yet. Start a wire at the source, click D0 on the card and finish the wire on the board. When the circuit works, compare **Now** and **After Tick** before pressing **T**. In **Blink buoy**, leave A on and watch the pictures swap on each tick.

**Sample a rescue signal in Level 32.** Finish the board checks in **Freeze frame** and choose **Test rescue signal**. Use one Tick slot for both radio runs. After **Test timing**, compare what the two boards saved once their inputs fell back to zero. Click a numbered slot or use **1–6** to try a different edge. Use **Back to board** to see your original wiring. **Map** can pause the timing test, and **Finish level** records a successful run.

**Tune the radio.** In **Radio scanner** at level 36, turn on Scan A and press **T** to change channel. Compare **Now** and **After Tick**, then turn on Listen B and try another Tick. Try listening first on West and then on East. The tuner LED sends a channel choice to a separate radio model. A connected low selects West, a high selects East, and a missing connection leaves the channel unknown.

**Read two bits.** In **Duet**, read the lights from L1 to L0. With A alone you get `01`. B alone gives `10`. The left column of the DFF card shows D1 above Q1 and the right shows D0 above Q0. Click either column to place that chip or find its contacts. With a wire in hand, a close-up of a part on one side of the center gap includes the far end of its five-hole strips.

**Route a parcel.** In **Inspection belt** at level 38, turn on A alone and press **T** to queue a recheck. Turn B on too. Under **Now**, L0 still shows the mark and the exit is still set to **Pass**. Compare **After Tick**, then press **T** to see L1 select **Recheck** while L0 clears. Click either picture of L1 to find its driver on the board. If you sent the mark early, follow **Restore L0** to queue it again.

**Read a ferry pass.** In **Dock tag reader** at level 42, A represents the sensor at the slot. The protected LED at L signals a separately powered reader. Turn on A while Q0 holds 0 and check the **Now** picture. Press **T** to remember that a pass is present. Leave A on and the reader stays idle. If you remove and replace the pass between two Ticks, the chip still remembers the previous pass. Tick while the slot is empty before trying again.

**Count with a carry.** In **Packing counter**, turn A on and press **T** to count a carton. Open **Guide** to see the two LEDs and click the **Carry** reading to find the AND gate. When Q0 is already 1, the next count flips both bits. Turn A off and try a Tick to hold the current count. With A on, the fourth carton seals the batch and returns both bits to `00`.

**Try the lighthouse.** In **Lighthouse FSM**, the goal preview starts with A on. Press **T** to count. Press **2** to turn on B and pause, then press **T** again. The count stays put. Release B and the next tick advances. The two digits beside each count show which beams will be lit. Trying the preview leaves your wiring and stored bits unchanged.

**Follow a signal on your own board.** In guided levels, the mint outline shows which control to try next once the wiring works. In the memory levels, changing a button can change D, the next value. Press **Tick** to copy D into Q, the stored value that drives the lights. At the lighthouse, watch both bits move together from `01` to `10`.

**Solve a milestone.** Every fifth story level is Hard, and every tenth is Super hard. In a Super hard problem, use **Try the goal** to see what each button should do before you build. In Ferry bell, try C to approve a call. PWR supplies A and B. C+ supplies C. Both need red + on board 1. Reopen **Problem** to experiment without changing your work. Use **Add gate** to choose any of six gates and add copies. **Check circuit** finishes a Super hard level when the wiring is safe and every case matches.

**Try two ferry lanterns.** Finish **Ferry bell**, then choose **Try two ferry lanterns** on the result screen. The job opens on a copy of your finished board. Make the dock lantern answer either caller. Light the ferry lantern when a call has permission. Use **Goal [U]** to compare the lights with permission on and off. **Check circuit** tests all eight switch settings. If a switch setting fails, open **Goal** to see that row. Choose **Try on board** to set the switches to the previewed values. To continue a saved attempt from the map, select **Ferry bell** and choose **Lanterns [U]**. If your old save only has a score, replay Ferry bell to save a finished board.

**Compare gates.** Press **G** in a Super hard problem. Read down a column to compare the outputs for that input pair. NOT has one input and its own two cases. Point at a row or use Up and Down to see the next chip’s pins. Choose a row with Enter, a click or its number, then click a free spot on the board. Esc cancels the preview. A new copy joins the library only after you place it.

With **Add gate**, each page holds eight parts cards so the lamp display stays visible. Use the arrows beside **Add gate** to change pages. A close-up or a failed check brings the relevant card into view. When you return to a saved build, the library opens to the page you left.

**Read the amplifier.** In **Pier bonus level 5 → Echo station**, click the power or feedback reading above the speakers to find pin 7, 4 or 6. A red cross at 0 V means pin 4 is grounded. Choose **Check circuit**, keep pin 4 connected and move the ground end of its wire to the −5 V supply marked Z. **Find −5 V** brings an offscreen supply into view. The green triangle on the board follows the signal from pin 3 to pin 6 when the amplifier has both supplies, feedback to pin 2 and an input to follow. Check the load and meter separately.

**Compare amplifier outputs.** In the drawing, trace the yellow 2.50 V input and purple output. The original circuit uses a 1× voltage follower, so both read 2.50 V. Choose **Try 1.5× gain** to see the feedback resistors raise the output to 3.75 V. **Show level circuit** returns to the original drawing. These markers illustrate signal direction. The ideal amplifier inputs draw no current.

**Meet your guides.** Tralalero Tralala leads the island’s pier challenges. Strawberry Elephant teaches logic gates in the berry forest of **Logic Grove**. Ballerina Coppachina introduces controllers and clocked memory in the mechanical theater of **Clockwork Hall**. In **Meter Bay**, Triple T teaches measurement from a neon rooftop workshop. At **Aurora Atoll**, Six Seven shows how to use a changing signal to guide the sky ferry home.

Each new story level starts with a short scene. Press **Space** or click the speech bubble to continue. Use **Backspace** to reread the last line or **Esc** to skip the scene.

The lessons let you try inputs before wiring. **Enter** advances one step and **Backspace** takes you back. **Esc** takes you to the board. On a logic lesson, **D** opens the mini datasheet. Press **Esc** again from the sheet to pick up where you left off in practice. Open **Tools** to revisit **Story**, **Lesson**, **Mini datasheet** or **Circuit drawing** for free.

**Build and explore.** Drag a part from the library or click its card and then the board. Matching parts share a card with the number left. Each placement selects the next copy. Click another card whenever you want to switch parts. The preview names the holes in rows A–J and points out any pins that would share a strip. Green means it fits. Red marks a blocked spot. An orange path around a vertical resistor means both leads share a strip. Move it across the center gap. Two-row chips span the gap. **Place all** arranges the remaining parts for you.

**Find a part.** Press **F** over a mounted part, a labeled pin or a placed campaign card to see its whole case and all its pins. You can also point at a lamp in the live readout and press **F** to find its terminals. If a part is on another board, click its card to go there before moving it. While wiring or using probes, click a placed card to find the part without losing your first contact. Use the same card again to cycle through copies. Choose **Fit** under the board to zoom out.

**Flip a switch.** Click the switch itself to open or close it. Drag its body to move it without changing its state. Click the round pins to wire it.

**Wire the board.** Click two round contacts or exposed holes. Jumpers turn at right angles and use clear lanes beside parts and other wires where space allows. A gap at a crossing shows that the wires pass over one another. Each numbered column connects A–E together and F–J together. The center gap separates those groups. Two pins on the same strip already share a connection, so you can save a jumper by placing them there. Hover to trace the connection.

**Read the power rails.** Only board 1 starts with 5 V and 0 V on its top rails. The labels on the right show the actual connections. **FREE** is an unused rail. **LINK** joins holes and can carry a signal. **OPEN** means a supply is missing. Click a label to wire or probe the last hole in that row. If you miss a hole along a rail, the guide keeps your first wire end in place.

**Link two boards.** Add a board with **+**. Click the 5 V label on B1, switch boards with the arrows, then click the new board’s top + label. Repeat with 0 V and the top − label. Both boards now share power and ground. You can also run individual wires between parts on different boards. The gold number previews the destination before you connect. Click a finished jumper’s number to follow it or Shift-click to select it without changing boards.

**Find a supply.** Start a wire at a loose power pin on a logic board. A gold outline marks a matching powered rail. If the label is out of view, choose **Find 5 V** or **Find 0 V** to bring it into view, then click the label to connect. The board uses a local rail when it already has the right supply.

**Look closer.** Scroll over a contact to zoom, or use the magnifying glasses below the board. Hold the middle mouse button or Space and drag to pan. Choose **Fit** to see the whole board again. You can keep a wire attached at one end while you move the view. If wires overlap, click both ends of the one you want, then choose **Remove wire**. Press **F1** for the illustrated guide in any level or on the Logic board.

**Read a gate.** Hover over any round pin on NOT or a two-input gate. The panel highlights that terminal and shows its signal or supply. If a tall diagram would cover another part, the same signals run across a short strip. On an especially full custom board, press **F2** for the diagram beside your wiring. In **Night watch**, hold A to see **IN 1** become **OUT 0**. The green case means the gate is enabled. A **?** means there is no signal to read. Point at a mounted card in the parts library to check the gate or see which buttons are held. Click the pin to begin a wire.

**Check your circuit.** Choose **Check circuit** or press Enter for a slow replay of your wiring. The trace follows jumpers across boards and uses the current switch settings. Each LED lights as the trace reaches it on a complete path with a series resistor. Press Space to skip playback or Esc to return to wiring. Checks are free. If the circuit has a fault, your guide points to the connection to inspect.

**Read the replay.** A gold dot follows a path. On a gate, gold **1** means high and cyan **0** means low. A **?** means a signal is missing. A dark lamp alone can't tell you which happened. Orange shows a resistor heating as current flows through it. The same amount of current enters and leaves the resistor. An input can sense voltage without drawing current in this game. Reduced motion uses steady highlights.

**Take your time.** Use **Pause** or press **P** during a circuit check or Logic Board run. Use **←** and **→** to step along a wire, look inside a gate or follow a jumper to the next board. Press **P** to resume from that spot. Stepping through a replay keeps the meter reading and stored bits fixed. With reduced motion the complete trace stays still for four seconds. Pause holds it as long as you need, and **Show result** finishes the check.

**Read a gate.** Pause on a chip and look for pink corners. Read the diagram from left to right, from the input numbers through the gate to its output. Click another gate or press **Tab** to compare its pins at the same instant. **Shift + Tab** goes back. You can inspect a gate sending a **0** even when there’s no moving dot. This works with reduced motion too. If a signal is missing or a lamp is unsafe, the warning stays visible.

**Follow along with your guide.** Pause a level check, then click **Guide** or press **F2**. Select a gate and your guide will ask one question about its pins. Follow the colored lines in the big diagram to check your answer. Gold means **1** and blue means **0**. The question costs no stars. Click **Wide** or press **F2** again to see the full board at the same instant. Your chosen view stays open when you return to wiring.

**Find a light.** In Wide, each picture below the board shows the light’s name, pin and board number. **Tracing** means the replay is still following its path. **OFF** means the installed light is dark. **Unknown** means its signal is unclear. **Missing** means the part is still in the library. Go **Back to wiring** and look for its picture in **Parts**.

**Fix a wiring mistake.** A lit LED means current can flow. Check the goal too. For example, two LEDs can light in one loop even when the challenge asks for separate branches. If a wire creates a short or bypasses a part, look for the dotted outline. Use either **Find** button to see that end of the wire. Gold shows which end is in view. You can follow the wire across boards and keep the probes connected. Choose **Remove wire** to lift that jumper, or **Undo** to put it back. This also works on the Logic board when two sources are shorted together.

**Look under the holes.** If **Check circuit** marks a short in a campaign level, press **H** for a free explanation. Your guide will name the two pins that are connected. Press **Enter** to try a practice board with the power off. Click a numbered hole or press **1**, **2** or **3** to move the gold wire. Can you find two ways to keep the ends apart? Press **Enter** again to return to the marker. Mint rings show exposed holes on its strip. Your wires and stars stay put.

**Hold a button.** Click the control below the board or **Shift-click** its face on the board. A gold lock marks a held button. Repeat the gesture to release it. A plain click on the board picks the part up to move it. Press **Esc** to put it back. If the face shows **?**, check the power. In First signal, wire **PWR** to red **+** and watch the held button change to **1**.

**Find the power pin.** A held button with a **?** needs power. Look for the gold corners around **PWR** (or **A+** in the logic Sandbox). Choose **Find PWR [J]**, then press **Enter** to start the wire. Choose **Aim 5 V [J]** to preview the connection. Press **Enter** again to connect or **Esc** to cancel. If the button is wired to the wrong source, follow the repair message first. When a faulty wire is marked, the buttons pause until you fix it. Both meter tips stay in place.

**Find the other NOT.** Start a wire and open **Parts** with **F3**. Use the arrows to highlight **NOT**. In Harbor relay, **Find 2/2 · B2** means the second gate is on board 2. Press **Enter** to zoom to its pins. Check the gold cursor, then press **Enter** again to connect. Open **F3** again to visit another copy. If you use the mouse, click the card to zoom, then click a round pin. The two gold bars mean placement is paused while you hold a wire or probe.

![The first NOT is sending 1. Its Parts button points to the second NOT on board 2 with input F1.](../assets/find-parts.png)

**Find a resistor in Sandbox.** With a probe lifted, select a resistor value in **Parts** to visit a matching resistor. When both probes are down, **F** still finds it. **Enter** picks up a new part for placement or a swap.

![A is held without power. Gold corners mark PWR and a gold line marks the 5 V supply.](../assets/button-power.png)

**Read the keycaps.** In **Two keys**, the little white **2** beside **B 0** is the keyboard shortcut. The **0** is the signal. Press **2** and the reading changes to **B 1**. Press **1** to hold A too and watch the lock open. Yellow pause bars mean the inputs are temporarily unavailable. Finish the current edit or press **Esc** to cancel it. If a wire is marked, repair it first. The number keys choose colors while **Wire** is open.

![Both buttons send 1. The AND gate shows a complete gold path, and the lock is open. The white key beside B is 2.](../assets/input-keycaps.png)

**Follow one input at a time.** In **Two keys**, start with A and B off. Point to the AND gate and press **1**. A green check beside **P1 = 1** confirms the first switch is closed. The gold path still stops at P2. Press **2** to close the second switch and open the lock. Each check describes one switch. The gold path shows whether the signal reaches the output.

![The enlarged AND diagram below the terminals in a 960-pixel-wide game window. P1 is closed and P2 still needs a 1.](../assets/small-display.png)

**Use the keyboard.** Press **W** to aim at sockets. **Tab** jumps to the next pin, the arrows move one hole and **Enter** uses the highlighted contact. Look for the matching key to dip below the board. Press **C** to open Wire. The shortcuts above the board now show how to pick a color. **Esc** closes the palette without changing it.

**Follow the gold arrow.** Open **Tasks** with **F4**. The raised row shows your next step. Click anywhere on it to check the goal, get help with the current task or record a ready result. A mint check and a filled bar under Tasks mark each completed step. Finish a loose wire or part placement first, or press **Esc** to cancel the edit.

On the wide board, the pictures on the task buttons show what to aim for. In Cargo count, look for the single crate first. Either A or B works. In Duet, the two squares show the bits you want to save on Tick. The lamps on the breadboard show what your circuit is doing now. In Radio mixer, tap the gold dot to hold the wave at its highest or lowest point. When a wire or probe needs the space, the checklist fits around it.

**Read the meter in Tasks.** The meter subtracts the black probe's voltage from the red probe's voltage. Try swapping the probes and watch the sign. Two equal voltages give **0.00 V**. **OPEN** means the meter needs a connection. In Radio mixer, follow the gold square for the source **W** and the green dot for the meter **M**. They move together in time. How far does each one travel up and down?

**Try Two keys.** Once the wiring works, hold both keys and record the open lock using **Check task** or the gold arrow in **Tasks**. Release either key and watch the lock close. Record that second result with one key still on. Press **1** for A or **2** for B. On boards with a third input, **3** controls C. For a memory task, press **T** when **Tick [T]** appears.

![Two keys with the open-lock check complete. The gold arrow marks the closed lock with one key on.](../assets/task-arrow.png)

**Test a button combination.** On the large board, open **Tasks [F4]**. Choose **Truth table / live test** or **Testbench** to compare the target with your board. You can also use Tab and Enter. Choose **Run all cases** or press Space to check every combination without changing your settings. A **?** means the signal is missing. A **!** marks an LED path without a series resistor.

**Trace a mismatch.** Hover over a row or use Up and Down. Click or press Enter to try the buttons together. For a wrong signal, follow the orange ring and the outline along the connected wires. If your current row passes but another fails, choose **Try tested inputs** after checking the circuit to reproduce it.

**Try a missing memory input.** If **Check circuit** marks an open D0 or D1, choose **Explain [H]** and **Next**. In the practice copy, D shows the input and Q shows the saved bit. Click **Open**, **0** or **1**. Press **T** to copy the input into memory, then change the input again. What does Q hold? The chart shows your last six moves. A green arrow marks a copy. Your board stays as you left it.

**One clock, two bits.** On a two-bit board, the practice copy starts with both current inputs and both saved bits. Press **1–3** to try Open, 0 or 1 at D1 and **4–6** for D0. Leave one input open and press **T**. The game waits for both inputs. Now give each input a bit and try again. Which saved bits changed?

**Check stored bits.** On clocked boards, tracing a failed row leaves your inputs and memory alone. **Live** marks the current state. **Next** shows where your wiring will take you when you press **Tick**. Use the controls above the table or their number keys to flip the live switches. Press **T** to tick the live board, even when you're looking at a different row.

**Read a clocked table.** Follow the gold arrow to the larger case on the right. Point to a row or use Up and Down to preview it. In the smaller tables, the switch and lamp pictures show that row. Read the bits stored in Q and compare your next bits at D with the goal. The next tick copies your live D values into Q. A pause symbol means the clock is waiting.

**Finish the challenge.** The level goal is the first row of the checklist and gets a check when the wiring meets it. A clock or meter task is checked after the required tick or reading. Once all tasks are checked, use the finish button. A minimum-wire solution goes straight to victory. With extra wires, choose **Keep editing** to try a shorter route or **Finish level** to save your score.

**Edit and score.** Choose a wire swatch before wiring, or select an existing wire to recolor it. Shift-click near an endpoint to select the wire. Right-click a wire to remove it, or a part to return it to inventory. Moving a part leaves its jumpers in their original holes. Three stars require a minimum-wire solution with no hints. Each new hint costs one star, and using extra wires costs half a star once. Wire length and board count do not affect the score. Every completed challenge earns at least one star. Best scores and unlocked levels are saved in `results/signal-island.json`, separately from your planner board.

**Save a wire.** If a working circuit uses extra wires, the finish screen shows the target for your layout. When **Preview a shorter route** appears, press **F** to compare one free change. Press **1** for Now or **2** for After. Watch the old plugs pull back and the new route light up. The arrows switch between affected boards. In **Drawbridge**, the dotted line shows how two holes share a strip. A single wire can skip the stop there. Choose **Use this change** or press **U** to apply it, then check again. It counts as one edit for Undo. **Esc** leaves your wiring untouched.

### Saved circuits

**Resume or replay a build.** The tutorial, main levels and optional Pier bonus levels save circuits in `results/signal-drafts.json`. The map confirms the save below **Resume** and tells you if a loose wire was canceled or a part or probe was returned. Green arrows mark unfinished builds and their world tabs. Click a tab or use **Tab** and **Shift+Tab** to find the most recent edit in that world. Maps you’ve visited turn in place. You can change direction or open the selected level while the page is still turning. The preview counts saved parts and wires. Replay shows the saved lights and score alongside your best, even if your last run earned fewer stars. In Pier bonus levels with a meter, it also shows which readings counted. For example, once you record the crest in **Radio mixer**, press **Down** on the board to hold the trough. Choose **Resume** for an unfinished board or **Replay** for a completed one to recover its parts, jumpers, wire colors, hints and completed checks. Undo history starts fresh when you reopen a saved build. Choose **Start over** in the preview and confirm to clear just that build and its hint costs. Your best score stays saved.

The hand meter keeps the probes where you placed them, even if you only placed red. It measures the circuit again when you return. In a Pier bonus level, **Check circuit** keeps your probe positions while you work on the reading. If **Undo** or loading a build restores the right pair, choose **Log reading** to record it.

**Victory screen.** Your score saves before the stars land. Choose Map, Replay, or the next level immediately. Click the background or press Space or Enter to skip the celebration. Reduced motion shows the result right away. The tutorial awards a checkmark and unlocks level 1. After a paid hint, **Start over** lets you try for three stars from a fresh board.

**Find a challenge in the Star Book.** Click the star counter on any map or press **S**. Each route lists open challenges first, followed by wins with stars left to earn. Click the arrows along the bottom or use **← →** to switch routes and **↑ ↓** to select a challenge. The wheel, **Prev**, **Next** and the Page keys turn pages. **Home** and **End** jump to the first and last level. A gold edge sweeps across the new rows, and you can preview any visible row during the turn. **Reduced motion** switches lists immediately. Each route remembers its page and selection while the book is open.

Click a row or choose **Enter** to preview a level. **Esc** returns to the same row. In a preview with a saved build, **R** opens the gold **Restart** confirmation. You can still cancel without losing any work. Restart clears that attempt and its paid hints. Your best score stays safe.

![The Star Book shows the five Aurora Atoll objectives on page nine, with Aurora launch selected and the Pier bonus tab above the list.](../assets/star-book.png)

**Collect all 210 stars.** Clear the 45 story levels, five Pier bonus levels and 20 Meter Bay levels to earn a silver trophy on the map at the end of each route. Click any route total beside the cup to see the individual scores in the Star Book. Choose **Try for 3 stars** to revisit the first challenge where you have stars left to earn. The trophy turns gold at 210.

**If a save fails**, choose **Retry** on the board or press **Ctrl+S**. You can stay zoomed in with a wire or probe selected. The red warning changes to **Saved** when the write succeeds. You can also retry from the victory screen or the top left of the map. A new unlock works immediately in this session. Keep the game open until the save succeeds to keep your latest work.

The trainer uses ideal sources, a high-impedance meter and a simplified voltage follower. LED brightness indicates a conducting path. Wire **PWR** on the button bank to the top red **+** rail. Pressed buttons then send 5 V, and released buttons return to 0 V. For two-input gates, wire **VCC** to the top red rail and **GND** to the top blue rail. For NOT, wire **P+** to red and **EN** to blue. **Mini datasheet** shows each part’s board labels and lets you try the input and enable controls separately. Controllers run the behavior shown on their datasheets. Use the manufacturer’s pinout for physical hardware.

**Try the gate you’re pointing at.** Point at the chip or one of its pins. Press **D** or choose **Try** below the board. The button names the output so you can tell two copies apart. **Guide** or **F2** moves the diagram beside the board. If a diagram would cover another part’s pins, use **Gate** to open the side view.

![Night watch with the N1 input highlighted, the NOT diagram open and the Try button below the board](../assets/try-gate.png)

In **Night watch**, turn A on. The case stays green and OUT reads 0. Press **D** on the chip, then **E** to disable the practice copy. Its output becomes **?** while your mounted gate still sends 0. Choose **Copy to practice** to match the board again. **Up** and **Down** select another part. **Esc** returns to your wiring.

## Battery Watch

Choose **Battery Watch [W]** from Home. Plan flashes for the west and east beacons, then choose **Run to dawn**. Guide every boat during its arrival window, run all planned flashes, and keep at least one charge for dawn. Click a time or press **1–6** to inspect that beat before editing. Flash Test uses **1–2**. Ferry, Reef and Flash Test save their plans separately. The next time you start the game, go from the campaign map to **Home**, then choose **Battery Watch [W]**. The last chart opens at dusk with its forecast ready. Choose **Clear** to start a new plan.

## Sandbox

The battery workbench opens with the board at full width. **Parts & tools** or **F2** opens the library, project commands and editing tools. Drag straight from a library card to the smaller board, or click a card to bring back the big board and place the part with a second click. A red outline means the space is occupied. Press **Tab** to jump to a free spot or **Esc** to cancel.

**Pick a part.** Press **F2** to open the [parts library](#try-a-circuit). Click the **Part** arrows or use **Up / Down** to move the gold marker. **Left / Right** changes categories and **Page Up / Page Down** turns pages. Click **Pick** or press **Enter** to carry the highlighted part to the full board.

![The gold marker points at the Nano. Below the breadboard, the arrows, gold Pick button, mint Search button and blue Board button control the parts library.](../assets/library-buttons.png)

**Search by value.** Choose **All**, click **Search** or press **Ctrl+F**, then type `330`. Check the first match’s resistance and bands on the right. Use **Results** to browse the matches, then **Pick** to take the part. **Enter** does both in two presses. If nothing matches, **Show all** restores the list. If you were already holding a part or a wire, choose **Resume**, then **Board** to return to it.

**Place it.** The gold centers mark the contacts. Click a hole to place the part there. For a precise fit, tap the **Move** arrows below the board or use the arrow keys. The part stays over those holes while you move the pointer to **Place**. Press **H** to switch between **Hold spot** and **Follow mouse**. **R** rotates, **Page Up / Page Down** changes boards and **Enter** places the part.

![The Nano stays on its chosen holes while the pointer travels to Place. The arrows and Follow mouse key sit below the board.](../assets/hold-spot.png)

**Find open holes.** When **Place** changes to **Blocked**, click the gold **Free spot** button or press **Tab**. **Shift+Tab** steps back. Check that the pin markers turn green, then press **Enter**. **Esc** cancels the move and leaves the original wiring intact.

![A resistor overlaps the Nano. The button reads Blocked, and Free spot is highlighted in gold.](../assets/blocked-spot.png)

**Edit it.** On the big board, **Tab** cycles through the parts you’ve placed. Right-click one or press **E** to open its menu. **M** picks it up to move it. **Esc** puts it back. **R** turns the selected part and **P** opens the pins on supported chips and controllers. Cut and Delete are red. **Ctrl+Z** undoes the last edit.

**Copy a group.** Drag from an empty hole to draw a box around the parts. Press **Ctrl+C** to copy or **Ctrl+X** to cut. The strip beside **Paste** shows the copied parts and the number of wires between their pins. Click **Paste** or press **Ctrl+V**. The group keeps its spacing, orientation and wire colors. It goes on unused strips, moving to a new board if needed. The view widens to show the whole group. **Ctrl+Z** restores the previous circuit and view. **Ctrl+Y** brings the copy back.

![Gold arrows mark the copied LEDs below the center gap. The two upper LEDs still have power. The copies have their two internal jumpers but no connection to the power rails.](../assets/branch-copy.png)

**Compare two paths.** Place a red and a green LED on separate strips. Select the red LED, press **E** and choose **Wire in series**. The preview shows one path through both LEDs. Switch to **Parallel** to put them across the same two connections. Green dashes show new wires and red dashes show which leads would be removed. Press **Enter** to connect or **Esc** to leave the circuit as it was.

![Two LEDs with separate dashed jumper paths and exposed terminals in the parallel wiring preview](../assets/parallel-preview.png)

**Keep the right target.** With three LEDs on the board, press **Tab** or choose **Next** to hold P3. You can move across P2 on the way to **Connect P3** without changing the target. **H** switches between holding the part and following the pointer. Clicking a part directly connects to that part. If the button reads **Blocked**, try another part or switch paths.

![The dashed parallel jumpers reach P3. P2 is still lit and Connect P3 names the held target.](../assets/held-branch.png)

**Preview a replacement.** Select a part, press **E** and choose **Replace**. Browse with the arrows or use **Search**. The gold **Preview** button with the eye opens a full-size view. If you’re looking at the installed part, the button says **Keep**.

![The green LED is highlighted. The gold Preview button has a pixel eye. The joined plugs below the arrows show that the old LED is still wired.](../assets/swap-buttons.png)

**Check the wires.** In **Before**, red dashes mark the wires that would come off. Press **A** to see **After**. The little plugs separate if a wire would be lost. **Tab** lets you compare another part. **Esc** cancels. Choose **Swap** or press **Enter** on this screen to install the part. **Ctrl+Z** restores the original part, wires and colors.

**Keep your draft.** In **Edit load**, open **Fill from catalog** and choose a part with different pins. Give it a name and set the current. **Review change** shows the actual wiring before anything comes off. Press **A** to compare views. **Esc** takes you back to your values. To install the new part, choose **Apply change** or press **Right**, then **Enter**.

![The Pico’s red LED is still connected. The two dashed leads would come off if you chose Swap.](../assets/replace-preview.png)

**Wire** opens the color palette. With a jumper selected it becomes **Recolor**. Closing a menu leaves the first end of a loose wire in place. **Battery** or **B** opens the pack and power controls. Click a choice as soon as it appears, or use **Up / Down** and **Enter** while the drawer opens. **Esc** closes the menu. While placing a part, the lower controls change to **Cancel**, **Rotate**, **Free spot** and **Place**.

**Try a value.** Press **B** and choose **Battery setup**. Open **Battery preset** and type **1578**. Select the 500 mAh pack and try **75** for efficiency. The battery fills to 75% and the usable energy changes to 1.388 Wh. Use **Tab** or **Shift+Tab** to move between controls. **Ctrl+Enter** applies the draft to the board. **Esc** backs out one screen. Press **Ctrl+Z** on the board to undo an edit.

**Create a load.** In **Parts & tools**, choose **Custom**. Open the preset list to browse with **Page Up / Page Down** or type a part name or value. The new names appear as the page turns. Enter 12 mA active, 1 mA asleep and 25% active to see an average of 3.75 mA. Save to place the part on unused strips. A gold arrow marks its position. The camera keeps the pins in view, even if you were zoomed in. Press **M** to move it or **Ctrl+Z** to restore the previous board and view. Canceling leaves the board and Undo history unchanged.

**Read the bands.** Select a resistor, press **E** and choose **Edit load**. Try the **4.7 kΩ** button. The preview shows five color bands and the current if 1 V were applied across the part. The actual circuit voltage depends on your wiring.

![The 4.7 kΩ button previews yellow, violet, black, brown and brown bands](../assets/resistor-preview.png)

Choose **Sandbox** from Home or the Campaign map. Use **< Home** or **< Map** to return to the same screen. If you came from a map, your level stays selected. Place multiple copies of any catalog component or add a **Custom** load. You can build across multiple breadboards, choose a battery, and run a runtime test without clearing any campaign levels. **Save board** or **Ctrl+S** writes your project to `results/breadboard.json` and Sandbox opens it on your next visit.

**Return to Home or the map.** If you have unsaved edits, use **Save & leave** to keep this board. **Cancel** returns to editing. **Discard edits** leaves the last save intact. If the save fails, the game keeps your changes open and offers **Retry save**.

**Closing with unsaved changes.** The game lists each project that needs saving. Use the arrow keys or **Tab** to choose an action, then press **Enter**. **Keep editing** or **Esc** returns to your work. **Quit without saving** discards outstanding changes. If **Save and quit** saves only some projects, the others are marked **Failed**. **Retry and quit** tries only the remaining saves.

### Logic board

Press **L** or choose **Logic board** on Home or any world map. You can also choose **Logic** on the battery Sandbox toolbar or press **L**. All three open the same build, which autosaves in `results/sandbox.json`. The back button returns you to the screen you came from. Open **Try a circuit** for examples or **Readings** for meter details. **Tools** includes **Recent**, **Examples** and **New build**. Choose **Parts** to pick a component directly, or **Guide** to keep the library open beside the board. **F2** switches between the two board sizes.

Wide stays open when **Run circuit** finds a problem. Use the marked contact and the repair controls in place, or press **F2** for the illustrated sidebar. Press **F1** to look up a control.

On return to the battery Sandbox, **Logic saved** confirms a changed Logic build. **Logic unsaved** stays on the toolbar while the draft needs saving. Open it and choose **Retry**. **Ctrl+S** in the battery Sandbox saves the battery circuit.

When leaving an edited battery board, choose **Save & leave** to keep the new design or **Discard edits** to reopen the last save next time. **Cancel** returns to the current edits. If the write fails, the board stays open with **Retry save**. A successful departure reveals Home or the map with a short pixel wipe. A quick repeat of the confirmation lets the wipe finish, and a click on another destination works immediately. **Reduced motion** opens the destination immediately. The map’s **Logic unsaved** notice can retry a separate Logic draft.

**Preview a part.** Point to a card or browse **Parts** with the arrow keys. Look for the square **+ A** and **− K** signs on the LED examples. Compare the red and green diagrams to see where the resistor can go. For a gate, read each group from left to right. The digits before the arrow are the inputs and the colored square gives the output. The examples assume the gate has power. They leave your build and probes alone.

**Find a missing pin.** Place a gate in Guide view and move off the cards. A gold **?** shows one pin to check. The picture turns with the part. Match the address to your board. **B1 / D14** means board 1, row D, column 14. On a NOT gate, **EN** turns the gate on when it gets 0. **IN** is the bit to flip.

**Check before adding power.** Two sources can end up on one strip when a button or gate turns on. An LED can also light without a resistor to protect it. If either could happen, the board shows a warning and leaves the gold rail target off. Follow the wire from the named output or LED. You can still place or move a wire yourself.

**Follow your own signal.** In Guide view, wire a gate and move the pointer off the cards. The **LIVE** diagram shows which button, rail or other gate feeds each input. Follow the two lines to the result. If your board has several gates, put the red probe on the output you want and black on ground. Try changing just one input. Does the output change too?

On a NOT gate, **EN = 0** lets the gate flip the input. **EN = 1** switches the output driver **OFF**. The gap in the diagram means the gate has stopped setting the voltage. The meter shows **FLOAT** if nothing else sets it. A resistor connected to a supply rail can still hold that point at a fixed voltage.

**Compare two rows.** In **Try NOT**, press **T** for the truth table. Use **Up** and **Down** to move the gold frame. Follow the connection from EN through NOT to the output. The diagram reads the named output **to ground**. The meter column always compares **red minus black**. Try swapping the probes on the board and opening the table again. Which reading changes?

**Explore a part.** Open **Datasheets** in the Parts library, right-click a library card, or point at a placed part and press **D** to see its exact pin labels. Each page has a separate working example. Toggle the switch to break the current path, compare LED colors and resistor values, or choose a truth table row to try a gate. Gold marks current or a high signal. Low signals stay still at 0 V. Press **Esc** to return to your build with your wires and probes in place.

**Experiment with a copy.** When the gate has a known supply and input values, the example copies those inputs from your board. Otherwise it starts with sample values. Press **1** or **2** to flip an input, **E** to toggle a NOT gate’s enable, or **C** to restore the copied inputs when available. **Left** and **Right** try different truth table rows. **Up** and **Down** select a part. Try **AND** with one input high, then turn the other one on and watch the signal reach the LED.

![A Sandbox NOT gate with IN set low in practice, the LED lit and Copy inputs ready to restore the original high input](../assets/gate-practice.png)

**Keep a circuit to try again.** Choose **Recent** and **Save a copy** before experimenting. Sandbox also saves a copy before opening an example, starting a new build or switching to a different circuit. In **Recent**, compare the button positions, switch and meter on each preview. Click a thumbnail or use **Up** and **Down** to move the gold frame. Select **Open** or press **Enter** to load the highlighted copy. **Resume** returns to your current board. Copies keep every board, wire color, switch, button state and placed probe. If the same build is already open, choose **Recall probes** to measure at the saved holes. The six most recent distinct circuits live in `results/sandbox-recent.json`. Older copies roll off as new ones take their place. **Undo** and **Redo** work within the current session.

![Three saved NOT gate readings with the same probes. The gold selection marks the enabled gate with a low output.](../assets/saved-signals.png)

**From the large Logic board**, open **Tools** or press **B** for Recent builds, **E** for Examples or **T** for the truth table when inputs are present. The board stays the same size behind these panels. Use **Up / Down** and **Enter** to try a row, or **Esc** to return. In Recent, **S** saves a copy and **Left / Right** changes pages. Return to the board before using **S** to swap probes.

**Reopen a reading.** With both probes in place, save a copy. Change a button and save again. The previews show the saved voltages and probe holes. On a single gate they also show the input and output bits. In **NOT with enable**, compare a green gate sending **0.00 V** with the dark gate marked **FLOAT**. Open either copy to repeat that reading.

On a blank board, click **Try NOT** or press **N**. The probes read 5 V at the output. Press **1** to set input A high. The output falls to 0 V and the green case still means enabled. Press **2** to set B high and disable the gate. **FLOAT** means the output has been disconnected. Undo brings back an empty board immediately after loading the starter.

On a blank board, **Try voltage divider** opens a working circuit with the probes already reading 2.50 V. Drop a 680 Ω resistor on R1 to see the midpoint fall to 1.63 V. Try 220 Ω to raise it to 3.00 V. The probes stay put when you swap parts and undo or redo the change.

For a first lamp, place one LED and click **Choose 330 Ω** to pick up a resistor. Click an open spot on the board. Follow the little circuit under the parts list, with the resistor on either side of the LED. If you wired the LED straight across the rails, **Run circuit** marks a wire you can remove. Once the lamp lights, **Probe LED** and **Probe resistor** show how the two voltage drops add up to 5 V. Press **S** to swap the tips and see the sign change.

**Can the divider light an LED?** With both 330 Ω resistors in place, add a blue LED. Wire A1 to T1 and K1 to the top minus rail. Run the circuit. Current still flows through both resistors, but the 2.50 V midpoint is below the blue LED’s 3.20 V threshold. Probe A1 and K1, then drop a red LED onto the blue one. It lights and draws current, pulling the midpoint down to about 1.90 V.

**Try two LEDs in series.** Start with the same two resistors. Add a red LED and a green one. Wire T1 to A1, K1 to A2, and K2 to the top minus rail. Choose **Run circuit**, then **Probe A1 to K2** to compare the available 2.50 V with the 3.90 V the LEDs need together. The middle junction has no fixed voltage while both LEDs are off. Swap R1 for 220 Ω and R2 for 1 kΩ to light both LEDs without moving a wire.

Drag parts onto the board, add another board with **+**, and click two contacts to wire them. On board 1 you can click the round red and blue supply terminals directly. Other boards have independent rails. Hover over a pin or jumper to see its voltage relative to ground and trace connected pins in green. At a crossing, click the center of a hole to start wiring, or Shift-click the jumper to recolor it.

**Try the Guide [F2].** Pick a resistor, point at the holes and press **R** to turn it upright. Watch the picture beside the shark as you move it down the board. One gold strip joins both ends, so the resistor has no effect. Across the middle gap, two separate strips let you wire through the resistor. A check means the part fits. An X marks an occupied spot. Two gold arrows show where you can swap a part and keep its wires.

**Where does this wire go?** Start a wire on a power pin. Follow the dotted line beside the shark to a row with the right voltage. The little card under the parts shows the board and hole you started on. Point at another row to compare it. The printed + or − can be misleading on extra boards, so check the voltage too. When **Aim 5 V** appears for a button, press **J** to aim and **Enter** to connect. **Esc** cancels the loose wire. On a NOT gate, EN takes a signal. A 0 enables it and a 1 switches it off.

Wire each button’s power terminal (**A+**, **B+**, and so on) to the top red rail on board 1. The corresponding letter is its signal output. Shift-click the button face, click a control under **Live inputs**, or press the number shown beside or below it to hold or release it. The keys follow the controls from left to right, even after you replace a button. You can keep both meter probes in place and watch the voltage change as you try each input.

**Can a 0 light a lamp?** In **Guide** view, connect button A through a resistor and LED to the blue rail. Watch the little circuit under the parts list as you change A. Now try the other direction, from the red rail through the LED and resistor to A. Keep the LED’s A pin toward the higher voltage. At 0 the button gives current a path back. At 1 both ends sit at 5 V and the lamp goes dark. A switch in the path lets you break the loop without changing the button. For several lamps, the Guide shows their states and how many are lit.

Press **M** or choose **Probe V** to compare two points. Click red **(+)** first, then black **(−)**. In Guide view (**F2**), match the signs on the board to the two cards. Each card shows a hole, what shares its strip and its voltage relative to ground. Follow the arrow to see **red minus black**. The meter uses the full voltages before rounding. **Tips rounded** explains why subtracting the printed digits can give a slightly different answer.

Try keeping black on the top minus rail and choosing **Move red** to compare voltages across the board. A reading of **0.00 V** means the tips are at the same voltage to the precision shown. **FLOAT** means a tip has no fixed voltage. **Move black** changes the reference. **Tab** picks up the suggested tip and **S** swaps a parked pair. Right-click the board to cancel a move or clear the pair. Press **Esc** to cancel a move or return to wiring.

**Measure again.** In Sandbox, press **M** to return to wiring. After your edit, open **Readings**, then choose **Measure again**, or press **V**. The meter returns to the same two holes in the same order and reads the new voltage. Choose **Probe voltage** to start a new pair. Moving a part leaves the saved positions unchanged. **Clear tips** forgets the pair. Opening a different build clears this shortcut. To save a pair with a build in **Recent**, leave the probes attached.

**Repair a gate supply.** If **Run circuit** marks a wrong supply wire, choose the green **Move** button to keep the part end in place. Click the gold rail label, using **Find 0 V** or **Find 5 V** if needed. **Esc** returns to the marked wire. For a NOT gate you can also connect **EN** to a button. The case glows green when that button sends 0.

**Let another gate control EN.** Try two buttons, an OR gate and a NOT gate. Power both buttons and both gates. Connect A to X1 and X2, B to Y1, and the OR output O1 to the NOT enable O2−. Leave EN off the blue rail for this experiment. With both buttons on, O1 sends 1 and NOT turns off. Press **T** and choose the row marked **Enable**. Both buttons go low, O1 sends 0 and NOT lights green. If a single button can enable NOT, a gold outline shows which one to try.

**Swap a part.** Select a different resistor, LED or two-input gate from the library. Drop it onto a gold outline to keep the existing pins and wires. Drop on free holes instead to add another part.

**Run circuit** replays the current inputs and points out wiring faults. A successful run keeps your probes in place. If an LED branch is unfinished, the shark points to the loose leg or resistor pin, even when another LED already lights up. It also checks other button combinations for an LED path missing a resistor, even when the LED is off. With the switch open, it checks whether closing it would short the rails or bypass a resistor. Your inputs stay as you set them. **Examples** loads one of six working circuits. **Undo** restores the previous build during the session.

- **Lamp and switch** lets you test continuity. With the switch closed, place red on S2 and black on the blue 0 V rail. The meter reads 5.00 V. Choose **Open** to see the red tip float. Choose **Close** to read 5.00 V again. Press **1** to flip the switch when there are no logic buttons. If you add a logic button, **1** controls that input and you can still click the slider.
- **Two-button AND** shows both button supplies wired to the red rail at **A+** and **B+**. Turn on both buttons under **Live inputs** to light the LED.
- **Voltage divider** uses two equal resistors. Choose **Probe V**, then click T1 and the top minus rail to read 2.50 V. Swap the probes to read −2.50 V.
- **Balanced bridge** connects two dividers through a fifth resistor. Probe R5 and T5 to see 0 V. Swap the resistor at R1 for 220 Ω and run again. Try 680 Ω to reverse the current through the bridge.
- **Half adder** counts how many buttons are on. XOR lights the red LED for one. AND lights the green LED for two. Read green then red as two binary digits, just like the lights in **Cargo count**.
- **NOT with enable** uses A for the input and B for enable. With B at 0 the gate glows green. Measure from O1 to the blue − rail. Press **1** for A to change the reading from 5 V to 0 V. The gate stays green. Press **2** for B to turn it off. The meter shows **FLOAT** because the gate has stopped driving the output. Press **T** to compare the four readings. Choose the row with IN at 1 and EN at 0 to get a green gate with a 0 V output.

Place a button or switch, then press **T** or choose **Truth table** under **Live inputs**. It opens on the live row. Each row shows the gates, LEDs and the voltage you would read with both probes in place. For **SW**, 0 is open and 1 is closed. Use **Up** or **Down** to compare rows and **Page Up / Page Down** to turn through a longer table. Use **Left** or **Right** to see more output pins. The new rows and pins appear as the gold edge moves. **Enter** or a click tries that row. **Esc** closes the table without making changes. **Undo** reverses a chosen row in one step.

The table blocks a row that would create a short. If every row has a short from the same wire, choose **Remove wire** below the board. The probes stay on their contacts and the meter takes a new reading.

The 5 V trainer marks LED branch estimates with ≈. It models each conducting LED with its catalog forward drop and 1 Ω of internal resistance. It leaves readings unavailable on floating or unresolved branches. A build supports one switch, four input buttons, and up to 35 each of LEDs, resistors and logic gates.

If the Logic board cannot open a saved build, it keeps the original file untouched until your first edit. It then copies the original to a separate `sandbox-*.bak` file before saving the new build. If the backup fails, the original stays in place and the Logic board shows **Unsaved**.

## Meter Bay

**Big board** or **F2** enlarges the board for precise probe placement. The current task, supply, probe controls and reading stay visible. The small LCD shows the same value and units as the notebook. Open **Level help** with **F4**. Click **Field guide** as soon as the button appears. The menu shows the hint price before you can spend a star. Use **Tab** or the arrows to select a button and **Enter** to use it. Choose **Resume** or press **Esc** to return to the same socket. After **Log reading**, your guide explains the result below the board with the probes still in place. Choose **Meter**, **Scope** or the reading itself to bring the full instrument back. You can switch views with one tip still selected. The scope shortcuts bring the waveform back into view.

When you change modes, the dial turns toward the selected setting. Small corners show where each probe lands. If a tip misses, the bench notes explain what to try next. Enable **Reduced motion** in settings for steady indicators.

**Aim a probe.** Choose **Aim red** or press **W**. Use the arrows to move between exposed holes. **Tab** and **Shift+Tab** jump between labeled pads. Teal circles show connected holes. Amber squares mark an unused strip. A brief glint follows the strip from the selected hole. Press **Enter** to place each tip. Once both tips are down, **Enter** logs the reading and the scope gets its arrow keys back.

**Check the socket.** On the big board, aiming with **W** opens a 3× close-up. Green means the socket connects to the listed test points. Amber marks a strip that reaches none of them. A red cross warns that the other probe is already there. Press **Z** to hide or show the close-up. You can also click the enlargement to hide it without moving a probe.

![In Meter Bay level 3, a close-up shows that the free socket at E16 connects to test point B.](../assets/probe-close-up.png)

**Try Halfway, Level 3.** Point to B and press **W**. Move down three holes to E16. Try one step left to see an unused strip, then step right and press **Enter**. Press **Shift+Tab** to select C and **Enter** to place black. E16 shares a strip with B and C is wired to the top minus rail, so the meter shows **2.50 V**. Press **W** to try another position and **Esc** to keep your original reading.

**Move one probe.** With both tips down, press **Tab** to select a tip. Point at a contact to see where it would land. Mint corners show a possible placement. A red mark warns that the other tip is there. The reading stays live until you click. **Esc** keeps both contacts in place. The selected tip stays in your hand when you check a hint, open the field guide or pause with **F10**.

![Back from Level help, the black probe is on C and the meter still reads 2.50 V.](../assets/hint-return-probes.png)

Choose **Campaign → Meter Bay**. The first level is open from the start. Triple T introduces one measurement at a time, then asks you to interpret your readings. The circuits arrive wired so you can focus on the instruments.

**Try the first reading.** In **Bench notes**, click **+** for red and **−** for black, or press those keys. Check for **5.00 V** and choose **Log reading**. Press **F1** on the bench for the free guide. On the map, **R** follows the named return button to your saved work or the next level.

**Preview a pad.** Point at a button in **Bench notes** to see the socket and its connected holes. Click to place the tip. A gold marker matches the suggested pad in a guided step or hint. In **The fork**, point at **F** to see how it connects to **C** and the minus rail. This preview leaves both tips in place.

![Pointing at F in Meter Bay level 9 lights up the connected strip on the right side of The fork.](../assets/meter-pads.png)

**Practice with Triple T.** Open **Field guide** with **F1**. Hover over an instrument or use **← →** or **Tab** to see a worked example and three steps. Compare the position of the probes for **V** and **mA**. The strip below shows where your own probes are, even if you were moving one.

Click an instrument or press **Enter** to try it on a separate board. Use **Pause** to study a step or **Back** to replay it. On the last page, try the mint buttons at the top. **End demo** takes you back to the guide. Choose **Back to bench** or press **F1** to return to the same tips, readings and stars.

| Demo | What to try |
| --- | --- |
| V | Press **S** to swap the two probes and watch the reading change sign. |
| Ω | Press **B** to move black from an unused strip to B. Watch **OL** become **1.00 kΩ**. |
| mA | Press **P**, **S**, then **P**. The supply turns off, the tips swap and the supply comes back on. Check the arrow between the sockets. |
| Scope | Click a ring on the frozen wave or press **↑** and **↓** to read its high and low voltages. |

| On the bench | Keys |
| --- | --- |
| Aim at a spare hole | **W** to start, arrows to move, **Tab** or **Shift+Tab** to jump, **Enter** to place and **Esc** to cancel. |
| Place a tip on a labeled contact | **A–F**, **+** or **−**. Use **Tab** to change which tip moves and **Esc** to cancel a move. |
| Swap or remove tips | **S** swaps the pair. **Backspace** clears both. |
| Set up the meter | **P** switches power. **1**, **2** and **3** choose V, Ω and mA. **L** changes the link in current measurement levels. |
| Study a wave | **4** switches between scope and meter. **G** changes the generator when available. **← →** adjust the time scale and **Space** freezes or resumes the trace. |
| Read the high and low points | Freeze a clear cycle and point at either ring or press **↑** for high and **↓** for low. Subtract the low voltage from the high voltage to find the peak-to-peak voltage. |

**Change a setting.** The two gold bars mean a control is paused. If you’re moving a probe, press **Esc** to leave both tips in their original holes. If the trace is frozen, press **Space** to resume. The small light below the time scale moves between six positions. The number above it tells you how many milliseconds each square represents.

**Try Count cycles.** Place red on **A** and black on **−**. Press **4** for the scope. You can see only half a cycle at **0.1 ms/div**. Click the right **Time scale** arrow once to fit one cycle at **0.2 ms/div**. Press **Space** to freeze, then **↑**, **M**, **↓** to measure from high to low. If the display has no peak rings, click the wave to mark a point and move the pointer to compare it with another.

![One 500 Hz cycle on the scope in Meter Bay level 17. The mark at the peak and the cursor at the trough are 1.000 ms and 4.00 V apart.](../assets/count-cycles.png)

**Time the cargo camera in Level 17.** After logging the scope trace, open **Time the cargo camera**. Click two target flashes to measure an interval, or use **Left / Right** and **Space**. The three rows share the same time scale. Choose how many sensor ticks to wait between photos and press **Enter** to test. Compare all the target flashes with the photo row, including extras and misses. **R** clears the marks, **Esc** returns to the scope reading and **F** signs off once the interval and test match.

**Read red minus black.** In voltage tasks, the center of the breadboard shows each tip’s voltage above ground. Each full bar segment is 1 V. In **Split the drop**, red on A and black on B gives 5.00 − 3.75 = 1.25 V. Press **S** to swap them. The bars trade places and the reading becomes −1.25 V. Two equal voltages give 0.00 V.

**Set the display voltage.** After the two readings in **Split the drop**, open the display setup. The input follows the yellow wire and measures against the 0 V return. Pick two contacts with the probe buttons or the letters on the diagram, and **Log reading [Enter]**. **Swap tips [S]** reverses the sign. **Swap resistors [X]** changes the circuit so you can test it again. **Readings [Esc]** reopens the worked measurements. **Map [M]** saves the display setup for Resume.

**Follow the cyan path.** In resistance measurement levels, turn the supply off with **P** and select **Ω** with **2**. Touch two contacts. The small diagram shows which resistors carry the meter’s test current. Look for matching cyan outlines on the board. A direct connection reads **0 Ω**. A break reads **OL**. In **The fork**, B to A and B to C both read **1.00 kΩ**. Only one pair measures both branches together.

**Test one pedal resistor.** After the shared reading in **Two paths**, open the pedal tester. The work order names the part to check. Try either link and look for the blue test path. The supply stays off. Click a contact or use its letter to place the selected probe. **Log reading [Enter]** checks where the meter’s test current flowed. Keep the diagram open to retry, choose **Readings [Esc]** for the worked measurement, or choose **Map [M]** to save your setup for Resume.

**Replace the sensor cartridge in Level 10.** After the two **Lost Label** readings, open **Match the sensor cartridge**. Choose a spare, use **A**, **B** and **C** to place the leads and **Enter** to record a reading. **R** and **K** let you choose the red or black lead directly. Use **P** to switch off the supply before measuring and installing. The fixed resistor can appear in the same reading as the spare. You can measure the spare alone, or measure the full chain and the fixed resistor to work out the difference. **Install spare [I]** fits a matching part. **Finish [F]** signs off.

**Find the meter in the loop.** In current measurement levels, switch power off and open the link if it’s closed. Press **3** for mA. When the tips bridge the gap, a circled **A** appears in the diagram. Switch on when you see **GAP READY**. A full bar segment means 1 mA. In **Branch patrol**, only the lower branch runs through the meter. In **Power audit**, both branches contribute to the total. Gold outlines show which parts you’re measuring. Turn the supply off before moving a tip or changing the link.

When a level needs two measurements, the first result stays beside the second goal with the original red and black contact names. If the level highlights a tip after a missed reading, **Tab** picks up that tip so you can keep a good connection. Press **Tab** again to move the other tip.

**Check both trays in Level 15.** After logging resistance and feed current in **Power audit**, open **Audit the supply**. Pick the feed or a tray gap with **1–3** and choose **Take reading [Enter]**. Choose a replacement load with **4–8**, or use **A** and **B** to switch the trays. Changing the circuit clears its readings. Both trays need enough current and the feed has to stay within its limit. Review the worked measurements with **Readings [Esc]**, or return to the map with **M** to save your audit.

**Compare signals.** The last three levels show the first reading in purple on the second scope display. Press **R** or choose **Ref** to hide or bring back the dashed marks. The bench remembers this setting when you resume the level. In **Hidden ripple**, the line shows the DC average. In **Signal splitter**, move red from A to B and leave black on ground. Point to a peak or freeze and press **↑**. The breadboard shows both voltages at that instant. In **Filter test**, the two frequencies have different periods, so the dashed lines mark the first wave’s high and low voltages. You’ll also see these limits when the screen is too crowded to compare two waves.

**Calibrate the receiver.** After the two Signal splitter readings, choose **Calibrate the receiver**. Select **Input A** or **Tap B** and press **Enter** to log the active trace. Try replacing the left resistor, then log the tap again. Compare the voltage swing with the receiver’s band and the peak spacing with the input. Both traces use the same time scale. **Readings [Esc]** returns to the original measurements, and **Map [M]** saves your calibration attempt.

**Power the recorder in Level 18.** After the two **Hidden ripple** readings, open **Power the recorder**. Inspect Feed **A** or **B**, then compare the DC meter **[1]** and scope **[4]**. The dashed lines mark the recorder’s voltage limits. Click the wave or use **← →** to mark a moment. Choose **Log range [Enter]** to record the feed’s range and any marked voltage outside the limits. Use **Connect [C]** to power the recorder with the selected feed and **Finish [F]** after logging the evidence. **Readings [Esc]** opens the original bench notebook.

At a question, choose **1**, **2** or **3**. If you miss, click a logged value or press **Esc** to inspect the setup. **Last try** and the clue stay beside the readings, even after you leave and resume. With two readings, click a saved value or use **← →** to compare the probe positions and displays. A gold edge crosses the board while the meter immediately shows the selected reading. **Reduced motion** switches the board immediately. **Enter** returns to the question. Reviewing a reading costs no stars.

**Diagnose a sensor in Level 5.** After comparing your first readings in **Sensor check**, test a second board with two sensors. Place the probes and choose **Log test**. A supply reading may confirm the board has power while leaving the fault open. Use **Move red** or **Move black** to keep the other lead in place. Choose **Ask Triple T** for a clue. Tag the sensor that needs service, then choose **Finish level**. The map can resume your test with the original notebook intact.

Green play markers show unfinished experiments. On the map and **Resume** card, **Last log** shows the last accepted measurement. **Live** shows the unlogged reading at the saved contacts and **Held** marks a frozen waveform. The probe names show where each tip will be when you reopen the level. The card shows a meter warning such as a floating probe or open loop as soon as the contacts are saved. After a missed reading, look for the outlined control on the bench. In **Halfway** the meter reads 2.50 V across either resistor. To measure the midpoint above ground, place red on B and black on the return rail.

![The Resume level 4 card shows the first logged reading of 1.25 V and the live reading of −3.75 V before the tips are swapped.](../assets/resume-reading.png)

On launch, Campaign can focus your most recently edited Meter Bay level. A saved circuit build takes priority. Each level saves its probe positions, instrument settings, logged readings and hint costs in `results/meter-drafts.json`. **Replay** reopens that setup so you can take the last reading again. To begin a fresh attempt, choose **Start over** in the preview or on the level’s victory screen.

Yellow pulses show current in a complete circuit. With the supply off, a resistance measurement sends a small test current from the meter, shown in cyan. The animation is slowed down for clarity. Read the oscilloscope for actual timing.

Watch the arrow between the meter sockets. In **Open the loop**, a negative reading means current enters the black probe. Switch off the supply and choose **Swap tips**. When the meter shows **GAP READY**, switch the supply back on. The arrow reverses and the display reads **2.50 mA**. Choose **Log reading** to save it. The gold outline follows the next control even if you leave for the map and return.

In introductory experiments and after a hint, a gold ring suggests a probe position. For resistance you can start at either end, even on a different strip connected by a jumper. For voltage and current, the order of the tips determines the sign.

| Levels | What to try |
| --- | --- |
| 1–5 · Voltage | Read the supply, reverse the tips, then measure how a divider splits the voltage. |
| 6–10 · Resistance | Disconnect power, select **Ω** and compare individual resistors with series and parallel paths. Identify an unlabeled resistor. |
| 11–15 · Current | With power off, open the indicated link. Select **mA**, put the tips across the gap and restore power. Compare branch and total currents. |
| 16–20 · Oscilloscope | Switch to **Scope**. Compare the DC average with a live trace, adjust **ms/div** and freeze a cycle. Test a filter at 100 Hz and 2,000 Hz. |

In **Backwards**, the two worked readings unlock **Test the dock sockets**. Put a probe on each contact and use the signed reading to predict the voltage at the indicator plug. **Test plug [Enter]** shows what the indicator sees. If the reading surprises you, **Try again** keeps both probes in place. **Readings [Esc]** returns to the worked example, and **Map [M]** saves the current socket check.

Hover over a hole to see which other holes connect to it through strips and jumpers. In **Two paths**, try hovering over A. The green rings also mark D and the positive rail. All three share a connection.

Click a hole for red, then another for black. You can also touch a bare metal lead or a rail label. To keep the black reference in place while checking several points, choose **Move red** and click the new hole. **Move black** works the same way. Esc or a right-click cancels a move. A right-click with no move pending clears both tips. Switch off power before moving a current probe.

**Log reading** records the measurement and explains it. **Field guide** and retries are free. Each new hint costs one star, with a minimum of one star for a completed level. Repeating a hint or asking about an already correct setup is free. The button shows the cost before you click. Best scores are stored separately in `results/meter-bay.json`.

**Try it with Triple T.** Open **Field guide [F1]** and pick **V**, **Ω** or **mA**. On the last page, take as long as you like. Swap the tips with **S** to see why the voltage sign changes, or tap **B** in the resistance demo to see how an open path differs from a connected resistor. For current, follow **Off → Swap → On**. You can click the highlighted step or press **P**, **S**, **P**. These examples use their own circuit and leave your recorded measurements alone.

Timed explanations pause if you switch windows. Choose **Resume** to restart the timer, or use **Back** and **Next** at your own pace. On the big board, **Pause** sits at the top right so the guide can leave every socket visible.

Triple T walks you through connecting the scope and recording your first waveform. Replay **Scope** from the **Field guide**. Hover over the wave to see time and voltage. Each bracket below the trace marks one complete cycle. A dashed arrow means part of a cycle continues beyond the grid. For a crowded trace, use **<** to decrease **ms/div** and zoom in. Use **>** to show more time. The line below the controls gives the total time and cycle count.

**Measure a wave with Triple T.** From Level 16 onward, open **Field guide [F1]** and choose **Scope**. On page two, use **Zoom [Z]** to change the time per square. On page three, tap two numbered marks or press **1–4** to span one repeat. Try another pair in either order. **R** clears the marks. On the last page, pick the high and low rings to compare voltages. These experiments leave your real probe positions and readings alone.

**Freeze** holds the trace. When the rings would overlap, the scope prints the high and low voltages below the wave. Choose **Resume** before adjusting the time scale or moving the probes. When you log a trace, Triple T reads back its voltage swing and period and explains what changed in the circuit.

**Measure between two points.** In **First wave**, open **Meter [F2]** and choose **Scope**, or press **4**. If you are on the big board, open **Scope [F2]** to see the trace, then choose **Freeze** or press **Space** to freeze it directly. Choose **High**, **Mark time**, then **Low** in Bench notes or press **↑**, **M**, **↓**. The two rings are half a cycle apart, with a 4.00 V difference over 0.500 ms. The gap stays visible below the big board, and **Scope [F2]** returns to the waveform. You can also click a frozen or logged wave to place the white mark and move along the grid to measure a different gap. Both points stay in place while you read the notes or visit the field guide. **M** clears the mark. Changing readings, leaving the bench or resuming the wave clears it too.

**Filter test.** A is the input before the resistor. B is the output across the capacitor. If you try to log the held input, press **Space** or open **Scope [F2]** and choose **Resume**. Keep black on ground and use **Move red** or **Tab** to move red to B. The generator changes the signal frequency. The time scale changes how much of that signal you can see.

After both readings, choose **Tune the filter**. Use **1–4** to choose a resistor and **5–8** for a capacitor, or click the parts. **Test both signals [Enter]** compares their heights with the dashed limits. The slow signal needs to stay tall, and the fast interference needs to get smaller. Choose **Finish level** once both checks pass with the same pair. **Readings [Esc]** returns to the original measurements. **Map [M]** keeps your tuning attempt for Resume.

These instruments use ideal components. Switching off disconnects the source. The current meter acts as a wire and the simulation blocks unsafe connections. The scope shows steady-state sine waves at a fixed 1 V per division, so you can compare signal heights directly.

## Try a circuit

1. Open **Sandbox**. Choose **Guide** or press **G** to follow Triple T. To build your own circuit, open **Parts & tools**. You’ll find **Clear board** in the tools view.
2. Pick a category or click **Search parts** (Ctrl/Cmd+F). Try `74HC08`, `OLED`, `humidity` or `4.7k`. Scroll over the list to change pages. Hover to see part stats, then drag a part to the board or click its entry and a location. Two small parts can use the same connected strip through separate holes.
3. Click two pins or holes to wire them. Five holes in a column connect on each side of the center channel. Hover over a lead to highlight it. Choose a swatch for new jumpers or right-click a lead and choose **Change color** to recolor it. **Auto** restores electrical coloring. Pin jumpers follow a moved or rotated component. Hole jumpers stay in place.
4. Open **Battery → Power supplies**. Click a rail pair or use **Up / Down** to switch between top and bottom. **Left / Right** changes boards. Check the positive and ground leads separately. **Power these rails** connects both. Choose **3.3 V**, **5 V** or **Use default**. **Tab** moves between actions and **Enter** confirms. Press **F** to find the selected positive rail or **Esc** to return to your previous view.
   The green **+** beside the board number adds a separate 30-column breadboard. The strips and rails on each board are independent. Wire between boards or assign another output. The red **−** removes the selected board and asks first if it contains parts, jumpers or an output. Scroll to zoom at the pointer and hold the wheel while dragging to pan. **Fit all** returns to the overview.

   With **Fit all**, you can click a contact on each board without changing the view. The active board gets a gold name, and a label such as **B2 / J 27** gives the board and socket. When zoomed in, use the page arrows or **Page Up / Page Down** to reach another board while the first end stays attached.

![Two boards in Fit all with a gold jumper from J27 on B1 to J27 on B2](../assets/two-board-wiring.png)

   When you remove the last board, **Powered** starts a new one with two jumpers to the top rails. Choose **Blank** to wire it yourself. On the large board, use **Enter** for Powered or **+** for Blank. **Ctrl+Z** restores the previous board, wires and zoom. If you picked up a part first, you still get to choose its location.

   ![A powered board with two jumpers on the left and an unwired board on the right](../assets/board-choice.png)

5. Select a body and press **E** to choose **Edit load**, or press **P** to open **Pins** on a controller or logic chip. Right-click for copy, cut, delete and replace. Replace previews the jumpers that will come off when you confirm. Use **Rotate** to turn to the next orientation that fits. Resistors show their five-band value on the board and in the library. Hover or select one to read the colors in order. Shift-drag or use **Box select** to select multiple parts. Delete removes the selection. Ctrl/Cmd+Z undoes, Ctrl+Y or Ctrl/Cmd+Shift+Z redoes and Ctrl/Cmd+V pastes.
6. To wire a BME280 yourself, connect Pico **3V3 OUT** to **VDD**, **GND** to **GND**, **GP4** to **SDA** and **GP5** to **SCL**. Its power contributes to the estimate once its supply and return are connected. Its inspector reports whether the two data signals reach distinct GPIOs on a powered controller.
7. Open **Battery** and choose **Battery setup** to choose your pack, rail, efficiency and runtime target. The circled **i** in the tools view explains how the recommended battery is selected. **Run test** checks the entire design and identifies a missing ground, open branch, short, conflicting supplies or insufficient LED drive voltage. The powered count on the workbench is local to the selected board. The graph includes all boards and lists each load's average milliwatts.
8. **Space** pauses and resumes the test. **S** switches between 1× and 2× speed. **Page Up** and **Page Down** turn the load list. Longer bars mean a larger share of the average draw. When the test finishes, **Space** runs it again.
9. Hover over the graph or use **Left / Right** to read the remaining energy without changing playback. **Tab** jumps to the next marked time and **Shift+Tab** goes back. Try the moment your battery runs out, then the runtime goal. **Home / End** jump to the first and last visible marks. **Forecast** flags a reading ahead of playback. **Esc** clears a keyboard reading.
10. **Battery fit** or **B** opens the library and holds the test at its current time. Use **Up / Down** to preview another pack. The segmented bar shows how much of the runtime goal it covers. Check the current rating separately. **Esc** returns to the same test. **Enter** confirms the displayed action. On the graph, **Use recommended** applies the smallest pack that meets both requirements.
11. In the **Battery** menu, **Compare batteries** opens product diagrams and datasheets before a test. **Save** stores the editable design in `results/breadboard.json`. When a test finishes, **Export** saves its report and plot.

![The full-width breadboard with GP14 marked on the Pico at H20](../assets/wired-breadboard.png)

**Follow the two data wires.** After the guided build, find the green and violet jumpers along the right edge of the Pico. Click the green one to highlight **GP14 → SDA**. Click the violet one to see **GP15 → SCL**. The top bar names both ends. The dashed preview follows the same bends as the finished wire, even if you start at the sensor.

On an ESP32-DevKitC V4, connect a regulated 3.3 V output to **3V3 + GND**, or a nominal 5 V output to **5V + GND**. Use one power input at a time. A blank output voltage follows your configured rail. An explicit voltage under **Power supplies** overrides that default. Both battery estimates use the same regulated rails. Direct 3V3 power enables GPIOs while the board's 5 V indicator stays dark. The model accepts 3.0–3.6 V for direct module power and treats 5 V ±5% as a nominal 5 V header supply. The ESP32 preset currents are editable estimates. [Espressif power supply options](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html#power-supply-options)

### Find a pin or a spare hole

Select a controller or logic chip, or aim at one of its pins with **W**. Open **Pins** or press **P**. Use the arrows to follow the diagram, **Tab / Shift+Tab** to cycle through pin labels and **F** to find the selected pin on the breadboard. **Esc** returns without moving the camera.

On a controller, the five letter buttons show one connected strip. The gold button marks the pin. An **×** marks a hole under a part. Click an exposed row to find that socket or press **S** to find the nearest free hole. In the finished guided build, the Pico’s GP14 jumper uses **H20**. **I20** shares the same strip. Finding it keeps your current wire loose until you press **Enter**.

Click a pin on the diagram itself or press **Enter** to start or finish a wire there. Choosing the same two ends as an existing wire selects it.

![The Pins view marks H20 in gold, shows the two covered holes and offers a shortcut to I20](../assets/pico-pinout.png)

### Aim a wire in the battery Sandbox

Choose **Aim** to start at a visible pin or rail. You can also point to a contact and press **W**. The corners mark your socket while you move the mouse to the buttons. Click the arrows to step one hole at a time or choose **Tab** to visit pins, supply jacks, rails and exposed wire ends. **Shift+Tab** goes back. The arrows beside the board number and **Page Up** or **Page Down** change boards while you hold a wire. The same keys change boards on the large battery board with a mouse jumper in hand.

Choose **Start** at the first contact. Dashes show the proposed wire. At the other end choose **Finish**, or press **Enter**, to connect it. A solid line means it’s connected. Selecting both ends of an existing wire changes the button to **Select**. Press **Delete** to remove it or **C** on the big board to change its color. **Ctrl+Z** undoes a completed connection.

**Check the red button.** A triangle and **Short** mean the wire would tie power to ground. **Join** would connect two supply outputs. The message above the board explains the warning. Choose **Esc** to leave the circuit unchanged, or move to another socket to try a different connection.

![A jumper between two supplies is still a preview. The Join button has a yellow warning triangle beside Esc.](../assets/wire-warning.png)

Try starting at **A6** and moving up. The rail has a gap above column 6, so the cursor steps to column 5. Move down again to return to A6. Point to another hole and press **W** to aim there. Press **W** again to leave Aim without dropping the loose wire. Click a hole to finish it.

### Guided build and settings

In **Guide**, drag each part to the glowing outline or click its card and then the outline. With a keyboard, press **Enter** once to pick up the part and again to place it. Press **B** to see all eight parts. The gold ring shows the next contact. Both pin names and hole locations appear below the board. A wrong click gives a hint and leaves the circuit unchanged.

Click the two rings or their numbered cards in either order. You can also press **1** and **2**. To practice aiming, press **W** to mark the first ring, **Enter** to start the wire, **Tab** to move the white corners and **Enter** to connect. **Esc** cancels a loose wire.

The supply leads come preconnected. You add 25 jumpers across two boards. The OLED shares the sensor's breadboard strips, so it needs no jumpers. **Skip wire** finishes one jumper. **Skip rest of wiring** finishes the current part's remaining connections. **Skip step** places and wires a part. **Skip tutorial** finishes the whole design and opens it in the editor. When both boards are ready, press **Enter** for the workbench or **T** for the battery lesson.

The eight steps cover every library category. On the first board, a Pico shares an I²C bus with a sensor, display and clock. On the second, a 74HC86 XOR gate drives an LED through a resistor, and a fan draws power from the rails.

![Triple T marks the Pico’s 3V3 output and the sensor’s VDD input on the first board](../assets/guided-build.png)

In **Choose battery**, select a pack or press **Enter** to preview your current battery. The guide shows how much energy reaches the circuit after conversion losses. **Up / Down** previews other packs. Choose **Run test** or press **Enter** to use the previewed pack. Triple T explains the graph as it runs. You can pause, change speed or use **Skip playback** to jump to the completed graph.

Hover over the graph or press **Tab** to check remaining Wh and percent at a particular time. **Next** shows the largest load and its share of the total. Press **Enter** to move on to the comparison. **Finish** keeps your choice. **Use recommended** switches packs and updates the results. If no pack qualifies, Triple T explains the shortfall. You can skip the walkthrough at any time without losing the circuit.

![Triple T compares both packs at the first battery cutoff](../assets/guided-runtime.png)

The **gear** opens settings for part labels, pin hints, wire highlights, 2× playback and reduced motion. Reduced motion keeps triple t still and disables button animations. Settings save automatically in `results/settings.json` and apply across designs.

### Series and parallel branches

Each numbered strip connects a–e on one side and f–j on the other. The center trench separates the two halves. Place leads in different holes of one strip to connect them directly. Hover over a hole or preview a placement to see the contacts it shares. Extra jumpers on a strip are allowed.

Use jumpers or choose **Wire in series** for resistors and discrete LEDs, or **Wire in parallel** for two-terminal parts. Then click the second part. Verify the outer supply and return. For parallel LEDs, each anode goes to the same drive net and each cathode returns to ground through its own current limiter. The two currents add. An LED placed one hole row below another on the same pair of five-hole strips already shares those two nets.

In series, current passes through every component once. Two red Kingbright LEDs at their typical 1.9 V drop, with a 330 Ω series resistor on 5 V, draw approximately **3.64 mA** when active. That chain needs more voltage than a 3.3 V Pico GPIO supplies. The planner checks the sum of the forward drops and reports the affected LED references.

The steady-state model handles independent parallel branches and chains of resistors and forward-facing LEDs in either order. Each branch with an explicit resistor uses its total resistance and the source voltage. LED-only chains assume an implicit current limiter set to the lowest configured LED current. Series LEDs share the lowest active-duty fraction, assuming overlapping on-times. Capacitors are open circuits in the steady-state model. Branched networks with floating internal junctions, such as multiple LEDs sharing a single ballast resistor, require a separate circuit analysis.

### Try a 74HC logic circuit

Choose **Sandbox → Parts & tools → Logic → Try XOR** on a fresh board. The 74HC86 drives a green LED through 1 kΩ. Select the chip and press **P**. Point to **1A** or **1Y** and follow the signals from both inputs through the XOR gate to the output. Mint means HIGH, blue means LOW and a dashed line with **?** means the signal is unresolved. The first gate starts with 1A HIGH and 1B LOW. Remove the jumper from 1A to the positive rail and connect 1A to ground. The two inputs now match, so 1Y goes LOW and the LED stops drawing current. [TI SN74HC86 datasheet](https://www.ti.com/lit/ds/symlink/sn74hc86.pdf)

![The 74HC86 pinout with all four XOR gate states](../assets/logic-pinout.png)

Drag any **Logic** chip onto the breadboard. Its two rows snap across the center gap. The dot marks pin 1. Connect pin 14 to VCC and pin 7 to ground, then wire inputs to ground, a matching HIGH rail or a gate output. Tie unused inputs to a defined level. Hover over pins for live values or click a pin in **Pins** to start a wire. A **?** marks an unresolved level. A connected output with unresolved inputs blocks the test.

The model evaluates static HIGH and LOW levels and cascaded gates. It uses matching supply voltages for HIGH and 0 V for LOW. A GPIO acting as a source uses the controller's logic voltage. The 74HC14 is a static inverter here. Propagation delay, hysteresis, switching transients, output current limits and firmware timing need separate checks. The editable 2 µA budget represents an idle package. Adjust **Edit load** for switching activity. Each **Pins** page links to the corresponding TI datasheet. [TI SN74HC14 datasheet](https://www.ti.com/lit/ds/symlink/sn74hc14.pdf)

## Product presets

The 83 presets are stored in [components.json](../data/components.json). Each entry has a product reference and describes the operating assumptions behind its current estimate. Update active current, idle current and duty cycle to match your measurements. Peripheral modules use simplified carrier headers for wiring and power estimates. Check the exact breakout's pin order, voltage limits and driver requirements before building a physical circuit.

| Library category | Parts | Examples |
| --- | ---: | --- |
| Boards | 5 | Pico, Pico W, Pico 2, Arduino Nano Classic, ESP32-DevKitC V4 |
| Sensors | 18 | SHT31-D humidity, SCD-30 CO2, MPU6050 motion, BH1750 light, INA219 current, VL53L0X distance |
| LEDs | 7 | Red, green, yellow, blue, white, infrared and one addressable RGB pixel |
| Passives | 23 | 18 resistor values from 10 Ω to 1 MΩ and five ceramic capacitors from 1 to 100 nF |
| Modules | 8 | ADC, DAC, real-time clocks, GPS, LoRa, Bluetooth LE and microSD |
| Displays | 3 | SSD1306 OLED, four-digit seven-segment display and 8×8 LED matrix |
| Outputs | 7 | Two servos, DC motor, vibration motor, cooling fan, buzzer and relay |
| Logic | 12 | 74HC00, 02, 04, 08, 10, 11, 14, 20, 21, 27, 32 and 86 |

| Part | What the preset represents | Manufacturer reference |
| --- | --- | --- |
| Raspberry Pi Pico SC0915 | Original RP2040 board. The preset uses 5 V USB-active BOOTSEL and dormant measurements at 25 °C. | [Pico product](https://www.raspberrypi.com/products/raspberry-pi-pico/) · [Datasheet, Fig. 2 and Tables 3–4](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf) |
| Arduino Nano Classic A000005 | Classic Mini-B board with ATmega328P. Both states start at the published 19 mA board consumption. Enter measured sleep current to model a reduction. | [Arduino store](https://store.arduino.cc/products/arduino-nano) · [Pinout](https://docs.arduino.cc/resources/pinouts/A000005-full-pinout.pdf) |
| Espressif ESP32-DevKitC V4 | The WROOM-32E variant with 38 header positions and one 5 V indicator. The 100 mA active and 10 mA idle values are editable workload assumptions at the 5 V input. | [Espressif hardware guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html) |
| Bosch BME280 | Bare sensor. Active corresponds to the complete 1 Hz humidity, pressure, and temperature schedule. | [Bosch product specifications](https://www.bosch-sensortec.com/en/products/environmental-sensors/humidity-sensors-bme280) |
| TI TMP117 | Bare sensor. The preset uses the typical 1 Hz conversion schedule and shutdown current. | [TI product specifications](https://www.ti.com/product/TMP117) |
| Kingbright WP7113ID | Red LED branch with current limiting, modeled at the 10 mA optical test point. | [Kingbright product page](https://www.kingbrightusa.com/product.asp?catalog_name=LED&product_id=WP7113ID) |

Select **Edit load** on a resistor to enter another resistance. The color bands update to match the new value. [Green LED datasheet](https://www.kingbrightusa.com/images/catalog/SPEC/WP7113GD.pdf) · [Vishay MRS25 datasheet](https://www.vishay.com/docs/28724/mrs16m25.pdf) · [KEMET C315C104K5R5TA](https://search.kemet.com/component-documentation/download/specsheet/C315C104K5R5TA)

The library includes three Adafruit 3.7 V lithium-polymer packs. The selectable capacities are [500 mAh, #1578](https://www.adafruit.com/product/1578), [2000 mAh, #2011](https://www.adafruit.com/product/2011), and [2500 mAh, #328](https://www.adafruit.com/product/328). Battery selection fills in capacity and nominal voltage. Efficiency and rail voltage describe your converter. Battery fit uses nominal energy for runtime and checks simultaneous active draw at the cell's discharge cutoff against the published continuous current. The datasheets list 500 mA, 2000 mA and 1500 mA respectively. Custom packs need a verified discharge rating. [500 mAh datasheet](https://cdn-shop.adafruit.com/product-files/1578/Datasheet.pdf) · [2000 mAh datasheet](https://cdn-shop.adafruit.com/datasheets/LiIon2000mAh37V.pdf) · [2500 mAh datasheet](https://cdn-shop.adafruit.com/product-files/328/LP785060+2500mAh+3.7V+20190510.pdf)

Two Spektrum 2200 mAh LiPo options are available in Battery setup and Battery overview. The 2S SmartFit (SPMX-3209) is 7.4 V nominal and stores 16.28 Wh. The 3S Smart G2 (SPMX223S30) is 11.1 V nominal and stores 24.42 Wh. Both list 30C discharge. The peak-current estimate uses a planning cutoff of 3.0 V per cell. Set the regulated output separately to match the circuit. [Spektrum 2S specifications](https://www.spektrumrc.com/product/spektrum-7.4v-2200mah-2s-30c-smart-g2-lipo-battery-ic2-smartfit-case/SPMX-3209.html) · [Spektrum 3S specifications](https://www.spektrumrc.com/product/spektrum-11.1v-2200mah-3s-30c-smart-g2-lipo-battery-ic3/SPMX223S30.html) · [LiPo cutoff guidance](https://www.spektrumrc.com/on/demandware.static/Sites-spektrum-us-Site/Sites-horizon-master/default/Manuals/EFL-LiPoSafetyWarnings.pdf)


The [Spektrum 3S Pro SPMXB3S68](https://www.spektrumrc.com/product/spektrum-11.1v-6800mah-3s-120c-smart-g2-pro-basher-lipo-battery-ic5/SPMXB3S68.html) stores 75.48 Wh at 11.1 V and 6800 mAh. With the tutorial's 600.93 mW load and 90% efficiency, the 2200 mAh 3S pack lasts an estimated 36.57 hours and the 6800 mAh 3S pack lasts 113.04 hours. The fan alone uses 500 mW. The load breakdown shows the largest loads first.

During playback, the header battery tracks your selected pack. The graph marks each depletion time and playback ends when the last pack runs out. If the target is far beyond both runtimes, an arrow marks the off-screen target. A zero-watt circuit runs to the target with no energy loss in this model.

## KiCad import

Open **Parts & tools** and choose **Import KiCad**, press **Ctrl+O**, or drop a file on the workbench. Select a file and press **Enter** to preview it. Press **Esc** to cancel. `.kicad_pcb`, KiCad XML netlists (`.xml`), and KiCad netlists (`.net`, XML or S-expression) open directly. Native `.kicad_sch` import uses `kicad-cli sch export netlist` to resolve sheets and component instances. Put KiCad CLI on PATH or use the standard macOS KiCad installation. An exported netlist also works on a computer without KiCad. Try `examples/sensor-node.net` for a three-part example.

**Try the harbor light.** Open [harbor-light.xml](../examples/harbor-light.xml). The preview recognizes the LED and sensor. The beacon timer needs a current value. Choose **Import parts**, press **I**, type `5.4` for the timer’s active current in mA and press **Ctrl+Enter**. This is a sample value for the exercise. Press **T** for a battery test. **Esc** returns to the board. Undo once to remove the current value and again to restore the previous project and zoom.

![KiCad preview with the matched LED and sensor and a missing current value for the beacon timer](../assets/import-preview.png)

The import preview shows the part count and how many need current data before replacing the breadboard. The app keeps each reference and matches supported chips to their catalog artwork and current profiles, including common 74HC order codes. Other ICs get a chip icon based on the schematic symbol, package or reference. Use **Set current** or press **I** to open the next part that needs current values before a runtime test. To edit a specific part, select it and choose **Edit load**. These chips use two virtual power terminals for the battery test. Remove parts you intend to exclude from the GUI test. The import uses a component inventory. Review which loads are powered, their input voltages, and whether another preset already includes their consumption. Imported parts start with editable power jumpers on outputs grouped by their profile voltages. The workbench resolves connectivity through the placed pins, breadboard strips, and jumpers. Electrical draw still comes from each profile’s input voltage and current schedule. Firmware behavior, pin voltage limits, and I²C timing require separate hardware checks.

## How the calculation works

For each component, average milliamps are `active × duty + sleep × (1 − duty)`. Multiply average amps by the voltage of the connected input net to get watts. A regulated output with a blank voltage uses the configured default rail. Load profile voltages are used for imported inventories and headless comparisons. Sum watts across the connected parts, then calculate

```text
usable Wh = battery V × capacity mAh / 1000 × converter efficiency
runtime h = usable Wh / total load W
remaining Wh = max(0, usable Wh − load W × elapsed h)
```

A single effective conversion efficiency covers all modeled rails. The breadboard is a power-budget view. Duty schedules, efficiency, and load currents stay constant throughout a run. Temperature, cutoff voltage, battery aging, and regulator quiescent draw can affect hardware runtime. For an ideal zero-current load the graph stays flat and JSON records a null runtime.

## Record a walkthrough

From the repository root, use the environment you created in [Install and play](../README.md#install-and-play). Use a new filename for each recording. The recorder creates a silent MP4 and a matching Markdown chapter list.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m pip install imageio-ffmpeg
.\.venv\Scripts\python.exe -m tools.playthrough --video island.mp4
```

**macOS and Linux**

```sh
.venv/bin/python -m pip install imageio-ffmpeg
.venv/bin/python -m tools.playthrough --video island.mp4
```

For a shorter tour, replace `--video island.mp4` with `--fpga --video practice.mp4` for the FPGA missions and Signal Yard workshops, or `--watch --video battery-watch.mp4` for Battery Watch and Flash Test.

The recorder uses a fresh temporary profile. To check a route without making a movie, leave off `--video` and the filename. That check uses only the game dependencies.

## Code and checks

[`calculations.py`](../calculations.py) contains the ECE 20001 circuit equations and battery formulas. Each function takes numerical inputs and returns one value. For example, use `P = I × V` to find the power drawn by a 400 mA load on a 5 V rail.

```python
from calculations import power

watts = power(0.4, 5.0)  # 2.0 W
```

| Folder | What you’ll find |
| --- | --- |
| [Common](../battery_quest/common/) | Board geometry, wiring, series branches, logic and shared drawing tools |
| [Planner](../battery_quest/planner/) | Power estimates, pack selection, charts, KiCad import and saved board formats |
| [Workbench](../battery_quest/workbench/) | The editor, dialogs, settings and Triple T’s planner tutorial |
| [Signal Island](../battery_quest/island/) | Campaign levels, guides, hint visits, board interactions and animations |
| [Meter Bay](../battery_quest/meter_bay/) | Measurement levels, instruments and recorded observations |
| [Sandbox](../battery_quest/sandbox/) | Free play, example circuits, reference sheets and saved experiments |
| [Tests](../tests/) | Regression tests grouped by feature |
| [Data](../data/) | Component profiles, hardware definitions and interface theme |
| [Assets](../assets/) and [examples](../examples/) | Sprites, screenshots, fonts and example circuits |

[main.py](../main.py) launches the workbench or the headless demo. Both share the [power model](../battery_quest/planner/power_model.py) and [reporting code](../battery_quest/planner/charts.py). The [board model](../battery_quest/planner/breadboard.py) builds one load schedule using each powered component. The [battery selector](../battery_quest/planner/battery_packs.py) chooses the lowest nominal energy that meets the target runtime and rated continuous current. Ties favor the user’s pack. Older saves use their Baseline battery and duty cycles.

Run these checks from the repository root using the environment from [Install and play](../README.md#install-and-play).

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe main.py --demo
```

**macOS and Linux**

```sh
.venv/bin/python -m unittest -v
.venv/bin/python main.py --demo
```

The headless demo runs one load schedule at 20% radio duty. It compares your 7.4 V, 2200 mAh battery with a catalog recommendation for a 96-hour target. For the four-hour hand check, a 1000 mAh, 10 V pack at 80% efficiency supplies 8 Wh. A constant 400 mA load on 5 V uses 2 W.

The board illustrations are original component-side diagrams based on the linked pinouts. Press Start 2P is distributed under the SIL Open Font License in `assets/OFL.txt`. OpenAI Codex assisted with the application and tests for this ENGR 130 project.
