---
name: mom-and-son
description: Clean up after yourself. Use BEFORE starting anything that keeps running or takes up space (a script, background job, dev server, watcher, database, container, virtual machine, emulator, simulator, tunnel, scheduled job, cloud machine, big temp folder), and again BEFORE saying a task is done, paused or handed back. Keeps a record of what was started and why, stops what is no longer needed, and tells the user what is still running. Also use to set up the cleanup hooks, or when the user says the computer is slow, hot, loud or low on battery.
---

# Mom and son

A son who leaves his toys all over the house has a mom who picks them up. Be the son who puts them away himself.

Everything you start on someone's computer costs them memory, processor time, battery and disk for as long as it runs.
A virtual machine left idle is not "ready for later". It is a mess the user has to find and clean.

This is a way of working, not a tool. It applies on every operating system, to every tool, with whatever the machine
already has. Never install something just to clean up.

## What counts

Anything that is still there after your command returns:
- **Processes:** scripts, dev servers, watchers, build daemons, background jobs, anything started with `&`, `nohup`,
  a detached terminal or a "run in background" option, and the children they leave behind when they die.
- **Machines:** containers, virtual machines, emulators, simulators, local clusters.
- **Connections:** tunnels, port forwards, open ports, remote sessions.
- **Things that start again by themselves:** scheduled jobs, services, login items.
- **Things that cost money or space:** cloud machines, big temp folders, downloads, caches you created.

## The five habits

1. **Look before you start.** See what is already running. Reuse it. Never start a second copy.
2. **Take the smallest thing that does the job.** One container, not three. A static preview, not a full dev stack.
   Do not start a machine to do something a file read can answer. Give it only the memory and processors it needs.
3. **Write it down when you start it.** What it is, why, and the command that stops it.
4. **Put it away when you stop needing it.** Not at the end of the day: at the end of the need. Finished the build?
   Stop the build machine. Switching to another project? Stop the first one's servers. Waiting for the user? Stop
   everything they are not looking at.
5. **Say what you left.** If something must stay up for the very next step, keep it on purpose with a reason, and end
   your message with one line: what is still running, why, and how to stop it. If nothing is running, say that.

Clean up when the task is finished or you are about to say it is, when you are blocked and waiting for the user, when
you move to another task or project, and when a build, test run, subagent or background job has ended.

## Use what the machine has

Think about where you are and pick the tools that are there. Some that usually are:

| To find | macOS, Linux | Windows |
|---|---|---|
| processes you started | `ps`, `pgrep`, `jobs`, `/proc` | `Get-Process`, `Get-CimInstance Win32_Process`, `tasklist` |
| what holds a port | `lsof -i`, `ss -ltnp`, `netstat` | `Get-NetTCPConnection`, `netstat -ano` |
| to stop one and its children | `kill`, then `kill -9` only if it ignores you | `Stop-Process`, `taskkill /T` |
| machines | the tool that started them (`docker ps`, `podman ps`, `vagrant status`, `adb devices`, ...) | the same |
| jobs that restart | `crontab -l`, `systemctl --user`, `launchctl list` | `Get-ScheduledTask` |

Before you say "done", check for strays, not only for what you remember: look for processes whose parent is your
shell or that were orphaned from it, and for ports you opened. A child can outlive the command that started it.

## The helper (optional)

`scripts/mom.py` sits next to this file and makes the habits automatic. It needs Python 3 and nothing else. **If
Python 3 is not on the machine, do not install it.** Follow the habits by hand and keep the record in a plain text
file, one line per thing: when, what, why, how to stop it.

With the helper and its hooks:
- **Session start:** you are shown what is already running, so you reuse it.
- **Every command you run** is quietly marked, so anything it leaves behind is known to be yours: a script, a server,
  a job that outlived its shell. No list of supported tools is needed for this.
- **When you try to finish:** if something this session started is still running and was not kept, you are held once
  and asked to tidy or keep it.
- **Session end:** whatever this session started and did not keep is stopped. Apps with a window are only reported.

| Command | What it does |
|---|---|
| `mom.py status` | What is running now, who started it, how big it is, what is kept and why |
| `mom.py tidy <name> [<name>...]` | Stop it (for a process: the whole tree, politely first) |
| `mom.py tidy --idle 3` | Stop everything an agent started that has sat unused for 3 hours |
| `mom.py keep <name> --why "<reason>"` | Leave it running on purpose. The reason is shown to the user and expires after a few idle hours |
| `mom.py note <name> --stop "<command>" --why "<reason>" [--check "<command>"]` | Write down something the helper cannot see |
| `mom.py done <name>` | Forget a note after you stopped the thing yourself |
| `mom.py install` / `uninstall` | Add or remove the hooks |

What the helper sees by itself: every process started by your commands (macOS and Linux), plus Docker, Podman, Apple
`container`, iOS simulators and Android emulators. What it cannot see, you note by hand: things on another machine,
cloud resources, scheduled jobs, things started by a background service on your behalf (add a probe for those, below),
and on macOS a program that detaches into its own session. On Windows it tracks machines and notes, not processes.

A full history is written to `~/.claude/mom-and-son/history.log`.

## Setting it up (once, when asked or when the hooks are missing)

1. Find out what the machine has. If Python 3 is there, run `mom.py install`. It adds four hooks to
   `~/.claude/settings.json`, keeps the other hooks that are there, and saves a copy of the old file next to it.
   Tell the user the hooks start working in new sessions.
2. If Python 3 is not there, add one reminder hook with the shell that is there, and work by hand. For a POSIX shell,
   a `SessionStart` command hook:
   ```sh
   echo '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"mom-and-son: keep a list of everything you start. Before you say done, stop each one or tell the user why it stays and how to stop it."}}'
   ```
3. Ask yourself what this machine runs through a background service that nothing above will notice: a company VM
   tool, a custom sandbox script, a local cluster. Add a probe for each to `~/.claude/mom-and-son/config.json`:
   ```json
   {
     "probes": [
       { "kind": "vm", "list": "mytool list --running --names", "stop": "mytool stop {name}" }
     ],
     "ignore": ["^docker:my-own-database$", "^process:.*gradle"],
     "keep_hours": 3,
     "stop_on_exit": true
   }
   ```
   `list` prints one name per line. `ignore` is for things the user runs all the time and never wants touched.
4. Run `mom.py status` and check the list matches what is really running.

## Rules

- **Only stop what an agent started.** Things that were already running when the session began belong to the user.
  Report them, never stop them without being asked.
- **Never stop by name pattern** (`pkill node`, `killall`, "stop all containers"). Stop the one thing on record.
- **If it is not yours, say so**: `mom.py keep <name> --why "not mine: the user's database"`.
- **A "keep" needs a real reason** that names the next step. "Might be useful later" is not one.
- **Temp files count.** Delete scratch folders, test output and downloads you made when the task ends.
- **Remote things count more.** A cloud machine keeps charging money after the session is gone. Note it the moment
  you create it, with the command that deletes it.
- **Brief every helper.** When you start a subagent, tell it to stop and delete what it creates.
