# Training

The model starts from [Holo-3.1-0.8B](https://huggingface.co/Hcompany/Holo-3.1-0.8B) by H Company, which is built on Qwen3.5-0.8B. It got a new output that points at a place on the screen, was trained further, and was rounded to 4 to 6 bits.

The shipped model was trained on rented graphics cards in four parts: 6,000 and 16,327 steps for the first version, then 3,000 and 4,450 with more kinds of pages, goals, calendars and missing things. In the last two, the weights were pulled back a little towards the first version all the time, so that it didn't forget.

## Data

| Script in `training/` | Makes |
|---|---|
| `fetch.py` | Training pictures from open data sets |
| `pages.py`, `goals.py`, `cal.py`, `shell.py` | Made-up web pages, apps, calendars and desktops where the name and place of everything is known |

`pages.py` needs Playwright with Chromium, icon sets in the folder `ICONS` and pictures in the folder `IMG`. These variables choose what it makes:

| Variable | Makes |
|---|---|
| `GOAL=1` | Whole web pages with goals, such as "to see what is in my cart" |
| `CAL=1` | Calendars and time slots |
| `DESK=1` | Desktops |
| `MIX` | Sets how often each kind of page comes up |

[NOTICE](../NOTICE) has the licences of all data, and `photos.csv` the author of every photo.

## The model

| Script in `training/` | Does |
|---|---|
| `data.py`, `net.py`, `train.py` | The questions, the network, the training |
| `gptq.py` | Rounds the weights so that the answers change as little as possible |
| `pack.py` | Puts everything into `model.bin` |
| `pod.sh`, `watch.sh` | Set up a rented machine, and pass finished data on to the training |

To make a `model.bin` from trained weights, after `gptq.py`:

```sh
python training/pack.py full.pt model.bin vision=5 layers=4 mlp=4 heads=6 \
    words=words.pt gptq=<output of gptq.py> speech=speech/tag.pt \
    tok=<tokenizer.json of Holo-3.1-0.8B>
```

Two files are too big for this repository:

- `full.pt` (1.7 GB) holds the trained weights. The same weights are public as `pytorch/model.safetensors` on the [model page](https://huggingface.co/Sealresearch/ocellus). To get `full.pt` from that file: `torch.save(safetensors.torch.load_file("model.safetensors"), "full.pt")`.
- `words.pt` (93 MB) holds the word table, already rounded. It's only in the local `weights/` folder, so keep it. Without `words=`, `pack.py` makes a new table from `full.pt`, but that rounds the words a second time and is slightly less exact.

## The part that understands requests

It's in `speech/` and was trained from nothing on made-up requests.

| File | Purpose |
|---|---|
| `synth.py`, `slots.json` | Makes the example requests |
| `train.py` | Trains the tagger |
| `tag.pt` | The trained tagger |
| `check.py` | Tests the finished program on the handwritten requests in the `.txt` files |

## Tests

```sh
cd engine
cargo test
```

The others need a model and a screen:

| In `test/` | Tests |
|---|---|
| `e2e.py`, `mcp_click.py` | Requests and MCP calls in a real Chromium on a virtual screen (Linux) |
| `mcp.py`, `mcp_gone.py` | The MCP server on this computer, touching nothing |
| `desktop.py`, `desktop.ps1` | Finding the controls on your own desktop, touching nothing |
| `componentbench/` | ComponentBench with Claude or GPT as the planner. `here.sh` runs it on one PC, `compare.py` puts results side by side |
