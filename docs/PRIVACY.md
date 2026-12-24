# Privacy: what EDSMT shares, and what it never does

EDSMT reads the files the game writes and sends some of what it reads to the
Radio Raxxla community service. This page says which parts. `SECURITY.md`
has the technical detail.

## Always shared

**Every find is shared, with your CMDR name.** There is no switch for this and
no account: the community map is made of everybody's finds. The name is the
one in the game's journal. With each find go its system, body and position,
the commodity, density, amount and number of rigs, the terrain if you marked
it, facts about the body, and
when it was found. A find an older version saved while sharing was off stays
on this PC and is never sent. One that could not be sent for want of a
connection goes later, with the time it was made. So do:

- reports on a deposit: worked out, still there or grown back, what it held,
  and how its rigs were laid out;
- the materials you note as seen at a mining location with no deposit marked, or
  give a location you add by hand with its signal number:
  the system, body, location number and commodity, with no position. Take one
  off the location's list and it is taken off the map too;
- the prices at markets you open, but never those of your own carrier or
  your squadron's, which would say where it is;
- your points on the community leaderboard, until you press **Leave** in the
  Leaderboard window;
- what you search for, and the system you are in when you ask for results
  near you;
- a random key made for this copy of EDSMT, sent with each request. It says
  nothing about you.

## Shared until you switch it off

- **Mining signals to EDDN**, the network other Elite tools read: how many
  mining locations a body has, with your CMDR name.
- **The in-game wing link**: in a wing, your system, body, position, heading,
  SRV and rigs, the ground you have swept, your finds nearby and where your
  survey is centred, with its border, go to wingmates who run EDSMT and have you
  in their wing. So do
  your Rhino session's tonnes and the credits it sold for, unless you switch
  that off in Settings. Only the commanders on the link get them; they are
  never public.
  Kept for no more than two minutes after your last update.
  Each wingmate's own copy of EDSMT also keeps, on their PC, the ground swept
  on a body and the survey areas set there while you were linked, with no name
  on them.
- **Downloading a new version** when the update check finds one. The check
  itself always runs; neither carries your name.

## Sent only if you switch it on

- **Wing link by code**: the same as the wing link, outside a wing.
- **Live status** for the Radio Raxxla Twitch bot: your system and body (never
  a position, and never while streamer mode hides them), ship, ranks and
  session.
- **Help fix EDSMT**: a support bundle after each Rhino session, sent to the
  Radio Raxxla team. **Send it to the Radio Raxxla team** sends one by hand.
  A bundle holds your settings with every key and address taken out, the
  app's logs, the log of mining events and a list of the data folder.
- **Powerplay rank and merits on the leaderboard**: your Power, rank, total
  merits and the merits sales paid.
- **Squadron share**: your carrier, its orders, your Powerplay rank and merits
  and the tonnage you haul to builds, to your squadron's site only.
- **Inara**, with your own API key: your CMDR name and where you are and touch
  down, to Inara only.
- **EDSM**, with your own API key: your jumps, docks and scans, as the game
  writes those lines, with your CMDR name, to EDSM only. What others can see
  of them is set on EDSM.
- **Discord webhooks** you add: your finds or sessions, straight from your PC
  to your own channel. **Rich Presence** talks to the Discord app on your PC.
- **Badges on your member page**: the names of the badges you have earned,
  with your CMDR name. Switching it off takes them down.
- **Linking your Discord** with the code from /edsmt link: your CMDR name. The
  community map keeps your Discord id beside it, so Good and Bad under a find
  in the Radio Raxxla Discord count as yours. /edsmt unlink deletes it.
- **Linking your Radio Raxxla account**: the pairing code, the tool's
  name, this computer's name and your CMDR name. If your membership includes
  supporter voices, EDSMT also tells the community service that this CMDR is
  a supporter. If the Radio Raxxla team has made you a tester, it does the
  same for that, and Settings > About thanks you by CMDR name in everybody's
  copy.

## Never sent

- Your Frontier account or password. EDSMT never asks for them.
- Any password, or Discord's own sign-in token.
- Anything from the game's memory: EDSMT never reads it, and presses no key in
  the game.
- Your journal files themselves, or anybody's chat.
- Anything your microphone hears. It is not used unless you switch on spoken
  orders, and then Windows listens on your PC and no sound is kept.
- Your Frontier ID, your credit balance or your carrier's finances.
- Your notes, sessions and earnings records, unless you send them yourself.

## A copy of it, or having it deleted

You can have a copy of everything the community service holds under your CMDR
name, or have it deleted. Write to privacy@radioraxxla.com with your CMDR
name; the answer comes within one month. You will be asked to show that you
are that commander, because a name typed in an email proves nothing.

- **Deleted** means your leaderboard place, badges, Discord link, squadron
  share, support bundles and anything else about you. Your finds stay on the
  map with no name on them, or come off the map as well: say which you want.
- Discord posts already made keep the name they were posted with, and the
  service's own backups keep it until they are replaced.
- What you find after that is shared under your name again if you go on using
  EDSMT.

Your own data stays in the EDSMT data folder on your PC (on Windows,
`%LOCALAPPDATA%\RadioRaxxla\EDSMT`).
