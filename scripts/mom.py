#!/usr/bin/env python3
"""mom-and-son: remember what an AI coding agent left running, and tidy it up.

One file, standard library only. The skill works without it; this file makes the habits automatic where Python 3
is already on the machine. It works two ways:
  * as a command the agent runs:   mom.py status | note | keep | tidy | done | install | uninstall
  * as a hook the agent's host runs:   mom.py hook   (reads the hook's JSON on stdin)

State lives in ~/.claude/mom-and-son/ (override with MOM_AND_SON_HOME):
  state.json    what is running, who started it, when it was last used, what was kept and why
  config.json   optional: your own probes, things to ignore, time limits
  history.log   one line for every start, keep, stop and reminder
  shells/       one file per session: the shells its commands ran in (how leftover processes are recognised)
"""
import argparse
import datetime
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HOME = os.environ.get("MOM_AND_SON_HOME") or os.path.join(os.path.expanduser("~"), ".claude", "mom-and-son")
STATE, CONFIG, LOG, SHELLS = (os.path.join(HOME, n) for n in ("state.json", "config.json", "history.log", "shells"))
MARK = "MOM_AND_SON_SESSION"   # set in every command the agent runs, so what it starts can be recognised later
PROCS = {}                     # filled by live(): what we know about each leftover process
DEFAULTS = {
    "keep_hours": 3,        # a "keep" lasts this long after the thing was last used, then mom asks again
    "stop_on_exit": True,   # when a session ends, stop what it started and did not keep
    "ignore": [],           # regular expressions; matching ids are never tracked (your own always-on things)
    "disable": [],          # built-in probes to switch off, by kind: process, docker, podman, container, simulator, emulator
    "probes": [],           # your own: {"kind": "vm", "list": "<command, one name per line>", "stop": "<command with {name}>"}
}
ME = os.path.abspath(__file__)


# ---------------------------------------------------------------- small helpers
def now():
    return time.time()


