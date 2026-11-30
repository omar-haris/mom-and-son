<p align="center"><img src="assets/banner.svg" alt="mom-and-son: your AI agent cleans up after itself" width="100%"></p>

# mom-and-son

> A Claude Code skill that makes your agent clean up after itself.

Your agent starts a container, a dev server, an emulator. It says "done" and leaves them all running. Two days later
your laptop is hot and a forgotten virtual machine is holding 27 GB of memory.

With this skill, the agent puts its toys away.

## Install

```sh
git clone https://github.com/omar-haris/mom-and-son ~/.claude/skills/mom-and-son
python3 ~/.claude/skills/mom-and-son/scripts/mom.py install
```

Start a new session. That's all.

## What it does

- **Start of a session:** the agent sees what is already running, so it reuses it.
- **Before it says "done":** anything it started must be stopped, or kept with a reason you can read.
- **End of a session:** whatever it started and didn't keep is stopped.
- **Your own things are never touched.**

<p align="center"><img src="assets/demo.svg" alt="A terminal: the agent says the preview is ready, mom-and-son lists three things still running, the agent stops two and tells you the third is still up and how to stop it." width="100%"></p>

It sees Docker, Podman, Apple container, iOS simulators and Android emulators. Anything else is two lines of
config, described in [SKILL.md](SKILL.md).

One Python file, no dependencies, nothing leaves your computer.
Remove it with `mom.py uninstall`.

## License

[MIT](LICENSE)
