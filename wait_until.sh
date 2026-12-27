#!/bin/bash
# Wait until HH:MM tonight, Pacific time. Returns at once if that has passed, including after midnight.
export TZ=America/Los_Angeles
now=${NOW:-$(date +%s)}
target=$(date -d "$(date -d "@$((now - 43200))" +%F) $1" +%s)
wait=$((target > now ? target - now : 0))
echo "Waiting $wait seconds for $1 Pacific"
[ -n "$NOW" ] || sleep "$wait"
