---
name: todo
description:
  Show, add to, change or finish tasks on the list Claude works through every morning at 6 AM and
  texts Robbie about. Use when Robbie runs /todo, or asks you to keep track of, chase, follow up on
  or remind him about something over days.
argument-hint: "[nothing to see the list | a new task | done <task> | a change to a task]"
---

# Robbie's daily task list

The list is `~/repos/dotfiles-private/claude-notes/tasks.md`. Its intro has the fields each task
needs. `~/repos/dotfiles/bin/claude-tasks` runs it daily at 6 AM on the MacBook Pro.

Start with `git -C ~/repos/dotfiles-private pull --rebase --autostash`, then read the file.

- **No argument:** list the active tasks, one or two lines each: name, next step and its date.
  Soonest first, and flag anything overdue. Change nothing.
- **A new task:** add it under Active in the same format as the others. If it's already there,
  update that one.
- **Done:** move the task to Done with a closing log line.
- **A change:** edit the task, and add a log line if something happened.

## Writing a task

The 6 AM run is a fresh Claude that knows only what the file says. Write out names, addresses,
links, Gmail thread ids and absolute dates (with the weekday). Look up what you can yourself.

That run can only search and read Gmail, edit the list, text Robbie, and reply in an existing email
thread after he approves the wording. It has no web, browser, calendar or other files. If a task
needs more than that, write it as a reminder to Robbie, and tell him so.

Work out "Done when" and the first date from what he said. Ask only if you can't make a sensible
guess. Passwords, card numbers and the like never go in the file.

## Saving

Commit only `claude-notes/tasks.md` and push, without asking. The daily run doesn't commit its own
edits, so the diff may include some: keep them.

Nothing pulls this repo automatically on the MacBook Pro (`Roberts-MacBook-Pro`). If you are on
another machine, tell Robbie the 6 AM run won't see the change until someone pulls there.

Then show him the task as saved, in a few lines, with the date he'll next hear about it.
