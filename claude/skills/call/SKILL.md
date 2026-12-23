---
name: call
description:
  Ring Robbie's phone. Use when Robbie runs /call, or asks you to call or phone him (now, or when
  something finishes or needs him).
argument-hint: "[when, or what about]"
---

# Call Robbie

```bash
klaus call "<one short sentence>"
```

His phone rings from the contact he saved as "Klaus". If he or his voicemail picks up, the sentence
is read aloud. It works on any machine where `agent-secret` works, and only ever dials his number.

When to ring:

- He gave a condition ("when the run finishes", "if CI fails"): ring when it becomes true.
- He gave none: ring when the current work finishes or you are blocked on him.
- He said now: ring now.

The ring is only there to get his attention, so put what he needs to know somewhere he can read it:

- On his MacBook Pro, send it first with the `text` skill, then ring.
- Anywhere else, set `cc-state blocked "<what you need>"` or leave it as your reply in the session,
  and make the spoken sentence say which session is calling and why.

The spoken sentence passes through Twilio, so keep non-public work details out of it. Ring once. Do
not ring again for the same thing unless he asked for that.
