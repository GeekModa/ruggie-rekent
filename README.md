# Ruggie Rekent

A Flemish (nl-BE) maths game for a 5-year-old: addition up to 20, plus the tens doubles (10+10 … 40+40), with a dragon theme.

## Games
- **Drakenhuisje**: practice and a test with egg nests (tens shown as boxes of 10).
- **Winkeltje**: pay with 1-cent and 10-cent coins.
- **Schattenjacht**: find and count treasures on an island.
- **Sportverhaal**: short sport stories with sums.
- **Drakenaanval**: dragons fly in saying a sum; the child says the answer out loud and Rexie shoots an arrow. Three rotating worlds (volcano, meadow, road).

## How it learns
- Every sum is tracked on its own (known / almost / learning). Rounds are mostly sums still being learned.
- A new sum is added only when fewer than 3 are still being learned (max 1 per day).
- Stars only count sums not yet known, answered right within ~5 s. Screen time (TV or tablet) is earned for the evening, with a small "now" bonus for two perfect rounds in a row.
- A clock side quest (minutes and hours) about every third round.
- Parent screen (⚙️) shows the status of every sum and lets you push sums into practice.

## Running it (Mac)
```
python3 server.py      # then open http://localhost:8765
```
- Voices: Azure Text-to-Speech (nl-BE Arnaud / Dena). Speech recognition: Azure Speech (nl-BE) with Chrome's recognition as fallback.
- The Azure key is read from `AZURE_SPEECH_KEY` or the macOS Keychain item `AzureSpeech`; region from `AZURE_SPEECH_REGION` (default `francecentral`). The key never reaches the page: the server hands out 10-minute tokens at `/stoken`.
- `open-game.sh` opens the game as a full-screen Chrome app window. On the author's Mac it is started by the Hammerspoon text trigger `ruggg`.
- Every recognised answer is logged to `server.log` (`/heard` lines) to tune recognition for the child's pronunciation.

`lib/speech-sdk.min.js` is the Microsoft Cognitive Services Speech SDK for the browser (MIT licence), kept locally so the game does not depend on a CDN.
