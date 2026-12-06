#!/bin/zsh
# Dubbelklik: start de server met Arnaud's stem en open het spel.
cd "$(dirname "$0")"
( sleep 1; open "http://localhost:8765" ) &
python3 server.py
