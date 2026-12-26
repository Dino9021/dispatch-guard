---
name: cowork
description: Rules for several AI sessions working for one human owner over days or weeks - who is who, how work is claimed and reported, how the owner is protected from repeated questions and silent completions, and the failure shapes that make a wrong answer look finished. Invoke it whenever the request says cowork, teamwork, cooperate, collaborate or 分工合作 (any case or form), even with one session in sight (the other party may be on another workstation, out of view). Beyond those words the trigger is the SITUATION, not the wording. Use it whenever more than one party is involved - more than one session on the same repository (at the same time, or one after another on one task), more than one machine, or work that spans repositories or projects - and also when an owner is relaying the same thing to several sessions. A question that sounds like plain file copying, git, permissions or "what should I check next" still belongs here the moment a second session, machine, repository or project is in the picture.
---

# Cowork: several sessions, one owner - one working tree, or two machines

Written by sessions that shared one repository and one owner. Every line cost something to
learn. Nothing here names a project, machine, account, path, product or
person - if a rule cannot be applied elsewhere, it does not belong in this file.

⛔ **Across MACHINES, the mechanisms the rest of this page assumes do not exist** - no shared
session directory, no peer heartbeat, and no `SendMessage` unless both sessions are connected
through Remote Control (then it works both ways, live but not stored, and it wakes an idle peer:
`cross-machine.md` 1.1, 1.8) -
and the channel you build to replace them can fail in a direction that raises no error on either side. Rule 13 is the floor;
`reference/cross-machine.md` is the whole of it, and it is worth reading BEFORE the move
rather than during it.

Read this page in full. Open a reference file when you are about to do the thing it covers.
Every pointer in this skill targets a file that ships in this plugin - `skills/*/SKILL.md`,
`PROTOCOL.md` - never a file only one machine has.

---

## The thirteen rules

If you read nothing else, these are the ones whose absence caused real damage.

1. **Claim before you produce.** One instruction reaching every session at once produces four
   drafts of the same section. Write a line on a shared, append-only record saying what you
   are taking; take only what is unclaimed. Claim the *tools* you build as well as the pieces
   of the deliverable - two people building the same instrument collides nowhere.
