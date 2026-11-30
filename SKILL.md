---
name: mom-and-son
description: Clean up after yourself. Use BEFORE starting anything that keeps running or takes up space (a container, virtual machine, dev server, database, emulator, simulator, tunnel, watcher, background job, cloud machine, big temp folder), and again BEFORE saying a task is done, paused or handed back. Keeps a record of what was started and why, stops what is no longer needed, and tells the user what is still running. Also use to set up the cleanup hooks, or when the user says the computer is slow, hot, loud or low on battery.
---

# Mom and son

A son who leaves his toys all over the house has a mom who picks them up. Be the son who puts them away himself.

Everything you start on someone's computer costs them memory, processor time, battery and disk for as long as it runs.
A virtual machine left idle for two days is not "ready for later". It is a mess the user has to find and clean.

## The five habits

1. **Look before you start.** Check what is already running (`mom.py status`). Reuse it. Never start a second copy.
2. **Take the smallest thing that does the job.** One container, not three. A static preview, not a full dev stack.
   Do not start a machine to do something a file read can answer. Give it only the memory and processors it needs.
3. **Write it down when you start it.** What it is, why, and the command that stops it. The hooks record most things
   for you. Anything they cannot see, such as a remote server, a cloud machine or a background job, you note by hand
   (`mom.py note`).
4. **Put it away when you stop needing it.** Not at the end of the day: at the end of the need. Finished the build?
   Stop the build machine. Switching to another project? Stop the first one's servers. Waiting for the user? Stop
   everything they are not looking at.
5. **Say what you left.** If something must stay up for the very next step, keep it on purpose with a reason
   (`mom.py keep`), and end your message with one line: what is still running, why, and how to stop it. If nothing
   is running, you can say that too.

## When "done" means clean up

Clean up when any of these is true:
- the task is finished, or you are about to tell the user it is;
- you are blocked and waiting for the user;
- you are moving to a different task or project;
- a build, test run or check has ended and its machine has nothing left to do;
- a subagent or background job you started has finished.

## The commands

`scripts/mom.py` sits next to this file. It needs Python 3 and nothing else. Run it with the full path.

| Command | What it does |
|---|---|
| `mom.py status` | What is running now, who started it, when it was last used, what is kept and why |
| `mom.py note <name> --stop "<command>" --why "<reason>" [--check "<command>"]` | Write down something the hooks cannot see |
| `mom.py keep <name> --why "<reason>"` | Leave it running on purpose. The reason is shown to the user and expires after a few idle hours |
| `mom.py tidy <name> [<name>...]` | Stop it with the command on record |
| `mom.py tidy --idle 3` | Stop everything an agent started that has sat unused for 3 hours |
| `mom.py done <name>` | Forget a note after you stopped the thing yourself |
| `mom.py install` / `uninstall` | Add or remove the hooks |

## The hooks

With the hooks installed, the habits do not depend on your memory:

- **Session start**: you are shown what is already running, so you reuse it and do not start it twice.
- **After each shell command**: the thing you just used is marked as used.
- **When you try to finish**: if something this session started is still running and was not kept, you are stopped
  once and asked to tidy or keep it.
- **Session end**: whatever this session started and did not keep is stopped.

A full history is written to `~/.claude/mom-and-son/history.log`.

## Setting it up (do this once, when asked or when the hooks are missing)

1. Run `mom.py status`. If it works, the tool is ready.
2. Run `mom.py install`. It adds four hooks to `~/.claude/settings.json`, keeps the other hooks that are there,
   and saves a copy of the old file next to it. Tell the user the hooks start working in new sessions.
3. Ask yourself what this machine runs that the built-in probes do not know: a company VM tool, a custom sandbox
   script, a local cluster. Add a probe for each to `~/.claude/mom-and-son/config.json`:
   ```json
   {
     "probes": [
       { "kind": "vm", "list": "mytool list --running --names", "stop": "mytool stop {name}" }
     ],
     "ignore": ["^docker:my-own-database$"],
     "keep_hours": 3,
     "stop_on_exit": true
   }
   ```
   `list` prints one name per line. `ignore` is for things the user runs all the time and never wants touched.
4. Run `mom.py status` again and check the list matches what is really running.

Built-in probes, each used only when its tool is installed: Docker, Podman, Apple `container`, iOS simulators,
Android emulators.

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
