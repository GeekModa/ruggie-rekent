#!/bin/sh
# Opens the Ruggie Rekent game window in Chrome, or brings it forward if it is already open.
# "open-game.sh reload" also reloads it, so a new version of the game shows up.
URL="http://localhost:${PORT:-8765}/drakenrekenen.html"
has=$(osascript -e 'tell application "Google Chrome" to (count of (every window whose title is "Ruggie Rekent")) > 0' 2>/dev/null)
if [ "$has" = "true" ]; then
  osascript -e 'tell application "Google Chrome"
    set w to first window whose title is "Ruggie Rekent"
    set index of w to 1
    activate
  end tell' >/dev/null
  if [ "$1" = "reload" ]; then
    osascript -e 'tell application "Google Chrome" to tell active tab of (first window whose title is "Ruggie Rekent") to reload' >/dev/null
  fi
else
  open -na "Google Chrome" --args --app="$URL"
fi

# fill the screen (bigger playing field); waits until the window exists
( for i in 1 2 3 4 5 6 7 8 9 10; do
    osascript -e 'tell application "Finder" to set b to bounds of window of desktop' \
      -e 'tell application "Google Chrome" to set bounds of (first window whose title is "Ruggie Rekent") to {0, 25, item 3 of b, item 4 of b}' >/dev/null 2>&1 && exit 0
    sleep 0.6
  done ) &