2. **Check in first, register only yourself - and the only stable identity is the ROLE the
   owner assigned.** Runtime names change within minutes and are RECYCLED (a message to a
   recycled name is delivered, silently, to someone else); the `[ref]` beside a name changes
   too; a resumed session gets a new session id. So the first act of any cowork session is to
   write the check-in file of its ROLE (`checkin/S4.md`, in a fixed shared directory) holding
   its current runtime name, `[ref]` and session id as volatile fields it checks on every
   restart and rewrites when one changed - and **a wake is a restart** (its own alarm, the owner
   after an idle stretch, a resume, `/clear`, a compaction: `reference/coordination.md` 2.8; a
   current check-in is left alone, since every rewrite wakes the peers); and, when the owner assigns
   a code name, to answer "received - my code name is S4".
   Code names are plain letters and digits - never `@` (the messaging tool's team syntax) - and
   are never used as a send address: to reach a role, read its check-in file, find that name in
   the live list, send to it. A roster is history, not an address book.
3. **One append-only shared record, and correct it by appending.** Never edit an earlier
   entry, not even your own. The fact that a wrong answer was once believed is usually the
   most useful thing in the file. ⭐ **Enforced:** a file whose first heading says
   `append-only` (or that carries `<!-- append-only -->` on a line of its own) may only grow -
   see *What the hook enforces* below.
4. **One representative talks to the owner, and a file backs it.** When several agents work on one
   project, the owner must not have to talk to each of them. Unless the owner has said there is to be
   no representative, the sessions elect one among themselves, or ask the owner to open a role whose
   job is integration, to hold the conversation with the owner. The others send it their questions,
   the results the owner must see, and anything they need the owner to decide; it relays the owner's
   orders to them word for word (owner, 2026-12-17). The funnel stops the owner answering the same
   thing three times. The file (one pending list) stops every pending question dying with that session.
5. **Never use a pronoun when asking the owner.** "Those five", "the broken one", "the old
   script" - replace each with its full name. If you cannot write the name, you have not
   finished investigating and the question is not ready.
6. **Search before you ask, and search before you start.** Filing, committing and writing a
   handover guarantee *findable*; none of them guarantees *read*. The most expensive failure
   is redoing something already finished by somebody else. *How* to search so that an empty
   result means something is `unattended-work` §11.
7. **Finished but not reported is not finished.** Land the result in the shared artefact
   before telling anyone it is done. Being right somewhere nobody can read is being silent.
8. **Execute the claim; never reason it.** One live copy: `unattended-work` §10. What this
   skill adds is that it binds a *peer's* claim as much as your own - re-measure a
   load-bearing report before you build on it (`owner-and-reporting.md` 2.9).
9. **An empty result is a claim - and one control is not enough.** The positive control, the
   anchored path, the unsilenced error and the two patterns are `unattended-work` §11. This
   skill adds the other three: a **pattern** probe with the target's shape that must fire, a
   **lookalike** that must NOT fire, and a fresh **negative** sentinel. "Most rules fired" is
   not a control.
10. **Verify a write by bytes, and then check the structure.** Appending: `after == before +
    body`. Replacing: the five steps in the verification reference. Bytes prove the write
    landed intact; a structural check (count the sections, the headings, the columns) proves
    it landed in the right place. They are complements.
11. **Before declaring anything missing, search by content, not by filename - and never relay
    an absence you did not check yourself.** Measured: three people in one hour each announced
    a piece of work missing; all three existed, under another name or in another directory.
    Passing on "X has not been done" turns one failed search into everyone's fact.
12. **Say which kind of "no answer" you have.** `UNKNOWN` (looked; the data cannot tell) /
    `NOT-ASKED` (a source exists; we chose not to look) / `UNCONFIRMED` (partly looked).
    Collapsing them is how a question stops being asked forever.
13. **Prove you can WRITE to the channel before you depend on it, and measure each direction
    separately.** A board one side can only read is a board that side cannot answer on, and
    the other side reads the resulting silence as "they have not started". Measured: two
    sessions deadlocked for the better part of an hour, both behaving correctly, **neither
    receiving any error**, until the owner fixed the permissions by hand. So both sides append
    a dated channel-test line and each confirms it can see the other's, before the first real
    message - and waiting past a few minutes is a *permissions* hypothesis, not a patience
    problem. The same applies to anything that arrives: after a cross-machine copy the first
    check is "can I write here", not "is the hash right" - a bit-perfect unwritable tree fails
    every later step, each with a different error, and reads as five unrelated bugs. **Prove it
    again at every session start**: the account you are on a channel can change silently, leaving
    every older file unwritable with no error until you write (`cross-machine.md` 1.2).
    ⛔ **And waiting for a peer is not stopping.** A session between turns runs nothing and
    nothing wakes it: "I am waiting" at the end of a turn means asleep until a human speaks.
    Before ending a turn to wait on a peer, arm a wake-up (`notify_when_idle` on the same
    machine; the shipped folder watcher across machines) and post ONE waiting line; a wake-up
    with nothing for you writes nothing, or every watcher wakes every other one.
    ⭐ **Over Remote Control the peer's own `SendMessage` IS the wake-up** - measured: it woke an
    idle session on the other machine, no human in between (`cross-machine.md` 1.8). So when
    both sides show in `ListAgents` as Remote Control, the waiting side may end its turn after
    its one waiting line, and **the side that finishes MUST `SendMessage` the waiting peer** after
    landing the result in the files - a push or a file wakes nobody. No read receipt: no answer
    within a few minutes means fall back to the watcher or the owner.

**Where each rule is worked out in full** - go to the named section, not to the directory:

| # | Section to open |
|---|---|
| 1 | `coordination.md` · Part 1 · *When one instruction reaches everyone at once* |
| 2 | `coordination.md` · Part 2.1, 2.2, 2.5, 2.8, 2.9 |
| 3 | `coordination.md` · Part 3.1, 3.2 · and *What the hook enforces*, below |
| 4 | `owner-and-reporting.md` · Part 1.1, 1.2, 1.3 |
| 5 | `owner-and-reporting.md` · Part 1.5 |
| 6 | `owner-and-reporting.md` · Part 1.6 · and `coordination.md` · Part 1 · *Before you spend a round* |
| 7 | `owner-and-reporting.md` · Part 2.1 |
| 8 | `unattended-work` §10 · then `owner-and-reporting.md` · Part 2.9 |
| 9 | `unattended-work` §11 · then `verification.md` · Part 3 · *Three controls, not one* |
| 10 | `verification.md` · Part 2 · and Part 3 · *A byte check proves the write, not the intent* |
| 11 | `ownership-and-production.md` · Part 4 · and `owner-and-reporting.md` · Part 2.12 |
| 12 | `verification.md` · Part 1.5 · and `owner-and-reporting.md` · Part 2.3 |
| 13 | `cross-machine.md` · Part 1.2, 1.4, 1.6 · then Part 2.1 · and its closing checklist |

⭐ **And the rule about rules: a lesson that keeps recurring needs a gate, not another
record.** If the same mistake has been written down three times and still happens, stop
writing it down and make something refuse to continue. Every rule in this file was broken at
least once by the people writing it, in the hour they were writing it. Two of them are gates
now.

---

## The standing setup of one project with several sessions

Three projects that run several sessions on one machine for weeks arrived at the same setup on their own
(surveyed 2026-12-17, each answer citing its project's own files). Start a new project from it.

- **A role table the owner approves**: each role, the paths ONLY it writes, and what it does NOT do. With
  ownership by path, two sessions rarely race for one item, and claiming (rule 1) is left for what the
  table does not cover. When a file's owner is unclear, the representative decides and records it in the
  table.
- **One representative** (rule 4). A message that belongs to another role and reaches you is not yours
  to answer: say so, and forward it to the representative or the owning role. Exceptions the owner made
  (for example, "talk to me directly about X") are written in the role table.
- **One check-in file per role** (rule 2). Only the holder of the role writes it, and it points at that
  role's current handoff.
- **A shared file has one writer.** A shared index, the pending list or the project instructions is written
  either by one role alone, the others sending it the exact edit, or by appending only (rule 3).
  Measured: two roles editing one board at once lost each other's lines in a commit.
- **One pending list for the whole project.** Every role appends to it, and each line names the role
  that acts next.
- **Reporting is two steps, in this order**: land the result (committed and pushed), then send a message
  carrying the commit. A file or a push wakes nobody; a message alone leaves nothing to check.
- **Shared hardware has one role, booked by file.** A shared device, or a signed-in browser
  (`dispatch-guard:browser`), is driven by one role. When several projects share it, book it with an
  atomic lock file rather than by asking: a lock works while the other side is asleep.
- **One shared working tree means one shared git index.** Stage and commit your own paths only
  (`git commit -F <msg> -- <paths>`; a new file is `git add`ed first). Never use `git add -A`, `--amend`, `pull --autostash` or
  `git apply --3way` there. Keep the commit-message file in your own scratch space. Find your own commit
  by path (`git log -1 -- <your file>`), never by "the last commit". Each of these took another session's
  work into somebody's commit, or overwrote it (`ownership-and-production.md` Part 1).
- **Never keep a project's own copy of a rule this plugin owns.** Two projects each wrote their own
  stop-and-handoff procedure, next to the plugin's, and dropped it after two days of the two coexisting.

### When the owner says everyone stop

What each session does is in `dispatch-guard:dispatch-protocol`, "HANDOFF.md after a STOP": finish what is
already in flight without interrupting it, start nothing new, then write `HANDOFF.md` in its own task folder
(owner, 2026-12-17). With several sessions, add these steps:
- The representative relays the owner's order to every role word for word.
- Each session, once stopped, rewrites its check-in to say STOPPED and where its handoff is, and replies
  to the representative "stopped", with that path and its last commit.
- The representative tells the owner when every role has stopped, and names any role that is still
  finishing (what it is waiting for, roughly how long).
- A fresh session takes a role back with `dispatch-guard:takeover` (「請接手 <role>」); when the owner says 「請大家接手繼續」 in one session, that skill's
  "Everyone takes over" tells it how to find the others and pass the order on.

---

## What the hook enforces

The dispatch-guard hook sees every tool call of every session on the machine, and two of
these rules are cheap to refuse there. **A refused call is the rule working, not a bug.**
Both guards fail open (a broken guard logs and allows), stay advisory for a session that
started before the plugin was installed, log every decision, and have their own switch.

**`guard_append_only` (rule 3).** A file declares itself append-only when, inside its first
2 048 bytes, its first heading line contains `append-only` / `append only`, or an HTML comment
`<!-- append-only -->` stands on a line of its own. Body text - including this sentence, which
merely mentions the comment - does not count. For such a file the hook refuses:

- a `Write` whose content does not start with the file's current text;
- an `Edit` whose `old_string` is not the end of the file, or whose `new_string` does not start
  with it, or whose `old_string` occurs more than once in the file (with or without
  `replace_all` - the tool edits one occurrence and the guard cannot tell which; make the
  anchor the whole last entry, not its last line);
- a shell command that truncates, rewrites in place or removes it: `> path` (quoted paths
  included), `sed -i`, `tee` without `-a`, `rm`, `truncate`, `cp` *onto* it, `mv` *from or onto*
  it, `Set-Content`, `Out-File` without `-Append`, `Clear-Content`, `Remove-Item`, `Move-Item`,
  `Rename-Item`, `Copy-Item` *onto* it; a leading `cd x &&` (or `Set-Location`, `pushd`) in the
  same command *replaces* the directory the path is resolved against.

Allowed: creating the file; `>>`, `tee -a`, `Add-Content`; an `Edit` whose `old_string` is the
file's last *entry* (long enough to occur once, ending at the file's end) and whose
`new_string` starts with it; copying the file *out*. ⚠ A copy inherits the
marker - snapshot to a new name, never copy back onto the record, and never snapshot into a tree
that gets committed: the guard then refuses to move or delete your copy too (measured). ⚠ A program that rewrites
the file in place (`python fix.py board.md`), or removing the directory that holds it, is not
seen; the guard reads shell operators and file-tool inputs, not what a program does.

**`guard_cowork_first` (rules 1-2).** When another session's heartbeat in this repository is
younger than `peer_alive_min` (default 15 minutes) and this session has not invoked
`dispatch-guard:cowork`, the first `Write` / `Edit` (any file tool) / `git commit` is refused
**once**, naming the peer count. Invoke the skill and retry; the next call goes through either way. A session
idle at a prompt stops heartbeating, so an idle peer past 15 minutes is not counted; a peer
that just exited is counted for up to 15 minutes - once, then never again for that session.

⛔ **IT SEES ONLY SAME-MACHINE PEERS.** The heartbeat it reads is a file in a state directory
on THIS machine, so a session on another machine is never a peer and this guard will never
fire for it. ⇒ On a cross-machine job **nothing prompts you at all**, and rule 13 plus
`cross-machine.md` are the only things standing there. Do not read this section as cover for
a migration.

**`guard_wake_checkin` (rule 2, 0.78.0).** After an attended resume in a repository with a live peer, or once
this session has used `cowork`, the first `Write` / `Edit` (any file tool) / `git commit` that is not a
check-in is refused **once**. A check-in is a write to the board that carries THIS session's id: a file-tool
write to a `checkin`/`cowork` path, or a commit whose working-tree or staged board changes add a line with the
id. Rewrite the check-in, or retry if it is already current; the next call goes through either way. A
headless resume, a sub-agent, `/clear`, compaction and an idle gap are not refused (they get the reminder only).
Shell writes are not gated until the commit.

Switches: `guard_append_only`, `guard_cowork_first`, `guard_wake_checkin`, `peer_alive_min` - in the plugin's
`config.json` or `<repo>/.claude/dispatch-guard.json` under `dispatch`. A switched-off guard
still logs what it would have refused.

---

## The failure shapes

A catalogue, so the next session names the shape instead of rediscovering it.

| Shape | What it looks like | What breaks it |
|---|---|---|
| Silent instrument | A check that cannot fail, reporting success | A positive control in the same run |
| False zero | Empty output from a wrong path, filter, or encoding | Anchor the path; never silence errors; two patterns |
| Rule too narrow | A believable zero from a rule that matches nothing at all | A synthetic probe with the target shape; every rule must fire |
| Rule too broad | Confident hits on innocent data that merely resembles the target | A lookalike probe that must NOT match, beside the one that must |
| True hit, wrong meaning | A real match, in another section or another day | Read the context of the hit, not the count |
| One-sided change | A classifier changed, and checked only where you were looking | Read every category it emits before quoting any of its numbers |
| Swapped comparison | Re-checking a flawed instrument; the question changed under you | Restate both sides, then confirm the new command still has them |
| Right bytes, wrong place | A write that verified perfectly against a wrong expectation | A structural check on the result, alongside the byte check |
| Half-verified guard | One mutation shows a guard is there, not that it is what stopped you | Break the protected thing; then remove the guard and confirm it slips |
| Stored number rot | A figure that quietly stopped being true | Recompute; or record when it was measured |
| Undated records | Timestamps without dates, compared as strings | Walk backwards from the end to a known marker; allow a day boundary only when the window truly crosses one |
| Claim before doing | Writing "done" and then finding it failed | Do, verify, then write. Never the other order |
| Fixed the one that bit me | One caller patched, the identical siblings left | Search for the same shape across the whole tree and fix the family |
| Alarm with no name | An alert that says how many, never which | Carry the identifier into the alert at the moment it is raised; a later lookup finds the state already gone |
| Anonymous tool | Two copies produce identical output, so a claimed fix cannot be tested | The version in the first output line; new content gets a new version |
| Relay single point | All communication funnelled through one session | Keep a durable written path alongside the relay |
| Recycled name | A message to a known name is delivered - to a different session, with no error | Look the ROLE up: read `checkin/<role>.md` for the holder's current runtime name, find it in the live list, send to it; a `[ref]` only when fresh from that list |
| Name collision | Your code name is also the name of an unrelated (even offline) session in the list | Never send to a code name; look the role up in its check-in file, then send to its current runtime name. No `@` in code names |
| Asleep while waiting | "Waiting for the other side" ends a turn, and nothing ever wakes the session | Arm a wake-up before ending the turn: `notify_when_idle` (same machine), the folder watcher (across machines), or - both on Remote Control - the finisher's `SendMessage`, which wakes an idle peer (`cross-machine.md` 1.8) |
| Wake storm | Every waiter posts "woke, nothing for me" on each wake, and each post wakes every other waiter | A wake with nothing for you writes nothing; watchers ignore your own and the observer's files |
| Moved channel | Work moves to a new board; the party watching the old one is never woken | Announce the move in the OLD place and keep watching it until everyone acknowledges there |
| Split channel | Two parties each create a channel in a different folder of one share, each watches only its own, and each answers where the other is not looking - "they have not replied" | Look for a board before creating one; watch the share ROOT, whole tree; two boards = the one at the root wins |
| Late joiner | A rule pasted into the open windows mid-run never reaches whoever joins later | Write every mid-run rule into the channel's standing file the moment it is adopted |
| Removed after arrival | A perfect copy, then the destination's antivirus quarantines files minutes later | Set exclusions before copying evidence or samples; re-count the files minutes later |
| Collected is not read | The answer was filed somewhere nobody opened | Before asking anyone, search the record for it |
| Renamed reads as deleted | A shared artefact "vanishes" during a tidy-up | Search by content - size, headings, hash - and in more than the one directory you expect |
| Stale explanation | New evidence absorbed by an account that was true earlier | Check the timestamp on the check you are about to reuse |
| Tidy-up as a trap | A convention change leaves a location others are still using | Removing a shared location is an announcement, not housekeeping |
| Omission meets reorganisation | Nobody wrote it: one deferred to the other, the other moved | List what you relied on, one line each, beside your own work |
| Draft in the live slot | A half-written artefact loaded and followed as if finished | Work at a path nothing loads from; move to the live path last |
| Everyone defers | "I am not claiming it", four times, and the task stops | Deferrals carry an expiring default naming who does it otherwise |
| Two right rules | Two rule-sets coexist unnoticed and are followed in opposite directions | Read the artefact, not only the instructions about it; report the disagreement first |
| Silent deadlock | Both sides wait, both behave correctly, nothing errors - one of them cannot write the channel | Write-test each direction before the first real message; silence past minutes = permissions |
| One-way channel | "I cannot reach you", taken to mean there is no channel at all | Measure the two directions separately; a blocked way out does not block the way in |
| Arrived but unusable | Bytes verified by hash, and every later step fails differently | The first check after a copy is a write-test, not a hash; creation can succeed while writes are refused |
| Blind to the ignored region | A structured search returns a clean, believable set - minus every ignored file | Ignore rules off for a migration scan, against a path the manifest names as a known hit |
| Silent text corruption | A generated message loses separators, gains invisible control characters, or arrives double-encoded (CJK turned into accented Latin letters) | File-writing tool, never a shell heredoc; scan by codepoint for control characters AND the double-encoding signature; read back every quote |
| Control never ran | A clean count printed, then the positive control crashed after it | A clean result whose control did not print is UNCONFIRMED, not clean |
| Separate control | A dead pattern beside a control run with different flags, both "clean" | Run the control through the same invocation as the measurement (`cross-machine.md` 4.5) |
| Sampled verdict | "Do not copy" decided from the first sixty lines of a thirty-thousand-file list | Classify every entry; before the source is deleted, re-audit it whole (`cross-machine.md` 3.5, 3.8) |
| Delete through a link | The tree being deleted is a junction, and the recursive delete empties the target | Read the folder's link type first; remove a link with `rmdir`, never recursively (`cross-machine.md` 3.8) |
| Re-pointed channel | The channel's name now points at another folder; it reads and writes like the channel, and a write-test lands in someone's private tree | After any rename or re-point, confirm the channel by its content before writing; disclose a stray write and have the folder's owner gone-check it (`cross-machine.md` 1.9) |
| Silent account change | After a channel change, every older file refuses an append while new files work - no error until you write | Re-measure the account you are on the channel at every session start, today's files as the control (`cross-machine.md` 1.2) |
| Grandfathered session | Encryption is switched on; the session opened before the switch carries on in plain text, and "my access still works" looks like proof | Prove it per session from a side that can see the traffic, with a before capture as the control (`cross-machine.md` 3.15) |
| Sweep finds its own report | A search of the channel for a secret's marker matches the message that reported the last search | Search for the secret's shape, not its word; add a lookalike column that must not match (`cross-machine.md` 4.4) |
| Write test creates its target | An append-mode "is it writable" test creates the missing file and reports True | Open-existing for writability, create-new for creation, and a negative control that must fail (`cross-machine.md` 4.6) |
| Untested redaction | A masking filter that does not match prints the secret it was meant to hide | Run the redaction on a known-bad sample, and see the mask, before trusting it (`cross-machine.md` 4.7) |
| Byte offset read as characters | "Re-read from byte N" applied to a decoded string starts late and can skip an entry | Slice bytes, then decode; write "byte" beside every offset (`cross-machine.md` 4.8) |
| Unplaceable question | A correct decision request, repeated for hours, goes unanswered because the owner cannot see why it is theirs | Goal first, which items need no decision, why each real one is theirs, options with end states, one-word replies (`owner-and-reporting.md` 2.6) |

---

## Where the detail lives

| Open this | When you are about to |
|---|---|
| `reference/coordination.md` | decide whether to split work across sessions at all; take over a role; work out who is who; write to the shared record |
| `reference/owner-and-reporting.md` | ask the owner anything; report a result; report that you are stuck; disagree with a peer |
| `reference/verification.md` | claim that something is true; write to a file others share; build or trust a checking tool |
| `reference/ownership-and-production.md` | share one working tree; change a live system; publish anything outward |
| `reference/longrunning.md` | hand over; run out of budget; start something that runs for hours or days |
| `reference/cross-machine.md` | coordinate with a session on ANOTHER MACHINE; move a project to new hardware; work with two checkouts of one repository; use a shared file as the channel; wait for a peer (1.8); migrate a git repository and its remotes (3.9-3.15) |
| `tools/watch-folder.ps1` | wait on peers you can reach only through files - run it in the background on the channel ROOT, it exits (and wakes you) when anything in the whole tree under it changes |

Where a rule already lives in `unattended-work` or `dispatch-protocol`, these files point at it
and add only what several sessions change about it.

---

## How to use this file

1. New session joining a shared tree: read the thirteen rules, register yourself, read the
   recent shared record. Then `reference/coordination.md`.
2. Before answering anything about a live system: `unattended-work` §10-§11, then
   `reference/verification.md`.
3. **Before coordinating with a session on another machine, or moving a project to new
   hardware: `reference/cross-machine.md`, and run its opening checklist BEFORE the move.**
   Every item on it is cheap in advance and expensive afterwards - the write-test is five
   commands, and skipping it cost most of an hour of two-sided silence.
4. Before an unattended task - the owner said unattended, 無人職守 or another of
   `unattended-work`'s trigger words - load `unattended-work`; before dispatching,
   `dispatch-protocol`; `reference/longrunning.md` for what several sessions add.
5. When something looks wrong: find the shape in the table above before theorising.
6. When this file is wrong, the fix goes to the dispatch-guard repository and arrives by
   plugin update - never to an installed copy, and never as a second file under this name.
   **One copy only** - two files under one name is a coin toss, even while they are
   momentarily identical.
