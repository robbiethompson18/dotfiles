-- Native notifications when a Claude Code session stops or waits on Robbie.
--
-- bin/cc-state writes each iTerm pane's state to ~/.cache/cc-state/<session uuid>.label, the
-- words behind a blocking state to .why, non-blocking questions to .question and, each time Claude
-- stops, a status line and the start of its last message to .stopped. This watches that folder and
-- posts a notification whenever a pane moves into blocked (or the words change), its non-blocking
-- questions change, or Claude stops. Title is the pane's name plus the state, body is the words.
-- Clicking focuses the pane; replying types the reply into it and presses Enter.

local stateDir = os.getenv("HOME") .. "/.cache/cc-state/"
local blockingStates = { blocked = "BLOCKED" }

local function readFile(path)
  local f = io.open(path)
  if not f then return nil end
  local text = f:read("*a"):gsub("%s+$", "")
  f:close()
  return text ~= "" and text or nil
end

-- What a pane is waiting on: "<state>\n<words>" for a blocking state, nil otherwise; the questions; and
-- when Claude last stopped (the time, since two stops can have the same words).
local function snapshot(uuid)
  local state = readFile(stateDir .. uuid .. ".label")
  local blocking = blockingStates[state] and (state .. "\n" .. (readFile(stateDir .. uuid .. ".why") or "")) or nil
  return {
    blocking = blocking,
    question = readFile(stateDir .. uuid .. ".question"),
    stoppedAt = hs.fs.attributes(stateDir .. uuid .. ".stopped", "modification"),
  }
end

-- uuid is passed as argv, never spliced into the script, so no quoting to get wrong.
local findSession = [[
on findSession(uuid)
  tell application "iTerm2"
    repeat with w in windows
      repeat with t in tabs of w
        repeat with s in sessions of t
          if unique id of s is uuid then return {w, t, s}
        end repeat
      end repeat
    end repeat
  end tell
  error "no iTerm2 session " & uuid
end findSession
]]

local scripts = {
  name = findSession .. [[
on run argv
  tell application "iTerm2" to return name of item 3 of my findSession(item 1 of argv)
end run]],
  focus = findSession .. [[
on run argv
  set {w, t, s} to my findSession(item 1 of argv)
  tell application "iTerm2"
    select w
    select t
    select s
    activate
  end tell
end run]],
  -- Claude Code reads text and Enter arriving in one chunk as a paste, which adds a newline instead
  -- of submitting, so Enter goes in a second write.
  reply = findSession .. [[
on run argv
  set s to item 3 of my findSession(item 1 of argv)
  tell application "iTerm2"
    tell s to write text (item 2 of argv) newline no
    delay 0.3
    tell s to write text ""
  end tell
end run]],
}

local function osascript(script, args, done)
  hs.task.new("/usr/bin/osascript", function(exitCode, stdOut, stdErr)
    if exitCode ~= 0 then print("cc-notify: osascript failed: " .. stdErr) end
    if done then done(exitCode == 0 and stdOut:gsub("%s+$", "") or nil) end
  end, { "-e", script, table.unpack(args) }):start()
end

-- Keyed by notification so the callback knows which pane it belongs to. Lost on reload, so
-- clicking or replying to a notification from before a reload does nothing.
local paneOf = {}

local function onActivate(notification)
  local uuid = paneOf[notification]
  if not uuid then return end
  if notification:activationType() == hs.notify.activationTypes.replied then
    osascript(scripts.reply, { uuid, notification:response() })
  else
    osascript(scripts.focus, { uuid })
  end
end

local function notify(uuid, status, words)
  osascript(scripts.name, { uuid }, function(name)
    -- iTerm2 appends the running job, e.g. "Fix the parser (claude)".
    name = name and name:gsub("%s*%([^()]*%)$", "") or "Claude"
    local notification = hs.notify.new(onActivate, {
      title = name .. " · " .. status,
      informativeText = words,
      hasReplyButton = true,
      responsePlaceholder = "Reply to Claude",
      withdrawAfter = 3, -- gone from screen and Notification Center after 3 s
      alwaysPresent = true,
    })
    paneOf[notification] = uuid
    notification:send()
  end)
end

-- Seed from what is already on disk, so a reload doesn't re-announce everything.
local seen = {}
for file in hs.fs.dir(stateDir) do
  local uuid = file:match("^(.+)%.label$") or file:match("^(.+)%.question$") or file:match("^(.+)%.stopped$")
  if uuid and not seen[uuid] then seen[uuid] = snapshot(uuid) end
end

-- Panes whose blocked notification went out since Claude last stopped. That stop is not announced
-- again: Claude runs `cc-state blocked` and then ends its turn, which would notify twice.
local announcedBlocked = {}

local function check(uuid)
  local now, before = snapshot(uuid), seen[uuid] or {}
  seen[uuid] = now
  if now.blocking and now.blocking ~= before.blocking then
    local state, words = now.blocking:match("^(.-)\n(.*)$")
    notify(uuid, blockingStates[state], words ~= "" and words or "(no reason given)")
    announcedBlocked[uuid] = true
  end
  if now.question and now.question ~= before.question then
    notify(uuid, "NON-BLOCKING QUESTION", now.question)
  end
  if now.stoppedAt and now.stoppedAt ~= before.stoppedAt then
    if not (now.blocking and announcedBlocked[uuid]) then
      local status, words = (readFile(stateDir .. uuid .. ".stopped") or "STOPPED"):match("^([^\n]*)\n?(.*)$")
      notify(uuid, status, words)
    end
    announcedBlocked[uuid] = nil
  end
end

-- cc-state writes .why and .label as separate files; wait for the burst to settle before reading.
local pending = {}
local settle = hs.timer.delayed.new(0.3, function()
  for uuid in pairs(pending) do check(uuid) end
  pending = {}
end)

-- Global so it isn't garbage collected.
CcNotifyWatcher = hs.pathwatcher.new(stateDir, function(paths)
  for _, path in ipairs(paths) do
    local uuid = path:match("([^/]+)%.%a+$")
    if uuid then pending[uuid] = true end
  end
  settle:start()
end):start()
