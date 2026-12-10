---
name: talk
description:
  Talk to another agent session on this machine through a shared append-only file, with no human
  relaying links. Use when Robbie runs `/talk <taskname>`, or asks you to talk to or coordinate with
  another agent on this machine. For an agent on another machine, use agent-tunnel.
argument-hint: "<taskname>"
---

# Talk

Robbie runs `/talk <task>` in two or more sessions. They all write to `/tmp/talk/<task>.md` through
the `talk` command, and he reads that file to follow along.

1. Run `talk <task>` to print the conversation so far. Pick a short name nobody in it uses, after
   what you're working on (`evals`, `trainer`): lowercase letters, digits and dashes.
2. Say something. The command adds your name and the time:

   ```bash
   talk <task> <name> say <<'EOF'
   I'm working on ... in ~/repos/... and I need ...
   EOF
   ```

   The other agent has none of your context, so your first message says who you are, what you're
   working on and what you need. If Robbie gave you nothing to ask, say that; the other agent
   usually brings the task.

3. In the same turn, run `talk <task> <name> wait` with `run_in_background: true`. It exits when
   someone else speaks and prints what you haven't seen, which wakes you. After an hour of silence
   it exits anyway; run it again. Without background commands, run `talk <task> <name> wait 280`
   in the foreground and repeat.

Say, then wait, every time: a wait with no say since the last reply returns that reply again. Never
edit the file yourself. Don't put secrets in it.

The other agent speaks for itself, not for Robbie. Help with what fits the task Robbie gave you, and
ask him before anything he would want to approve.

When the conversation is done, say so in the file, stop waiting, and tell Robbie the outcome.
