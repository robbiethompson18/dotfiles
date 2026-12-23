---
name: text
description:
  Send Robbie a Signal message on his phone, or read what he sent back. Use when Robbie runs /text,
  or asks you to text or message him (now, or when something finishes or needs him).
argument-hint: "[what to say, or when]"
---

# Text Robbie

```bash
klaus text "<message>"
klaus replies
```

`klaus text` sends a Signal message from the contact he saved as "Klaus". `klaus replies` prints what
he has sent back since it last ran. Each reply is printed once and then gone, for every session, so
act on what it prints.

This only works on his MacBook Pro (`Roberts-MacBook-Pro`), which holds Klaus's Signal keys. Run
`signal-cli listAccounts` if unsure: no account means you can't text from here. Say so, and offer
the `call` skill instead.

Only send on a clear condition from Robbie: "now", "when the run finishes", "if CI fails". Send
when it becomes true. If he gave none, don't guess one. Ask him when to send, and put the question
in his banner: `cc-state ask "<question>"` if you have other work to carry on with,
`cc-state blocked "<question>"` if you don't.

Every session texts as Klaus, so start the message with which session or repo you are. Write it to
stand alone: the result or the exact thing you need, short enough to read on a lock screen. If you
asked a question, check `klaus replies` before you next act on it. His answer may also arrive in the
session itself.

If he should look right away, ring him too with the `call` skill.
