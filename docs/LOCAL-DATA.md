# EDSMT's local data: /state.json

Other tools on your own PC - a stream overlay, a Stream Deck button, a
dashboard - can read what EDSMT is doing from one small JSON document. It
is read-only: EDSMT never reads anything back from it, and nothing written
to it changes EDSMT.

## Where it is

    http://127.0.0.1:<port>/state.json

It is served by EDSMT's streaming server, on this PC only (`127.0.0.1`),
while **Settings > Streamer > Streaming > Serve an OBS
browser source on this PC** is on. The port is the one set there (8765 to
start with). Only with **Second screen** or **Let OBS on my streaming
PC open these pages** switched on in the same place may
another device on your home network read it too. Ask for it as often as once a second; it is worked out fresh
each time.

## What is in it

What the stream pages show, and nothing more. No position on a body
(latitude, longitude) is ever in it. In streamer mode, the system and body
names are hidden in it exactly as they are on screen.

| Field | What it is |
|---|---|
| `app` | Always "EDSMT". |
| `schema` | The shape of this document, 1 for now (see below). |
| `version` | EDSMT's version, as in its title bar. |
| `cmdr` | Your commander's name, from the journal. |
| `system` | The system the session is in (or you are in), as streamer mode allows. |
| `body` | The body, the same way. |
| `session` | The Rhino session: `running` and `paused` (true or false), `seconds` so far and `clock` as text. |
| `tonnes` | What the session has brought up, a list of `commodity` and `tonnes`, most first. |
| `tonnes_total` | All of it added up. |
| `goal` | Your session goal, or null when none is set: `target` and `have` in tonnes, `share` from 0 to 1 and `done`. The strip, panel and bar pages show it as a bar. |
| `merit_goal` | Your session goal in merits, or null when none is set: `target` and `have` in merits, `share` from 0 to 1 and `done`. Shown as a second bar. |
| `mining` | The commodities being mined (the first few): what your rigs are on, or what the session has refined when that is not known. |
| `doing` | What you are doing now, as one line: "Mining Iridium" from the moment rigs are down, "Surveying" in the Rhino with none down, or empty. |
| `cr_hr` | Credits an hour for the session, a whole number; `cr_hr_text` is the same with thousands separators. |
| `merits` | Powerplay merits from the session, or null. `merits_estimated` is true when that figure is worked out rather than read. |
| `rigs_down` | How many of your rigs are down. |
| `nearest` | The nearest deposit not worked out, or null: `commodity`, `distance_m` and `distance` as text, `bearing` in degrees and `compass`. |
| `scope` | What the overlay's scope shows, for the scope page: `heading` in degrees (null when the game gives none, and then north is up), `range_m` and `range` as text for the outer ring, and `marks`, the deposits inside it nearest first, each `commodity`, `distance_m`, `distance` as text, `bearing` in degrees and `spent` (true when worked out). It also carries the fields under *The rest of the scope* below. Never a position on the body. |
| `last_find` | Your newest find, or null: `commodity`, `amount`, `rigs`, `where`, `ago_s` (seconds) and `ago` as text. |
| `colours` | The theme's colours by name, for a page to match EDSMT: `orange`, `amber`, `text`, `dim`, `void`, `green`, `red` and `cyan`, each as #rrggbb. |
| `cards` | The Earnings cards of the cards page, every one, in order: a list of `name`, `figure` as text (a dash when there is none) and `on` (true when it is switched on in Settings). The figures are the Map tab band's. |
| `cards_label` | Which session the cards are of: CURRENT SESSION, CURRENT SESSION - PAUSED or LAST SESSION; empty when there is none to show, and then every figure is a dash. |
| `updated` | When this answer was made, UTC. |

## The rest of the scope

Inside `scope`, what else the overlay's scope draws. Each place is a
`distance_m`, a `distance` as text and a `bearing` in degrees from you, and a
circle is the place of its centre with a `radius_m` in metres. Never a
position on the body.

| Field | What it is |
| --- | --- |
| `rings` | False when distance rings are switched off for the map and scope. |
| `border` | The survey area border, or null: its centre and `radius_m`. Null too when the border is switched off, or none of it falls inside the outer ring. |
| `planning` | The planning circle, or null: its centre, `radius_m`, `room_m` (metres left to its edge, below zero when you are outside it) and `words`, the same as a short line. |
| `waypoints` | The guided survey's points while you drive, a list of `n`, the place, `state` (done, current or todo) and `landed` (true for where you touched down). The current one is listed even when it is past the outer ring. Empty when waypoints are switched off. |
| `arrive_m` | How close counts as reaching the current waypoint, in metres. 0 when there are none. |
| `rigs` | Your rigs that are down inside the outer ring: `label`, the place, `commodity` and `far` (true past your rig warning distance). |
| `markers` | Your free markers inside the outer ring: `n`, the place and `name`, the name you typed or M and its number. While streamer mode is hiding names it is always M and the number. |

## The schema number

`schema` changes only when a field changes meaning or goes away. A field
added keeps the same number, so a tool should ignore fields it does not
know. Check `schema` before relying on the rest; a tool written for 1 should
stop when it sees 2.

