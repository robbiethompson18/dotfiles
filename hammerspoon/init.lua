-- Hammerspoon Configuration
-- Hyper Mode: Press Shift+F9 (right space) to enter, Escape or Shift+F9 to exit

--------------------------------------------------------------------------------
-- SETTINGS
--------------------------------------------------------------------------------

hs.window.animationDuration = 0
pcall(require, "hs.ipc")

-- Only load the typing-speed keylogger if the cognitive-tests repo is checked out.
local typingLoggerPath = os.getenv("HOME") .. "/repos/cognitive-tests/hammerspoon/typing-speed-logger.lua"
if hs.fs.attributes(typingLoggerPath) then
  TypingSpeedLogger = dofile(typingLoggerPath)
  TypingSpeedLogger.start()
end

--------------------------------------------------------------------------------
-- HYPER MODE (Modal)
--------------------------------------------------------------------------------

local hyperMode = hs.hotkey.modal.new({"shift"}, "F9")

function hyperMode:entered()
  hs.alert.show("Hyper Mode ON", 0.5)
end

function hyperMode:exited()
  hs.alert.show("Hyper Mode OFF", 0.5)
end

-- Exit with Escape or Shift+F9 again
hyperMode:bind("", "escape", function() hyperMode:exit() end)
hyperMode:bind({"shift"}, "F9", function() hyperMode:exit() end)

--------------------------------------------------------------------------------
-- RELOAD CONFIG
--------------------------------------------------------------------------------

hyperMode:bind("", "R", function()
  hyperMode:exit()
  hs.reload()
end)

hs.alert.show("Hammerspoon loaded")

--------------------------------------------------------------------------------
-- WINDOW MANAGEMENT (window positioning, replaces Rectangle)
--------------------------------------------------------------------------------

local function getScreensSortedLeftToRight()
  local screens = hs.screen.allScreens()
  table.sort(screens, function(a, b)
    return a:frame().x < b:frame().x
  end)
  return screens
end

local function unionFrames(a, b)
  local left = math.min(a.x, b.x)
  local top = math.min(a.y, b.y)
  local right = math.max(a.x + a.w, b.x + b.w)
  local bottom = math.max(a.y + a.h, b.y + b.h)

  return {
    x = left,
    y = top,
    w = right - left,
    h = bottom - top,
  }
end

local function expandWindowAcrossTwoScreens()
  local win = hs.window.focusedWindow()
  if not win then return end

  local screens = getScreensSortedLeftToRight()
  if #screens < 2 then
    hs.alert.show("Only one monitor available", 0.5)
    return
  end

  local currentScreen = win:screen()
  local currentIndex = 1
  for i, screen in ipairs(screens) do
    if screen:id() == currentScreen:id() then
      currentIndex = i
      break
    end
  end

  local neighborIndex = currentIndex < #screens and currentIndex + 1 or currentIndex - 1
  win:setFrame(unionFrames(screens[currentIndex]:frame(), screens[neighborIndex]:frame()))
end

hs.hotkey.bind({"ctrl", "alt"}, "J", expandWindowAcrossTwoScreens)

