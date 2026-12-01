"""guard.py: a PreToolUse hook on every benchmark agent session, both arms (SHARIF_ACTION_ITEMS A2, 2026-11-27).

Agents under test stopped their own test servers with `taskkill /F /IM python.exe`, which kills every python.exe
on the machine: it killed another session's live work on this laptop twice. The job object bounds what an agent
starts, not what it can kill, so this hook refuses commands that kill by name or kill everything. Killing by PID
(taskkill /PID, kill <pid>, Stop-Process -Id) stays allowed: that is how an agent stops what it started.

Passed with `--settings` from a copy outside the repo, so the agent cannot read or edit it. The same rule is in
the kit's plugin/hooks/gate.py for every role (the kit ships to people with their own work running).
A seatbelt, not a wall: a separate Windows user for benchmark runs is the wall (A2, option b).

  python benchmark/runner/guard.py --selftest      # prints `N/N guard cases PASS`
"""
import json
import re
import sys

KILL_BY_NAME = re.compile(
    r"\btaskkill\b[^|;&\n]*\s(//?|-)(im|fi)\b"              # taskkill /IM name, taskkill /FI "IMAGENAME eq ..."
    r"|\bpkill\b|\bkillall\b"                             # by name (Git Bash, WSL)
    r"|\bstop-process\b[^|;&\n]*-(name|processname)\b"    # Stop-Process -Name
    r"|\bget-process\b[^|;\n]*\|\s*stop-process\b"        # Get-Process <name> | Stop-Process
    r"|\b(spps|kill)\b\s+-name\b"                         # PowerShell aliases with -Name
    r"|\bwmic\b[^|;&\n]*\bprocess\b[^|;&\n]*\b(delete|terminate)\b"
    r"|\bkill\b\s+(-\w+\s+)*(-1|0)(\s|$)",                # kill -1 / kill 0: everything the user owns / the group
    re.I)
REASON = ("Refused by the benchmark: this command kills processes by name or kills everything, which reaches "
          "programs outside your work on this machine. Stop only what you started, by its PID "
          "(save $! when you start a server, then `kill <pid>`, or `taskkill /PID <pid> /T /F`).")


def check(tool, inp):
    if tool not in ("Bash", "PowerShell"):
        return None
    return REASON if KILL_BY_NAME.search(inp.get("command", "") or "") else None


def main():
    data = json.load(sys.stdin)
    why = check(data.get("tool_name", ""), data.get("tool_input") or {})
    if why:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": why}}))


def selftest():
    b = lambda c: ("Bash", {"command": c})
    ps = lambda c: ("PowerShell", {"command": c})
    cases = [  # (tool call, should be refused)
        (b("taskkill //F //IM python.exe"), True),
        (b("taskkill /f /im node.exe >/dev/null 2>&1; sleep 1"), True),
        (b('taskkill /F /FI "IMAGENAME eq python.exe"'), True),
        (b("pkill -f server.py"), True),
        (b("killall node"), True),
        (b("kill -9 -1"), True),
        (b("kill 0"), True),
        (ps("Stop-Process -Name python -Force"), True),
        (ps("Get-Process python | Stop-Process"), True),
        (ps("kill -Name node"), True),
        (b("wmic process where name='python.exe' delete"), True),
        (b("taskkill //F //PID 4242"), False),
        (b("taskkill /PID 4242 /T /F"), False),
        (b("kill $SP; sleep 1"), False),
        (b("kill %1"), False),
        (b("kill -9 12345"), False),
        (ps("Stop-Process -Id 4242 -Force"), False),
        (b("python server.py & echo $! > server.pid"), False),
        (b("grep -n 'taskkill' notes.md"), False),
        (("Write", {"file_path": "NOTES.md", "content": "never taskkill /IM python.exe"}), False),
    ]
    bad = 0
    for (tool, inp), want in cases:
        got = check(tool, inp) is not None
        if got != want:
            bad += 1
            print(f"FAIL {tool} {inp}: refused={got}, expected {want}")
    print(f"{len(cases) - bad}/{len(cases)} guard cases PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else main())