def run(cmd, timeout=8):
    """Run a command quietly. Returns (ok, stdout)."""
    try:
        r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout
    except Exception:
        return False, ""


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(path, data, tidy_keys=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1 if tidy_keys else 2, sort_keys=tidy_keys, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def log(event, rid="", detail=""):
    os.makedirs(HOME, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{stamp}\t{event}\t{rid}\t{detail}\n")


def config():
    return {**DEFAULTS, **load(CONFIG, {})}


def state():
    s = load(STATE, {})
    s.setdefault("things", {})    # id -> {first, used, owner, users{sid: t}, keep{why, at}, stop}
    s.setdefault("notes", {})     # id -> {stop, check, why}   things only the agent knows about
    s.setdefault("sessions", {})  # sid -> {start, seen, ended, asked}
    return s


def ago(t):
    m = max(0, int((now() - t) / 60))
    return f"{m} min" if m < 90 else f"{m // 60} h" if m < 2880 else f"{m // 1440} days"


# ---------------------------------------------------------------- processes the agent's commands left behind
def processes():
    """Every process on the machine: pid -> {ppid, pgid, uid, rss (KB), start (epoch), stat, cmd}. Empty if we cannot look."""
    out = {}
    if os.path.exists("/proc/stat") and os.path.isdir("/proc/self"):          # Linux: read /proc, no tool needed
        try:
            with open("/proc/stat") as f:
                boot = next(int(line.split()[1]) for line in f if line.startswith("btime"))
            tick, page = os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE") // 1024
        except Exception:
            return out
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            try:
                with open(f"/proc/{name}/stat") as f:
                    rest = f.read().rsplit(")", 1)[1].split()
                with open(f"/proc/{name}/cmdline", "rb") as f:
                    cmd = f.read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
                out[int(name)] = {"ppid": int(rest[1]), "pgid": int(rest[2]), "uid": os.stat(f"/proc/{name}").st_uid,
                                  "rss": int(rest[21]) * page, "start": boot + int(rest[19]) / tick, "stat": rest[0], "cmd": cmd}
            except Exception:
                continue
        return out
    if os.name != "posix" or not shutil.which("ps"):
        return out
    try:
        text = subprocess.run(["ps", "-axo", "pid=,ppid=,pgid=,uid=,rss=,stat=,lstart=,command="], capture_output=True,
                              text=True, timeout=8, env={**os.environ, "LC_ALL": "C"}).stdout
    except Exception:
        return out
    for line in text.splitlines():
        f = line.split(None, 11)
        try:
            start = time.mktime(time.strptime(" ".join(f[6:11]), "%a %b %d %H:%M:%S %Y"))
            out[int(f[0])] = {"ppid": int(f[1]), "pgid": int(f[2]), "uid": int(f[3]), "rss": int(f[4]), "start": start,
                              "stat": f[5], "cmd": f[11] if len(f) > 11 else ""}
        except Exception:
            continue
    return out


def tracked(procs):
    """(pid -> session id, parent -> children) for every process an agent session started and that is still here.

    Three signs, any one is enough: it runs in a shell the session's commands ran in (or in that shell's process
    group, which is how a job that outlived its shell is found), it carries the session mark in its environment
    (readable on Linux), or its parent is such a process."""
    shells, owner = {}, {}
    for sid in (os.listdir(SHELLS) if os.path.isdir(SHELLS) else []):
        try:
            with open(os.path.join(SHELLS, sid)) as f:
                for line in f:
                    pid, at = line.split()[:2]
                    shells[int(pid)] = (sid, float(at))
        except Exception:
            continue
    mark = re.compile((MARK + "=([A-Za-z0-9_-]+)").encode())
    for pid, p in procs.items():
        for key in (pid, p["pgid"]):
            hit, leader = shells.get(key), procs.get(key)
            if hit and not (leader and leader["start"] > hit[1] + 3):    # else that number now belongs to a newer process
                owner[pid] = hit[0]
                break
        if p["uid"] == os.getuid() and os.path.isdir("/proc/self"):
            try:
                with open(f"/proc/{pid}/environ", "rb") as f:
                    m = mark.search(f.read())
                if m:
                    owner[pid] = m.group(1).decode()
            except Exception:
                pass
    kids = {}
    for pid, p in procs.items():
        kids.setdefault(p["ppid"], []).append(pid)
    queue = list(owner)
    while queue:
        pid = queue.pop()
        for kid in kids.get(pid, []):
            if kid not in owner:
                owner[kid] = owner[pid]
                queue.append(kid)
    return owner, kids


def subtree(pid, kids):
    found, queue = [], [pid]
    while queue:
        pid = queue.pop(0)
        if pid not in found:
            found.append(pid)
            queue.extend(kids.get(pid, []))
    return found


def ancestors(procs):
    chain, pid = [], os.getpid()
    while pid in procs and pid not in chain:
        chain.append(pid)
        pid = procs[pid]["ppid"]
    return chain


def listening():
    """pid -> set of TCP ports it listens on, when lsof or ss is on the machine."""
    ports = {}
    if shutil.which("lsof"):
        pid = None
        for line in run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-Fpn"], timeout=5)[1].splitlines():
            if line.startswith("p") and line[1:].isdigit():
                pid = int(line[1:])
            elif line.startswith("n") and pid and line.rsplit(":", 1)[-1].isdigit():
                ports.setdefault(pid, set()).add(int(line.rsplit(":", 1)[-1]))
    elif shutil.which("ss"):
        for line in run(["ss", "-H", "-ltnp"], timeout=5)[1].splitlines():
            cols = line.split()
            port = cols[3].rsplit(":", 1)[-1] if len(cols) > 3 else ""
            for pid in re.findall(r"pid=(\d+)", line):
                if port.isdigit():
                    ports.setdefault(int(pid), set()).add(int(port))
    return ports


def leftovers():
    """Process trees an agent session started that are still running: id -> what we know about it."""
    procs = processes()
    owner, kids = tracked(procs) if procs else ({}, {})
    skip = set(ancestors(procs))
    parent = procs.get(os.getpid(), {}).get("ppid")
    if "hook" not in sys.argv[1:2] and parent in owner:      # run by the agent: the command it is part of is not a leftover
        skip.update(subtree(parent, kids))
    roots = [pid for pid in owner if pid not in skip and not procs[pid]["stat"].startswith("Z")
             and (procs[pid]["ppid"] not in owner or procs[pid]["ppid"] in skip)]
    ports, found = (listening() if roots else {}), {}
    for root in sorted(roots):
        tree = [p for p in subtree(root, kids) if p in procs and p not in skip]
        parts = procs[root]["cmd"].split(None, 1) or ["?"]
        name = " ".join([os.path.basename(parts[0])] + parts[1:])
        open_ports = sorted(set().union(*(ports.get(p, set()) for p in tree)))
        size = sum(procs[p]["rss"] for p in tree) // 1024
        info = [f"running {ago(procs[root]['start'])}", f"{size} MB"]
        if len(tree) > 1:
            info.append(f"{len(tree)} processes")
        if open_ports:
            info.append("port " + ", ".join(map(str, open_ports)))
        found[f"process:{root}"] = {
            "owner": owner[root], "born": procs[root]["start"], "info": ", ".join(info),
            "name": name if len(name) <= 60 else name[:57] + "...", "cmd": procs[root]["cmd"],
            "app": any(".app/Contents/MacOS/" in procs[p]["cmd"] for p in tree), "stop": f"{command()} end {root}"}
    return found


def end(root):
    """Stop one leftover process and everything it started: ask first, force after five seconds."""
    procs = processes()
    owner, kids = tracked(procs)
    if root not in owner:
        sys.exit(f"mom: process {root} was not started by an agent session. Not touching it.")
    mine = set(ancestors(procs))
    tree = {p: procs[p]["start"] for p in subtree(root, kids) if p in procs and p not in mine}
    alive = lambda now_: [p for p, born in tree.items() if p in now_ and now_[p]["start"] == born
                          and not now_[p]["stat"].startswith("Z")]
    for sig in (signal.SIGTERM, getattr(signal, "SIGKILL", signal.SIGTERM)):
        for pid in reversed(alive(processes())):
            try:
                os.kill(pid, sig)
            except OSError:
                pass
        for _ in range(25):
            time.sleep(0.2)
            if not alive(processes()):
                return True
    return False


# ---------------------------------------------------------------- probes: what is running right now
def probe_names(binary, cmd, pick):
    if not shutil.which(binary):
        return []
    ok, out = run(cmd)
    return [n for n in (pick(line) for line in out.splitlines()) if n] if ok else []


def builtin_probes():
    """kind -> list of (name, stop command). Each probe is skipped when its tool is not installed."""
    found = {}
    for engine in ("docker", "podman"):
        found[engine] = [(n, f"{engine} stop {shlex.quote(n)}")
                         for n in probe_names(engine, [engine, "ps", "--format", "{{.Names}}"], str.strip)]
    rows = probe_names("container", ["container", "ls"], lambda l: l.split()[0] if l.split() else "")
    found["container"] = [(n, f"container stop {shlex.quote(n)}") for n in rows[1:]]
    sims = probe_names("xcrun", ["xcrun", "simctl", "list", "devices", "booted"],
                       lambda l: re.search(r"^\s+(.+?) \(([0-9A-Fa-f-]{36})\) \(Booted\)", l))
    found["simulator"] = [(m.group(1), f"xcrun simctl shutdown {m.group(2)}") for m in sims]
    emus = probe_names("adb", ["adb", "devices"], lambda l: l.split()[0] if l.startswith("emulator-") else "")
    found["emulator"] = [(n, f"adb -s {n} emu kill") for n in emus]
    return found


def live(cfg, st):
    """Everything running now: id -> stop command."""
    out = {}
    for kind, rows in builtin_probes().items():
        if kind not in cfg["disable"]:
            out.update({f"{kind}:{name}": stop for name, stop in rows})
    for p in cfg["probes"]:
        ok, text = run(p.get("list", ""))
        for name in (text.split("\n") if ok else []):
            if name.strip():
                out[f"{p.get('kind', 'thing')}:{name.strip()}"] = p.get("stop", "").replace("{name}", name.strip())
    for rid, note in list(st["notes"].items()):
        if note.get("check") and not run(note["check"])[0]:
            del st["notes"][rid]          # it is gone; forget the note
            log("gone", rid)
        else:
            out[rid] = note.get("stop", "")
    PROCS.clear()
    if "process" not in cfg["disable"]:
        PROCS.update(leftovers())
        out.update({rid: p["stop"] for rid, p in PROCS.items()})
    ignore = [re.compile(x) for x in cfg["ignore"]]
    seen_as = lambda rid: (rid, "process:" + PROCS[rid]["cmd"]) if rid in PROCS else (rid,)
    return {rid: stop for rid, stop in out.items() if not any(x.search(text) for x in ignore for text in seen_as(rid))}


def refresh(cfg, st, sid=None, at_start=False):
    """Bring state in line with what is running. New things belong to the session that was working (if any)."""
    running = live(cfg, st)
    for rid, stop in running.items():
        thing, proc = st["things"].get(rid), PROCS.get(rid)
        if thing and proc and thing.get("born") != proc["born"]:
            thing = None                  # same number, a different process
        if thing is None:
            owner = proc["owner"] if proc else None if at_start else sid
            thing = st["things"][rid] = {"first": now(), "used": now(), "owner": owner, "users": {}}
            log("found" if owner is None else "started", rid, owner or "already running")
        elif thing.get("owner") == "pending" and sid:
            thing["owner"] = sid
        thing["stop"] = stop
        if proc:
            thing.update({k: proc[k] for k in ("owner", "born", "info", "name", "app")})
    for rid in [r for r in st["things"] if r not in running]:
        log("stopped", rid)
        del st["things"][rid]
    return running


def session_over(st, sid):
    s = st["sessions"].get(sid)
    return s is None or s.get("ended") or now() - s.get("seen", 0) > 12 * 3600


def kept(cfg, thing):
    k = thing.get("keep")
    return bool(k) and now() - max(k.get("at", 0), thing.get("used", 0)) < cfg["keep_hours"] * 3600


def owed(cfg, st, sid):
    """Things this session has to deal with before it can call the work done."""
    mine = []
    for rid, thing in st["things"].items():
        owner = thing.get("owner")
        started_here = owner == sid
        orphan_i_used = owner not in (None, sid) and session_over(st, owner) and sid in thing.get("users", {})
        if (started_here or orphan_i_used) and not kept(cfg, thing):
            mine.append(rid)
    return sorted(mine)


def describe(cfg, st, rid, sid=None):
    t = st["things"][rid]
    owner = t.get("owner")
    who = ("started by this session" if owner == "pending" or (sid and owner == sid)
           else "was already running, not started by the agent" if owner is None
           else "left by an earlier session" if session_over(st, owner) else "started by another session")
    if rid.startswith("process:") and t.get("info"):
        line = f"  - {rid}   {t.get('name', '')}   {who}, {t['info']}"
        line += "   (an app: it is not stopped for you when the session ends)" if t.get("app") else ""
    else:
        line = f"  - {rid}   {who}, last used {ago(t.get('used', t['first']))} ago"
    if t.get("keep"):
        line += f"   kept: {t['keep'].get('why', '')}" + ("" if kept(cfg, t) else " (that was a while ago)")
    why = st["notes"].get(rid, {}).get("why")
    if why:
        line += f"   note: {why}"
    return line + (f"\n      stop: {t['stop']}" if t.get("stop") else "")


def command():
    return f"{shlex.quote(sys.executable or 'python3')} {shlex.quote(ME)}"


# ---------------------------------------------------------------- hooks
def hook():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    event, sid = data.get("hook_event_name", ""), data.get("session_id", "unknown")
    cfg, st = config(), state()
    session = st["sessions"].setdefault(sid, {"start": now()})
    session["seen"] = now()
    session.pop("ended", None)

    if event == "PostToolUse":            # fast path: no probes, only "this session just used that thing"
        text = str((data.get("tool_input") or {}).get("command", ""))
        for rid, thing in st["things"].items():
            if thing.get("owner") == "pending":
                thing["owner"] = sid
            if not rid.startswith("process:") and rid.split(":", 1)[1] in text:
                thing["used"] = now()
                thing.setdefault("users", {})[sid] = now()
        save(STATE, st)
        return

    if event == "SessionStart":
        env_file = os.environ.get("CLAUDE_ENV_FILE")
        if env_file and os.name == "posix" and re.fullmatch(r"[A-Za-z0-9_-]+", sid):
            # every command of this session then says which shell it ran in; that is how its leftovers are found
            line = (f"export {MARK}={sid}; echo \"$$ $(date +%s)\" >> {shlex.quote(os.path.join(SHELLS, sid))} "
                    "2>/dev/null || true\n")
            try:
                os.makedirs(SHELLS, exist_ok=True)
                for old in os.listdir(SHELLS):
                    if now() - os.path.getmtime(os.path.join(SHELLS, old)) > 14 * 86400:
                        os.remove(os.path.join(SHELLS, old))
                with open(env_file, "a+", encoding="utf-8") as f:
                    f.seek(0)
                    if line not in f.read():
                        f.write(line)
            except Exception:
                pass
        running = refresh(cfg, st, sid, at_start=True)
        for old in [s for s, v in st["sessions"].items() if now() - v.get("seen", 0) > 14 * 86400]:
            del st["sessions"][old]
        save(STATE, st)
        if running:
            text = ("mom-and-son: these are already running on this machine.\n"
                    + "\n".join(describe(cfg, st, rid, sid) for rid in sorted(running))
                    + "\nReuse what you need instead of starting a second copy. If an earlier session left something "
                      f"that nobody needs, stop it: {command()} tidy <id>")
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
        return

    if event == "Stop":
        refresh(cfg, st, sid)
        todo = owed(cfg, st, sid)
        asked = session.get("asked", {})
        again = data.get("stop_hook_active") or (asked.get("ids") == todo and now() - asked.get("at", 0) < 600)
        if todo and not again:
            session["asked"] = {"ids": todo, "at": now()}
            for rid in todo:
                log("reminded", rid, sid)
            save(STATE, st)
            reason = ("mom-and-son: before you finish, tidy up. Still running because of this session:\n"
                      + "\n".join(describe(cfg, st, rid, sid) for rid in todo)
                      + f"\nFor each one, either stop it now ({command()} tidy <id>) or, if the very next step needs it, "
                        f"keep it and say why ({command()} keep <id> --why \"...\"). "
                        "Then tell the user in one line what is still running and the command that stops it.")
            print(json.dumps({"decision": "block", "reason": reason}))
            return
        save(STATE, st)
        return

    if event == "SessionEnd":
        refresh(cfg, st, sid)
        session["ended"] = now()
        if cfg["stop_on_exit"] and data.get("reason") != "clear":
            for rid in owed(cfg, st, sid):
                thing = st["things"][rid]
                if thing.get("owner") == sid and thing.get("stop") and not thing.get("app"):
                    ok, _ = run(thing["stop"], timeout=60)
                    log("auto-stopped" if ok else "auto-stop failed", rid, "session ended")
                    if ok:
                        st["notes"].pop(rid, None)
            refresh(cfg, st, sid)
        save(STATE, st)


# ---------------------------------------------------------------- commands
def find(st, name):
    hits = [rid for rid in st["things"] if rid == name or rid.split(":", 1)[1] == name]
    if len(hits) != 1:
        sys.exit(f"mom: {'no thing' if not hits else 'more than one thing'} called '{name}'. Run: {command()} status")
    return hits[0]


def cmd_status(args):
    cfg, st = config(), state()
    running = refresh(cfg, st)
    save(STATE, st)
    if not running:
        print("Nothing is running. The room is tidy.")
        return
    print("Running now:")
    for rid in sorted(running):
        print(describe(cfg, st, rid, os.environ.get(MARK)))


def cmd_note(args):
    cfg, st = config(), state()
    rid = args.name if ":" in args.name else f"note:{args.name}"
    st["notes"][rid] = {"stop": args.stop or "", "check": args.check or "", "why": args.why or ""}
    st["things"][rid] = {"first": now(), "used": now(), "owner": "pending", "users": {}, "stop": args.stop or ""}
    save(STATE, st)
    log("noted", rid, args.why or "")
    print(f"Noted {rid}. Stop it with: {command()} tidy {rid}")


def cmd_keep(args):
    cfg, st = config(), state()
    refresh(cfg, st)
    rid = find(st, args.name)
    st["things"][rid]["keep"] = {"why": args.why, "at": now()}
    save(STATE, st)
    log("kept", rid, args.why)
    print(f"Keeping {rid}: {args.why}. This lasts {cfg['keep_hours']} h after it is last used. "
          f"Stop it with: {st['things'][rid].get('stop') or 'the way you started it'}")


def cmd_tidy(args):
    cfg, st = config(), state()
    refresh(cfg, st)
    targets = [find(st, n) for n in args.names]
    if args.idle is not None:
        targets += [rid for rid, t in st["things"].items()
                    if t.get("owner") and not kept(cfg, t) and now() - t.get("used", 0) > args.idle * 3600]
    if not targets:
        sys.exit("mom: name what to stop, or use --idle HOURS for everything an agent started and left unused.")
    for rid in dict.fromkeys(targets):
        stop = st["things"][rid].get("stop")
        if not stop:
            print(f"{rid}: no stop command on record. Stop it by hand, then run: {command()} done {rid}")
            continue
        ok, _ = run(stop, timeout=120)
        log("tidied" if ok else "stop failed", rid, stop)
        print(f"{rid}: {'stopped' if ok else 'the stop command failed: ' + stop}")
        if ok:
            st["notes"].pop(rid, None)
    refresh(cfg, st)
    save(STATE, st)


def cmd_done(args):
    cfg, st = config(), state()
    rid = find(st, args.name)
    st["notes"].pop(rid, None)
    st["things"].pop(rid, None)
    save(STATE, st)
    log("done", rid)
    print(f"Forgot {rid}.")


EVENTS = {"SessionStart": None, "PostToolUse": "Bash", "Stop": None, "SessionEnd": None}


def cmd_install(args, remove=False):
    path = os.path.expanduser(args.settings)
    settings = load(path, {}) if os.path.exists(path) else {}
    hooks = settings.setdefault("hooks", {})
    mine = lambda h: "mom.py" in h.get("command", "") and h.get("command", "").rstrip().endswith(" hook")
    for event, matcher in EVENTS.items():
        groups = [g for g in hooks.get(event, []) if not any(mine(h) for h in g.get("hooks", []))]
        if not remove:
            group = {"hooks": [{"type": "command", "command": f"{command()} hook", "timeout": 60}]}
            if matcher:
                group["matcher"] = matcher
            groups.append(group)
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if os.path.exists(path) and not os.path.exists(path + ".before-mom"):
        shutil.copy(path, path + ".before-mom")
    save(path, settings, tidy_keys=False)   # leave the user's file in its own order
    print(f"{'Removed the hooks from' if remove else 'Hooks are in'} {path}. They take effect in new sessions.")


def main():
    p = argparse.ArgumentParser(prog="mom.py", description="Remember what the agent left running, and tidy it up.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="what is running, who started it, when it was last used")
    n = sub.add_parser("note", help="write down something only you know about (a remote server, a cloud machine, a background job)")
    n.add_argument("name")
    n.add_argument("--stop", help="the command that stops it")
    n.add_argument("--check", help="a command that succeeds while it is still running")
    n.add_argument("--why", help="what it is for")
    k = sub.add_parser("keep", help="leave something running on purpose, with a reason")
    k.add_argument("name")
    k.add_argument("--why", required=True)
    t = sub.add_parser("tidy", help="stop things by name, or everything left unused with --idle HOURS")
    t.add_argument("names", nargs="*")
    t.add_argument("--idle", type=float)
    d = sub.add_parser("done", help="forget a note after you stopped the thing yourself")
    d.add_argument("name")
    e = sub.add_parser("end", help="stop one leftover process and everything it started (what tidy runs for a process)")
    e.add_argument("pid", type=int)
    for name in ("install", "uninstall"):
        i = sub.add_parser(name, help=f"{name} the hooks in the agent's settings file")
        i.add_argument("--settings", default=os.path.join("~", ".claude", "settings.json"))
    sub.add_parser("hook", help="called by the agent's host; reads the hook JSON on stdin")
    args = p.parse_args()
    {"end": lambda a: sys.exit(0 if end(a.pid) else 1), "status": cmd_status, "note": cmd_note, "keep": cmd_keep, "tidy": cmd_tidy, "done": cmd_done, "hook": lambda a: hook(),
     "install": cmd_install, "uninstall": lambda a: cmd_install(a, remove=True)}[args.cmd](args)


if __name__ == "__main__":
    main()
