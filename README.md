# Ocellus

A small model and program for using a computer by voice or by AI agent. It finds the things you name on the screen, then clicks, types, scrolls and drags.

An ocellus is the small, simple eye of an insect.

| | |
|---|---|
| Right target on 2,579 simulated tasks | 83.0% |
| From request to decision, with the screen already read | 3.4 ms on average, on an RTX 5070 |
| Model | 379 MB, 0.86 billion parameters |
| Program | 2 MB, needs only the normal NVIDIA driver |

With Claude Opus 5.5 as the planner it passed 278 of 278 ComponentBench tasks, after tuning on those same tasks. [Results](docs/results.md) has the first runs, the tasks it hadn't seen and the limits.

## Requirements

- Windows, or Linux with X11
- An NVIDIA RTX 30 series card or newer, with its normal driver
- Rust, only to build the program yourself

## Getting started

1. Download the program for your system from [Releases](https://github.com/sealresearch/ocellus/releases/latest), or build it:

   ```sh
   cd engine
   cargo build --release
   ```

2. Download `model.bin` from [Hugging Face](https://huggingface.co/Sealresearch/ocellus) and put it next to the program.

Then:

```sh
ocellus find "the search field"          # where is it? Touches nothing
ocellus plan "click save and go back"    # only say the steps
ocellus "open a new tab and go to youtube"
```

Hold Esc or move the mouse to stop it.

**Don't run it while VALORANT or another game with strict anti-cheat is open.** It takes pictures of the screen and moves the mouse, which can look like cheating.

### With an AI agent

Ocellus is also an MCP server: the agent plans, Ocellus finds and clicks. For Claude Code:

```sh
claude mcp add ocellus --scope user -- C:\path\to\ocellus.exe mcp
```

## Documentation

| Page | About |
|---|---|
| [Usage](docs/usage.md) | Commands, the MCP server, using it from your own program |
| [How it works](docs/how-it-works.md) | From a sentence to a click, code map |
| [Results](docs/results.md) | Benchmarks, how they were measured, limits |
| [Training](docs/training.md) | Data, training, and packing the weights into `model.bin` |

## Layout

| Folder | Contents |
|---|---|
| `engine/` | The program, in Rust, with its GPU kernels |
| `training/` | The network, the data and the training |
| `speech/` | The part that turns a sentence into steps |
| `test/` | Tests in a real browser, over MCP and on a real desktop, and the ComponentBench runs |

## Versions

This is 0.2.0. It adds opening known apps by their Windows id, tags, and steps as JSON. [Kittiwake](https://github.com/sealresearch/kittiwake) uses this version. The model is the same as in 0.1.0.

`model.bin` and the weights from before rounding are too big for git and aren't in this repository.

## Licence

[Apache-2.0](LICENSE). [NOTICE](NOTICE) lists the model it started from, the training data and everything else by others.
