<p align="center"><img src="assets/banner.svg" alt="mom-and-son: your AI agent cleans up after itself. Without it, processor and memory stay busy after the agent says done. With it, they fall back to idle." width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-7C83FF" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Claude%20Code-skill-7C83FF" alt="Claude Code skill">
  <img src="https://img.shields.io/badge/python-3-3776AB?logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/dependencies-none-4ADE80" alt="No dependencies">
  <a href="https://github.com/omar-haris/mom-and-son/stargazers"><img src="https://img.shields.io/github/stars/omar-haris/mom-and-son?style=flat&color=F5B841" alt="GitHub stars"></a>
</p>

# mom-and-son

> A Claude Code skill that makes your agent clean up after itself.

Your agent starts a container, a dev server, an emulator. It says "done" and leaves them all running. Hours later
your laptop is hot, the fan is loud, the battery is low, and you have no idea why.

With this skill, the agent puts its toys away.

## Install

```sh
git clone https://github.com/omar-haris/mom-and-son ~/.claude/skills/mom-and-son
python3 ~/.claude/skills/mom-and-son/scripts/mom.py install
```

Start a new session. That's all.

## How it works

<p align="center"><img src="assets/how-it-works.svg" alt="One Claude Code session, four moments. Session starts: the agent is shown what is already running. A command runs: what the agent just used is marked. The agent says done: it is held once until it stops what it started or keeps it with a reason. Session ends: whatever it started and did not keep is stopped. Anything that was running before the session is never touched." width="100%"></p>

## What you see

<p align="center"><img src="assets/demo.svg" alt="A terminal: the agent says the preview is ready, mom-and-son lists three things still running, the agent stops two and tells you the third is still up and how to stop it." width="100%"></p>

It sees Docker, Podman, Apple container, iOS simulators and Android emulators. Anything else is two lines of
config, described in [SKILL.md](SKILL.md).

One Python file, nothing leaves your computer. Remove it with `mom.py uninstall`.

## License

[MIT](LICENSE)