-- Halves + maximize (ctrl+alt, matching Rectangle's recommended shortcuts)
local function snap(unit)
  local win = hs.window.focusedWindow()
  if win then win:moveToUnit(unit) end
end

hs.hotkey.bind({"ctrl", "alt"}, "Left",   function() snap({0,   0,   0.5, 1}) end)
hs.hotkey.bind({"ctrl", "alt"}, "Right",  function() snap({0.5, 0,   0.5, 1}) end)
hs.hotkey.bind({"ctrl", "alt"}, "Up",     function() snap({0,   0,   1,   0.5}) end)
hs.hotkey.bind({"ctrl", "alt"}, "Down",   function() snap({0,   0.5, 1,   0.5}) end)
hs.hotkey.bind({"ctrl", "alt"}, "Return", function()
  local win = hs.window.focusedWindow()
  if win then win:maximize() end
end)

--------------------------------------------------------------------------------
-- WINDOW CYCLING (Vim-style J/K)
--------------------------------------------------------------------------------

local function cycleAppWindows(direction)
  local win = hs.window.focusedWindow()
  if not win then return end

  local app = win:application()
  if not app then return end

  local windows = app:allWindows()
  local visibleWindows = {}
  for _, w in ipairs(windows) do
    if w:isStandard() and w:isVisible() then
      table.insert(visibleWindows, w)
    end
  end

  if #visibleWindows < 2 then return end

  local currentIndex = 1
  for i, w in ipairs(visibleWindows) do
    if w:id() == win:id() then
      currentIndex = i
      break
    end
  end

  local nextIndex
  if direction == "next" then
    nextIndex = currentIndex % #visibleWindows + 1
  else
    nextIndex = (currentIndex - 2) % #visibleWindows + 1
  end

  visibleWindows[nextIndex]:focus()
end

hyperMode:bind("", "J", function()
  cycleAppWindows("next")
  hyperMode:exit()
end)

hyperMode:bind("", "K", function()
  cycleAppWindows("prev")
end)

-- Arrow keys for moving window between monitors
hyperMode:bind("", "Right", function()
  local win = hs.window.focusedWindow()
  if not win then return end
  win:moveToScreen(win:screen():previous())
end)

hyperMode:bind("", "Left", function()
  local win = hs.window.focusedWindow()
  if not win then return end
  win:moveToScreen(win:screen():next())
end)

--------------------------------------------------------------------------------
-- APP LAUNCHERS
--------------------------------------------------------------------------------

local appBindings = {
  I = "iTerm 2",
  V = "Visual Studio Code",
  G = "Google Chrome",
  S = "Slack",
  L = "Signal",
  M = "Messages",
  N = "Notes",
  W = "WhatsApp",
  P = "1Password",
  F = "Finder",
  D = "Microsoft Word",
}

for key, app in pairs(appBindings) do
  hyperMode:bind("", key, function()
    if type(app) == "table" and app.bundleID then
      if hs.application.launchOrFocusByBundleID then
        hs.application.launchOrFocusByBundleID(app.bundleID)
      else
        hs.application.launchOrFocus(app.name or app.bundleID)
      end
    else
      hs.application.launchOrFocus(app)
    end
    hyperMode:exit()
  end)
end

--------------------------------------------------------------------------------
-- INBOX CAPTURE (clipboard -> ~/repos/inbox)
--------------------------------------------------------------------------------

local inboxLogPath = os.getenv("HOME") .. "/Library/Logs/inbox-capture.log"

local function logInbox(line)
  local f = io.open(inboxLogPath, "a")
  if f then
    f:write(os.date("%Y-%m-%d %H:%M:%S") .. " " .. line .. "\n")
    f:close()
  end
end

local function runCapture(kind, label)
  hs.alert.show("Capturing to " .. label .. "...", 1)
  local script = os.getenv("HOME") .. "/repos/inbox/scripts/capture.sh"
  hs.task.new(script, function(exitCode, stdOut, stdErr)
    logInbox("exit=" .. tostring(exitCode) .. " stdout=" .. tostring(stdOut) .. " stderr=" .. tostring(stdErr))
    if exitCode == 0 then
      hs.alert.show("Saved to " .. label, 1.5)
    else
      hs.alert.show("Inbox capture failed: " .. (stdErr or ""), 3)
    end
  end, { kind }):start()
end

local function captureToInbox(kind, label)
  logInbox("hotkey fired: " .. kind)
  local countBefore = hs.pasteboard.changeCount()
  hs.eventtap.keyStroke({"cmd"}, "c")

  local elapsedMs = 0
  local pollMs = 10
  local timeoutMs = 500
  local poller
  poller = hs.timer.doEvery(pollMs / 1000, function()
    elapsedMs = elapsedMs + pollMs
    if hs.pasteboard.changeCount() ~= countBefore or elapsedMs >= timeoutMs then
      poller:stop()
      runCapture(kind, label)
    end
  end)
end

hs.hotkey.bind({"cmd", "shift"}, "9", function() captureToInbox("read-later", "read-later.md") end)
hs.hotkey.bind({"cmd", "shift"}, "0", function() captureToInbox("todo", "todo.md") end)

--------------------------------------------------------------------------------
-- QUICK URLS (type a number, Enter opens a templated URL)
--------------------------------------------------------------------------------

local function promptForUrl(template)
  local chooser
  chooser = hs.chooser.new(function(choice)
    if choice then hs.urlevent.openURL(choice.url) end
  end)
  chooser:queryChangedCallback(function(query)
    local id = query:match("^%s*(%d+)%s*$")
    local url = id and template:format(id)
    chooser:choices(url and {{text = url, url = url}} or {})
  end)
  chooser:placeholderText(template:format("<number>"))
  chooser:show()
end

local function openCorePR() promptForUrl("https://github.com/DeepResponse/core/pull/%s") end
local function openCounterfactualPR()
  promptForUrl("https://github.com/robbiethompson18/counterfactual-investigator-agent-with-olens/pull/%s")
end
hyperMode:bind("", "U", function()
  hyperMode:exit()
  openCorePR()
end)
-- Blog drafts index, served by the local blog dev server through Caddy.
hyperMode:bind("", "B", function()
  hyperMode:exit()
  hs.urlevent.openURLWithBundle("http://robbiewmthompson.localhost/blog/drafts/", "com.google.Chrome")
end)

--------------------------------------------------------------------------------
-- KINESIS MACRO KEYS (hk1-4 send F16-F19; full hk map in kinesis/README.md)
--------------------------------------------------------------------------------

local function typer(text) return function() hs.eventtap.keyStrokes(text) end end

hs.hotkey.bind({}, "f16", typer("robbiethompson2018@gmail.com"))  -- hk1
hs.hotkey.bind({}, "f17", typer("rob0the0nerd@gmail.com"))        -- hk2
hs.hotkey.bind({}, "f18", typer("robbie@asymmetricsecurity.com")) -- hk3
hs.hotkey.bind({}, "f19", openCounterfactualPR)                   -- hk4
-- This repo is public, so the home address lives in dotfiles-private and is read on each press.
local function privateFileTyper(path)
  return function()
    local file = io.open(os.getenv("HOME") .. "/repos/dotfiles-private/" .. path)
    if not file then return hs.alert.show("missing dotfiles-private/" .. path) end
    local text = file:read("*a"):gsub("%s+$", "")
    file:close()
    hs.eventtap.keyStrokes(text)
  end
end

hs.hotkey.bind({}, "f14", privateFileTyper("hammerspoon/address.txt")) -- hk5
-- Open the Google Doc link on the clipboard in gvim (~/repos/gvim, vim-mode Docs editor).
local function openClipboardInGvim()
  local link = (hs.pasteboard.getContents() or ""):gsub("^%s+", ""):gsub("%s+$", "")
  if not link:match("^https://docs%.google%.com/document/d/") then
    return hs.alert.show("clipboard isn't a Google Docs link")
  end
  local encoded = link:gsub("[^%w%-_%.~]", function(c) return string.format("%%%02X", string.byte(c)) end)
  hs.urlevent.openURL("http://docvim.localhost/open?url=" .. encoded)
end
hs.hotkey.bind({}, "f13", openClipboardInGvim)                   -- hk6
-- hk7 is Wispr push-to-talk. Wispr's event tap still sees F20; this no-op just swallows it so
-- iTerm doesn't type F20's escape sequence into the terminal.
hs.hotkey.bind({}, "f20", function() end)                         -- hk7
-- hk8 opens Maccy (clipboard history). Maccy's own popup hotkey is Cmd+Ctrl+C; F15 only gets
-- here because configure-macos-settings.sh turned off the F14/F15 brightness shortcuts.
hs.hotkey.bind({}, "f15", function() hs.eventtap.keyStroke({"cmd", "ctrl"}, "c") end) -- hk8

--------------------------------------------------------------------------------
-- MONITOR FOCUS (move mouse to monitor)
--------------------------------------------------------------------------------

local function focusScreen(screenIndex)
  local screens = getScreensSortedLeftToRight()
  if screenIndex > #screens then return end

  local screen = screens[screenIndex]
  local frame = screen:frame()
  local center = {
    x = frame.x + frame.w / 2,
    y = frame.y + frame.h / 2
  }

  hs.mouse.absolutePosition(center)
  hs.alert.show("Monitor " .. screenIndex .. ": " .. screen:name(), 0.5)
end

-- 1, 2, 3, 4 to focus monitors
hyperMode:bind("", "1", function() focusScreen(1) end)
hyperMode:bind("", "2", function() focusScreen(2) end)
hyperMode:bind("", "3", function() focusScreen(3) end)
hyperMode:bind("", "4", function() focusScreen(4) end)

--------------------------------------------------------------------------------
-- HORIZONTAL SCROLL (mouse thumb buttons, or ctrl+alt+cmd+Left/Right)
--------------------------------------------------------------------------------

local hScrollPixelsPerTick = 25
local hScrollTickSeconds = 0.016

local function scrollHorizontally(direction, speedMultiplier) -- -1 = left, 1 = right
  local pixels = hScrollPixelsPerTick * (speedMultiplier or 1)
  hs.eventtap.event.newScrollEvent({-direction * pixels, 0}, {}, "pixel"):post()
end

-- Buttons 3/4 are the thumb back/forward buttons. Scrolls for as long as one is held.
local thumbButtonDirections = { [3] = -1, [4] = 1 }
local hScrollTimer

-- Global so the tap isn't garbage collected.
ThumbScrollTap = hs.eventtap.new(
  { hs.eventtap.event.types.otherMouseDown, hs.eventtap.event.types.otherMouseUp },
  function(event)
    local button = event:getProperty(hs.eventtap.event.properties.mouseEventButtonNumber)
    local direction = thumbButtonDirections[button]
    if not direction then return false end

    if hScrollTimer then
      hScrollTimer:stop()
      hScrollTimer = nil
    end
    if event:getType() == hs.eventtap.event.types.otherMouseDown then
      scrollHorizontally(direction)
      hScrollTimer = hs.timer.doEvery(hScrollTickSeconds, function() scrollHorizontally(direction) end)
    end
    return true -- swallow, so Chrome doesn't also navigate back/forward
  end
):start()

local function scrollLeft() scrollHorizontally(-1, 2) end
local function scrollRight() scrollHorizontally(1, 2) end
hs.hotkey.bind({"ctrl", "alt", "cmd"}, "Left", scrollLeft, nil, scrollLeft)
hs.hotkey.bind({"ctrl", "alt", "cmd"}, "Right", scrollRight, nil, scrollRight)