## The files in the data folder

Everything EDSMT records is in one folder on your PC,
`%LOCALAPPDATA%\RadioRaxxla\EDSMT`, and three files in it are yours to read
with any other tool - a spreadsheet, a script, a dashboard:

    deposits.csv     your finds, one row each
    locations.csv    the mining location signals you have logged, one row each
    sessions.csv     your Rhino sessions, one row each

They are plain CSV in UTF-8 with a header row, written whole each time
something changes. Treat them as read-only while EDSMT is running: it holds
them in memory and writes over a file changed behind its back. To change a
find, use EDSMT; to bring finds in, use its import. A copy is safe to do
anything with.

The rule for change is the same as for /state.json: a column is never
renamed or given a new meaning and columns keep their order; new ones are
added at the end, and an older file simply has them blank. Read by the
header's names, not by position. Times are UTC, as `2026-12-22T18:02:00Z`.
A list inside one cell is `name:number` pairs split by semicolons, such as
`Platinum:96;Gold:54`.

Unlike /state.json these files are your own records and do hold positions
on a body (`lat`, `lon`). Share them as you would the finds themselves.

### deposits.csv

| Column | What it is |
|---|---|
| `id` | The row's own id; it never changes. |
| `system`, `body` | Where the deposit is. |
| `location` | Which mining location signal it sits in. |
| `commodity` | What it is a deposit of. |
| `rigs` | How many rigs it took, blank until known. |
| `density` | How concentrated it is: Low, Medium or High. |
| `amount` | How much is left: Depleted, Low, Medium or High. |
| `lat`, `lon` | Its position on the body, in degrees. |
| `temperature_k`, `planet_class`, `gravity`, `atmosphere`, `volcanism` | The body, as the game's scan described it. |
| `status` | `reported`, or `verified` once it has been confirmed. |
| `verified_by`, `verified_at` | Who confirmed it and when. |
| `recorded` | When you marked it. |
| `cmdr` | The commander who marked it. |
| `notes` | Your notes, and the dated lines EDSMT adds. |
| `mined` | Tonnes refined on it since it was last worked out, by commodity. |
| `cycles` | Its own commodity's tonnes each time it was worked out, as `date=tonnes` pairs. |
| `rigs_fit` | How many rigs fit on it. |
| `cycle_reads` | The Amount, Density and rigs read for each time it was worked out, as `date=tonnes\|amount\|density\|rigs`. |
| `depleted_at` | When it was first marked depleted. |
| `rechecks` | Each later look that found it still depleted, split by semicolons. |
| `mined_at` | The last tonne refined standing on it. |
| `checked_at` | The last time you confirmed it was still there. |
| `updated` | The last time anything on the row changed. |
| `terrain` | How it drives: Easy, Slow, Rough or Not drivable. |
| `system_address`, `body_id` | The game's own numbers for the system and for the body in it. |

### locations.csv

| Column | What it is |
|---|---|
| `id` | The row's own id. |
| `system`, `body` | Where the signal is. |
| `location` | The number the game gave the signal. |
| `lat`, `lon` | Where you were when you logged it. |
| `radius_m` | The body's radius in metres. |
| `commodities` | What the signal says may be inside, split by semicolons. |
| `depleted` | Which of those it says are worked out. |
| `temperature_k`, `planet_class`, `gravity`, `atmosphere`, `volcanism` | The body, as the game's scan described it. |
| `recorded` | When you logged it. |
| `cmdr` | The commander who logged it. |
| `notes` | Your notes. |

### sessions.csv

| Column | What it is |
|---|---|
| `id` | The row's own id. |
| `started`, `ended` | The first and the last thing that happened in the session. |
| `closed` | When it was closed; blank while it is still running. |
| `system`, `body` | Where it was mined. |
| `station`, `sold_in` | Where it was sold, and the system that station is in. |
| `mined` | What came out of the ground, by commodity. |
| `aboard` | What was already in the holds when EDSMT first looked, the same way. |
| `sold` | What was sold, the same way. |
| `credits` | Every sale added up. |
| `cost` | What was paid for any of it in the first place. |
| `cr_hr` | Credits an hour. |
| `sales` | How many sales there were. |
| `cmdr` | The commander. |
| `notes` | Your notes. |
| `kind` | `rhino` for a Rhino session. |
| `transferred` | What went across to the ship, by commodity. |
| `trips` | How many times the Rhino went out. |
| `paused` | Seconds spent paused, left out of the rate. |
| `paused_at` | When the pause in progress began; blank if running. |
| `started_by`, `ended_by` | What opened and what closed it. |
| `rhinos` | The session split per Rhino, as JSON. |
| `ship_hold` | The ship's tonnes as the Rhino went out and after it came aboard, as `before>after`. |
| `lost` | Cargo thrown out in the session, by commodity. |
| `trip_from` | When the trip began, so search and flight count in the trip rate. |

The other files in the folder (settings, the rigs that are down, caches and
logs) are EDSMT's own working files: their shape can change with any
version, and nothing should depend on it.
