# Results

Measured on 18 December 2026 with version 0.1.0 on an RTX 5070, unless a section says otherwise. The limits are [at the end](#limits).

## Finding things on the screen

The test has 2,579 simulated tasks, each with a screen and one thing to click. "Dexter" is [Dexter-1-0.8B](https://huggingface.co/SteelmanLabs/Dexter-1-0.8B) in our own compressed version with its own Rust engine, not the official release. "First version" is an earlier version of Ocellus that wasn't released.

| | Dexter | First version | Ocellus |
|---|---|---|---|
| Clicks on the right target | 76.6% | 78.4% | **83.0%** |
| Clicks on the wrong target | 18.2% | 17.8% | **12.9%** |
| Does not click, because it is not sure enough | 5.2% | 3.8% | 4.1% |
| Model file | 413 MB | 379 MB | **379 MB** |

Against Dexter that is +6.4 points (95% interval +4.8 to +8.1): 334 tasks won, 168 lost. Against the first version it is +4.7 points (+3.4 to +6.0).

**Half of this test was used while improving the model, the other half was not.** The tasks were split at random into A (1,259) and B (1,320). Mistakes on half A were studied to decide what to train: dates and calendars, requests that give a goal, and more kinds of pages. No name or sentence from it was copied into the training data, but the choices were steered by it. Half B was run once, at the very end, with the finished model and program:

| | Tasks | Dexter | First version | Ocellus | Against Dexter (95% interval) |
|---|---|---|---|---|---|
| **Half B, never looked at** | 1,320 | 76.4% | 79.5% | **83.2%** | **+6.8 (+4.5 to +9.1)** |
| Half A, looked at | 1,259 | 76.8% | 77.1% | 82.8% | +6.0 (+3.7 to +8.3) |

The gain is as large on the half that had no influence. The fair number for the step from the first version to this one is the one on half B: +3.6 points (+1.7 to +5.5).

By kind of task, all 2,579:

| Part | Tasks | Dexter | First version | Ocellus | Against Dexter (95% interval) |
|---|---|---|---|---|---|
| ss | 761 | 75.3% | 84.5% | **85.2%** | +9.9 (+6.6 to +13.1) |
| wc | 1,487 | 78.1% | 74.5% | **82.6%** | +4.4 (+2.2 to +6.7) |
| wave | 331 | 72.5% | 81.6% | 80.1% | +7.6 (+3.3 to +11.5) |

Most wc tasks give a goal instead of naming a thing ("Click to view April dates"). The first version lost to Dexter there; Ocellus wins. The small drop on wave is within chance.

### Against the model it started from

On the 800 development tasks Holo-3.1-0.8B gets 79.0% when it writes coordinates, and Ocellus 79.6%. The difference is +0.6 points (95% interval -1.5 to +2.8), so **Ocellus is not measurably more accurate than its starting point**. The training kept the accuracy while the model became fast and small, and it learned to say how sure it is and that a thing is not there. Holo was not run on the 2,579 tasks.

### Speed

The time runs from the end of the request until the place of the click is decided, when the screen was read beforehand. That is how it works in use: `ocellus` reads the screen while you are still speaking (`{"look": true}` or `--ready`), and an agent's screen is read while the agent thinks.

| RTX 5070 | |
|---|---|
| Request to decision, screen read beforehand | **3.4 ms** on average over all 2,579 tasks, half under 2.5 ms, 95% under 7.6 ms. 99.6% stayed under 10 ms; the slowest took 24 ms, while other work was running on the computer |
| Reading the screen beforehand, with the enlarged parts for hard questions | about 250 ms at 1366 x 768, 450 ms at 1920 x 1080 |
| The screen was not read yet: reading it once | about 23 ms at 1366 x 768, 58 ms at 1920 x 1080 |
| Everything from nothing, as the first version was measured | 25 ms on average (first version: 38 ms on the same 150 tasks), 95% under 64 ms |

Taking the picture of the screen is not included; that is a few milliseconds.

### Clicking things that are not there

To avoid this, the model was trained on many more questions about things that are missing while something similar is in sight. The program also has a rule: if any of its looks is at least 90% sure that the thing is not there, it does not click.

| Clicks although the thing is missing | First version | Ocellus |
|---|---|---|
| Made-up screens kept out of the training | 30.0% | **2.0%** |
| Made-up screens in a new style | – | **1.0%** |
| Real pictures of web pages, desktop programs and Windows | 23.3% | 20.0% |

The 20% is too high, because the labels are partly wrong. All 30 of those clicks were looked at again: in 10 the thing is really there (a Pinterest button, the VISA logo, the mouse cursor), 1 question makes no sense ("click the button"), 8 can be argued about and 11 are clearly wrong. That makes about 8 to 14% real mistakes. They were judged with the answer of Ocellus in view, so take it as an estimate. The other 120 questions weren't checked.

Right clicks on things that are there went from 90.8% to 95.8% on the made-up screens and from 71.9% to 73.3% on the real pictures.

## With a planner: ComponentBench

Ocellus finds and clicks; it does not plan. `ocellus mcp` gives it as a tool to a model that does, such as Claude or GPT. It was tried on [ComponentBench](https://componentbench.com), small web tasks such as "set the range to 20-60" in which the page itself decides whether you passed. This is the official balanced set: 278 tasks, 97 kinds of controls.

| | Passed | Average time | Median | Rounds per task |
|---|---|---|---|---|
| **Claude Opus 5.5 (low effort) + Ocellus** | **278 of 278** | **3.1 s** | 2.2 s | 1.33 |
| **gpt-6.2-sol (low) + Ocellus** | **278 of 278** | **5.1 s**, or 11.1 s with the stalls at OpenAI | 3.8 s | 1.33 |
| Published: gpt-6.2-sol (high) + Dexter-1 | 98.9% | 9.1 s | | |
| Published: Browser-Use + Gemini 3 Flash | 95.2% | 46.2 s | | |
| Published: human | 100% | 4.8 s | | |

Time runs from the opened page until the page reports success, with the start of Claude Code or Codex included. A round is one time that the planner thinks and then acts.

**These are no longer first tries.** The logs of the earlier runs were used to improve Ocellus and the instruction, and then the same 278 tasks ran again. So part of the gain belongs to these tasks. The check on tasks that nobody had looked at is below, and that is the number to expect for new work.

### The first runs, before the improvements

| | Passed | Average time | Rounds per task |
|---|---|---|---|
| Claude Opus 5.5, low | 277 of 278, 99.6% | 6.5 s | 2.06 |
| gpt-6.2-sol, low | 275 of 278, 98.9% | 5.9 s | 1.87 |
| gpt-6.2-sol, high | 274 of 278, 98.6% | 7.5 s | 1.88 |

- **Six of the eight fails were a password or PIN that GPT did not type.** That came from Ocellus: its own instruction told planners to let the user type passwords. Now a planner may type a password that the user gave it for this task, and never one that it found somewhere.
- **The other two were `tree_view-mantine-T07`**, once with each planner. The right file was clicked in the right folders, but on that page a click on a file also marks it as "opened" behind the scenes, and then the page's own check refuses it. A second click undoes that.
- The Claude run was on a rented RTX 5080, over the internet. The GPT runs and everything after were on a local PC (RTX 5070) in a Linux environment. So part of Claude's gain in time comes from the place, not from the improvements.
- Both first runs broke off once because of the test setup. Tasks that had not opened yet ran afterwards.

### What was improved

| What cost rounds or time | Now |
|---|---|
| The planner starts blind. Claude used a round only to look in 86 of 278 tasks | `ocellus shot now.jpg` makes the first picture, and it goes along with the task |
| Dragging a slider to a percentage: 0 of 14 right | The length of the bar is measured in the picture: 12 of 14 exactly right |
| A menu item further down in a menu that just opened | Ocellus scrolls that menu by itself |
| `scroll until` jumped over rows in small lists | It measures how far one turn of the wheel goes |
| Waiting 5 seconds for something that is not there | 2 seconds, if nothing on the screen moves |
| Extra pauses by the planner, 2.4 s per task with Claude | A pause of up to 2 seconds ends when the screen stands still |
| The planner stops after each menu, or says "done" too early | Clearer instructions, also in the test itself: no green bar means not done |

### On tasks that nobody had looked at

160 tasks drawn at random from the harder set (Core, 912 tasks), old against new on the same PC, both planners at low effort. The first 80 were for a halfway version and were studied too. The second 80 are the real check:

| Second 80 | Passed | Rounds per task | Average time | Median |
|---|---|---|---|---|
| Claude, old | 80 | 2.99 | 8.6 s | 8.1 s |
| **Claude, new** | **80** | **2.33** | **6.9 s** | **5.8 s** |
| GPT, old | 79 | 3.54 | 13.4 s without two stalls | 11.8 s |
| **GPT, new** | **80** | **2.90** | **11.9 s** | **9.2 s** |

Claude needed 1.7 s less per task (95% interval 0.8 to 2.6) and 0.66 rounds less (0.42 to 0.88), GPT 0.63 rounds less (0.18 to 1.08).

### Read this with care

- 278 of 278 means that the real rate on such tasks is above 98.7% with 97.5% certainty. It is not a proof of 100%.
- **These are whole systems, not Ocellus against Dexter alone.** The planner, the program around it, the instruction and the computer differ from those in the published results. Dexter wasn't run here, and the publication does not say exactly what its time includes.
- In the final GPT run five tasks stood still for more than five minutes, because OpenAI answered "model is at capacity". They passed, but they make the average 11.1 s; without them it is 5.1 s.
- **The planner points too.** In a step it can name a thing, which Ocellus then finds, or give a position that it read from the picture itself. On the second 80 unseen tasks Claude used a name for 44% of the places and GPT for 52%. In the first run of the 278 that was 67% and 70%, after the improvements 44% and 52%. So these numbers say little about how well Ocellus alone finds things.
- The first picture came with the task. In Claude Code that only happens if you add the picture yourself; otherwise the agent looks first, which costs one round.
- The new scrolling and the sliders were tested in a real browser on Linux. On Windows only the tests that touch nothing were run.
- The whole harder set was not run, only those 160 tasks.

Everything is in [test/componentbench](../test/componentbench): the scripts, and in `results/` every step of every task.

## On a real desktop

| | First version | Ocellus |
|---|---|---|
| Model file | 379 MB | 379 MB |
| Program | 1.4 MB | 1.9 MB |
| Memory (RAM) while loaded | 747 MB | about 415 MB, 720 MB for a moment while loading |
| Graphics memory, 1920 x 1080 | 795 MB | about 1,050 MB, with everything read beforehand |

### Finding controls

The new model alone was no better here than the first version: 44 against 47 of 70 controls. It mostly missed buttons that show only an icon, because their name is not on the screen to read.

Windows does know those names; programs give them for screen readers. Ocellus reads that list too, in about 60 ms, at the same time as the screen. The surer of the two wins: what the network sees, or the name in the list. When neither knows the thing, a 20% chance that it is missing is enough not to click.

This was tested with requests in normal speech ("dictate with my voice", "the cogwheel") on a real Windows screen, looking only. The third set was written before the last change and run once, so that is the number to go by:

| Third set | Without the list | With the list |
|---|---|---|
| Right | 17 of 29 | **24 of 30** |
| Wrong clicks | 3 | **1** |
| Clicks on 20 things that are not there | 4 | 3 |

(One button was out of sight during the first run.) On the two sets that were used to find mistakes, it is now 36 of 40 and 26 of 34, with 0 and 1 clicks on 20 missing things each.

- The sets are small, and all on one screen with one program in front.
- Programs that give no names, such as most games, gain nothing.
- Browsers and similar programs switch on their support for screen readers when the list is read. That can cost them a little memory and speed. `OCELLUS_NAMES=0` turns the list off.
- An agent also hears what the program calls the thing, when that differs from what it asked for. So it can notice that "the bluetooth icon" is called "Helium".
- Windows only. The benchmark numbers above are pictures without such a list and have not changed.

### Menus in windows that just opened (version 0.2.0)

Windows' color settings were opened with Win + R, and then the "Choose your mode" list, with real clicks. The old version clicked while the window was still sliding in.

| | List opened |
|---|---|
| Before | 1 of 4 |
| 0.2.0 | 7 of 7 |

## Limits

- **Wrong clicks.** In 12.9% of the test tasks it clicks the wrong thing. Dexter does that in 18.2%.
- **Missing things on real screens** still get a click now and then, see [above](#clicking-things-that-are-not-there).
- **Goals** still go less well than names. "Click the July button" is safer than "go to July".
- **It is not a chat model.** It points and says how sure it is. Planning is for Claude, GPT or a person.
- **English requests only.** The screen may be in any language.
- **NVIDIA only.** RTX 30 series or newer, with the normal driver.
- **Not while Valorant is open.** Its protection (Vanguard) may take this for cheating. Closing the game is not enough to unload the Vanguard driver, that takes a restart of the computer.
