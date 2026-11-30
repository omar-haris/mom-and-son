<p align="center"><img src="assets/banner.svg" alt="Left: a boy walks away from toy blocks scattered on the floor, each one a program left running. Right: the blocks are put away on a shelf, one is kept on purpose, and mom holds a checklist." width="100%"></p>

# Mom and son

**A skill that makes your AI coding agent clean up after itself.**

You ask your agent to build something. It starts a container, a dev server, an emulator, maybe a tunnel so you can
look at the result. The work gets done. The agent says "done!" and moves on.

Two days later your laptop is hot, the fan is loud and the battery is gone by lunch. You open the process list and
find a virtual machine holding 27 GB of memory that nobody has touched since Tuesday.

The agent was the son who leaves his toys all over the house. You were the mom who picks them up.

This skill teaches the son to put his toys away, and gives him a mom who checks.

## What it does

- **Remembers what was started.** Every container, virtual machine, simulator and emulator the agent starts is
  written down, with the time, the reason and the command that stops it.
- **Stops the agent at the door.** When the agent tries to finish while something it started is still running, it is
  told: stop it, or keep it and say why.
- **Tells you what is left.** If something has to stay up, such as a preview you are about to look at, the agent
  keeps it on purpose and tells you what it is and how to stop it.
- **Cleans up when the session ends.** Whatever the agent started and did not keep is stopped for you.
- **Shows the next session what is already there.** So it reuses the running server and does not start a second one.
- **Never touches your things.** What was running before the agent arrived is yours. It is listed, never stopped.

<p align="center"><img src="assets/how-it-works.svg" alt="Four steps: the session starts and the agent sees what is already running; while it works, everything it starts is written down; when it says done, it must tidy or keep each thing; when the session ends, what is left is stopped." width="100%"></p>

## Install

You need [Claude Code](https://claude.com/claude-code) and Python 3. Nothing else is installed.

```sh
git clone https://github.com/omar-haris/mom-and-son ~/.claude/skills/mom-and-son
python3 ~/.claude/skills/mom-and-son/scripts/mom.py install
```

The second line adds four small hooks to `~/.claude/settings.json`. Your other hooks stay as they are, and a copy of
the old file is saved next to it. Start a new session and it is working.

You can also clone it and say to your agent: *"set up mom and son"*. The skill tells it what to do.

To remove it: `python3 ~/.claude/skills/mom-and-son/scripts/mom.py uninstall`, then delete the folder.

## What it looks like

When the agent tries to finish and has left something running, it gets this instead:

```text
mom-and-son: before you finish, tidy up. Still running because of this session:
  - docker:api-test   started by this session, last used 40 min ago
      stop: docker stop api-test
For each one, either stop it now or, if the very next step needs it, keep it and say why.
Then tell the user in one line what is still running and the command that stops it.
```

And you can look at any time:

```text
$ python3 ~/.claude/skills/mom-and-son/scripts/mom.py status
Running now:
  - docker:web-preview   started by this session, last used 5 min ago   kept: you are reviewing the page
      stop: docker stop web-preview
  - docker:postgres      was already running, not started by the agent, last used 2 days ago
      stop: docker stop postgres
```

## Commands

| Command | What it does |
|---|---|
| `mom.py status` | What is running, who started it, when it was last used |
| `mom.py tidy <name>` | Stop it |
| `mom.py tidy --idle 3` | Stop everything an agent started and has not used for 3 hours |
| `mom.py keep <name> --why "..."` | Leave it running on purpose |
| `mom.py note <name> --stop "..." --why "..."` | Write down something the tool cannot see by itself |
| `mom.py done <name>` | Forget a note |
| `mom.py install` / `uninstall` | Add or remove the hooks |

## What it can see

Out of the box, when the tool is installed on your machine: **Docker**, **Podman**, **Apple container**,
**iOS simulators** and **Android emulators**.

Anything else takes two lines in `~/.claude/mom-and-son/config.json`: one command that lists what is running, and one
that stops it.

```json
{
  "probes": [
    { "kind": "vm", "list": "mytool list --running --names", "stop": "mytool stop {name}" }
  ],
  "ignore": ["^docker:postgres$"],
  "keep_hours": 3,
  "stop_on_exit": true
}
```

- `ignore`: things you run all the time and never want mentioned.
- `keep_hours`: how long a "keep" lasts after the thing was last used. After that the agent is asked again.
- `stop_on_exit`: set to `false` if you only want reminders and no automatic stopping.

Things that live somewhere else, such as a cloud machine or a server the agent started over SSH, cannot be seen from
your computer. The skill tells the agent to write those down by hand the moment it creates them.

## Good to know

- **It is one Python file** with no dependencies. Read it before you trust it: [`scripts/mom.py`](scripts/mom.py).
- **Everything stays on your computer.** The record is a small JSON file and a plain-text history in
  `~/.claude/mom-and-son/`. Nothing is sent anywhere.
- **It only stops what an agent started.** If two sessions run at the same time and you start something yourself in
  the middle, the agent may think it is its own. It is reminded about it before anything is stopped, and you can add
  your own things to `ignore`.
- **Written for macOS, Linux and Windows.** It has been used on macOS so far. If something is off on your system,
  please open an issue.

## Why the name

Because that is what it feels like. One of you makes the mess, the other one cleans it. This skill is for agents who
want to be the kind of son who does not need to be told twice.

## License

[MIT](LICENSE)
