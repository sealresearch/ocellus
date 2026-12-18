# Usage

## Command line

| Command | Does |
|---|---|
| `ocellus "<request>"` | Does it |
| `ocellus plan "<request>"` | Only says the steps |
| `ocellus find "<thing>"` | Says where it is on the screen |
| `ocellus shot now.jpg` | Saves the screen as a picture for an agent |
| `ocellus bench` | Measures the speed on your card |
| `ocellus mcp` | Starts the MCP server |
| `ocellus` | Listens for requests, one per line |

| Option | Does |
|---|---|
| `--dry` | Finds everything, touches nothing |
| `--ready` | Reads the screen whenever it changes, so that answers come sooner |
| `--model <file>` | Uses another model file than the `model.bin` next to the program |
| `--device <n>`, `--screen <n>` | Picks the graphics card or the screen |

Requests are in English. The screen can be in any language: "the search field" finds one that says *Zoeken*.

Hold Esc or move the mouse to stop.

## MCP server

`ocellus mcp` works with any program that speaks MCP over stdio. The agent gets three tools:

| Tool | Does |
|---|---|
| `look` | Gives a picture of the screen, or of the part around one thing at full sharpness |
| `find` | Says where things are and how sure that is, or that they aren't there. Takes many at once |
| `do` | Does a list of steps and shows the screen afterwards. Stops at the first step that fails |

In place of a name, a step can have a position such as `614,340`.

An agent that gets the first picture together with the task is quicker, because it doesn't have to look first:

```sh
ocellus shot now.jpg
codex exec -i now.jpg -- "turn on dark mode in this window"
```

The model is loaded at the first call and leaves the graphics card after ten minutes without calls.

**Privacy.** Pictures of your screen go to the company whose model makes the plan. Close what it shouldn't see.

## From your own program

Start `ocellus` without a request and keep it running. It reads one request per line and answers with one line of JSON per step. A line is plain text or JSON:

| Line | Does |
|---|---|
| `{"look": true}` | Reads the screen already, for example when somebody starts to speak |
| `{"do": "click the second result"}` | Plans and does a request |
| `{"do": [{"do": "click", "what": "save"}]}` | Does steps in the form that `plan` gives |
| `{"plan": "..."}` | Gives the steps of a request |
| `{"find": "the save button"}` | Gives the place of a thing |
| `{"steps": [{"click": "save"}]}` | Turns an agent's steps into the form that `do` takes |
| `{"shot": true}` | Gives a picture of the screen |
| `{"tag": "render button", "at": [614, 340]}` | Tells what is at that place, to know it again |
| `{"know": [...]}` | Gives back things that were tagged before |
| `{"stop": true}` | Ends the request that's running |

An `"id"` in a request comes back in everything that's said about it.

These go with a list of steps:

| Option | Does |
|---|---|
| `"planned": true` | Gives up sooner on what isn't there, for an agent that can think of something else |
| `"hasty": true` | Does that for the first step only |
| `"more": true` | More steps follow in the next request, so don't wait after the last one |
| `"after": {step}` | The step that came just before, if this goes on where the last request ended |

## Environment variables

| Variable | Does |
|---|---|
| `OCELLUS_NAMES=0` | Doesn't read the names that programs give their controls |
