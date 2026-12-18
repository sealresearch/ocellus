# How it works

1. **Request to steps.** A small tagger with 1.2 million parameters cuts the sentence into steps. Commands with a shortcut ("undo that", "reload the page") become keys, and searches on well-known sites go straight to the results.
2. **Screen to memory.** The network reads the screen once, at full sharpness up to 1920 x 1080, and skips the parts that are one even colour. What every layer made of the screen stays on the graphics card.
3. **Name to place.** Each question starts from that memory, so it costs a few milliseconds. The network points at a cell of 16 x 16 pixels, or at "not on this screen".
4. **Names from Windows.** Programs give their controls names for screen readers, also buttons that show only an icon. Ocellus reads that list at the same time as the screen, and the surer of the two wins. This isn't available on Linux.
5. **A second look.** When it's unsure, it reads the surroundings enlarged, then the whole screen, and takes the surest answer. Below 25% it doesn't click, but waits for the screen to change. If any look is at least 90% sure that the thing isn't there, it doesn't click either.

## Waiting between steps

There are no fixed pauses. A step begins as soon as its thing is on the screen.

- Something that only appeared during the wait has to stand still for 0.2 seconds first. A click on a window that's still sliding in is lost.
- A menu that didn't open is clicked once more. Only menus, because a second click on something like "Send" could do harm.
- After Win or Win + R it types only once the new window is in front.

## Code map

| File in `engine/src` | Purpose |
|---|---|
| `main.rs` | The command line and the requests from other programs |
| `mcp.rs` | The MCP server |
| `run.rs` | Carrying out steps: look, find, act, wait |
| `speech.rs`, `daily.rs` | Requests to steps; everyday commands |
| `find.rs` | From a name to a place, with the second look |
| `names.rs`, `called.rs` | The names that Windows knows, and how well they fit |
| `apps.rs`, `known.rs` | Known apps and their windows; tags |
| `net.rs`, `cuda.rs` | The network on the graphics card; talking to the NVIDIA driver |
| `file.rs`, `tok.rs` | The model file; the tokenizer |
| `desk.rs`, `desk_x11.rs` | Screen, mouse and keyboard on Windows and on Linux |
| `shot.rs` | Pictures for agents |

The GPU kernels are in `engine/kernels`. `engine/rtc.py` compiles `finder.cu` into `finder.ptx.z`, which becomes part of the program. `flash.xz` has the recurrence and attention kernels, which `training/pack.py` puts into `model.bin`.
