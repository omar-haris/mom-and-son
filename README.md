<p align="center"><img src="assets/banner.svg" alt="mom-and-son: your AI agent cleans up after itself. Without it, processor and memory stay busy after the agent says done. With it, they fall back to idle." width="100%"></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-7C83FF" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Claude%20Code-skill-7C83FF" alt="Claude Code skill">
  <img src="https://img.shields.io/badge/installs-nothing-4ADE80" alt="Installs nothing">
  <a href="https://github.com/omar-haris/mom-and-son/stargazers"><img src="https://img.shields.io/github/stars/omar-haris/mom-and-son?style=flat&color=F5B841" alt="GitHub stars"></a>
</p>

# mom-and-son

> A Claude Code skill that makes your agent clean up after itself.

Your agent starts a dev server, a script in the background, a container, an emulator. It says "done" and leaves
them all running. Hours later your laptop is hot, the fan is loud, the battery is low, and you have no idea why.

With this skill, the agent puts its toys away.

## Install

```sh
git clone https://github.com/omar-haris/mom-and-son ~/.claude/skills/mom-and-son
```

Then tell Claude Code: **set up mom-and-son**. It adds the cleanup hooks with what your computer already has, and
they work from the next session. That's all.

## How it works

<p align="center"><img src="assets/how-it-works.svg" alt="One Claude Code session, four moments. Session starts: the agent is shown what is already running. A command runs: it is marked, so whatever it leaves behind is known to be the agent's. The agent says done: it is held once until it stops what it started or keeps it with a reason. Session ends: whatever it started and did not keep is stopped. Anything that was running before the session is never touched." width="100%"></p>

## What you see

<p align="center"><img src="assets/demo.svg" alt="A terminal: the agent says the preview is ready, mom-and-son lists three things still running, the agent stops two and tells you the third is still up and how to stop it." width="100%"></p>

## What it covers

Anything the agent leaves behind: scripts, servers, watchers, background jobs, orphaned processes, containers,
virtual machines, emulators, tunnels. It is not tied to one tool or one operating system. The agent works with what
your machine has, and where Python 3 is present a small helper tracks every command for it. Details are in
[SKILL.md](SKILL.md).

Nothing is installed and nothing leaves your computer.

## License

[MIT](LICENSE)
