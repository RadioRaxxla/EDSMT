"""Run every check. No display, no Tkinter, no Elite Dangerous required.

    python tests/run_all.py

This is what has to pass before a release. GUI code cannot be executed in
CI, so the widgets are stubbed and the real logic underneath is driven with
synthetic Status.json and Journal.*.log files.
"""
import os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# Every check runs with its own %LOCALAPPDATA%, so nothing it does can reach
# the commander's real data folder, whoever runs the build. This is the net
# under all of them.
os.environ["LOCALAPPDATA"] = os.path.join(
    tempfile.mkdtemp(prefix="edsmt-checks-"), "appdata")
# The same net on Linux (1.10039), where the data folder follows
# $XDG_DATA_HOME.
os.environ["XDG_DATA_HOME"] = os.path.join(os.environ["LOCALAPPDATA"], "xdg")
# The backup folder and Documents are not under either, so both follow these
# as well, and no check can reach the real ones.
os.environ["EDSMT_BACKUP_DIR"] = os.path.join(
    os.path.dirname(os.environ["LOCALAPPDATA"]), "backup")
os.environ["EDSMT_DOCUMENTS_DIR"] = os.path.join(
    os.path.dirname(os.environ["LOCALAPPDATA"]), "Documents")
# No check reaches the internet either (1.10042). tests/offline holds a
# sitecustomize.py, which Python loads by itself in every check started from
# here, and it lets a check connect to this machine only.
os.environ["PYTHONPATH"] = os.pathsep.join(
    [os.path.join(HERE, "offline")] + [p for p in [os.environ.get("PYTHONPATH", "")] if p])
CHECKS = [
    ("no check reaches the internet", "test_offline.py"),
    ("survey model and plan view", "test_core.py"),
    ("a full session on Ega 1", "test_app.py"),
    ("every backlog row is really built", "test_backlog.py"),
    ("the in-game overlay", "test_overlay.py"),
    ("nothing shadows a toolkit method", "test_shadowing.py"),
    ("every window actually builds", "test_wiring.py"),
    ("every customtkinter call is valid", "test_ctk_api.py"),
    ("the bundle is fit to ship", "test_packaging.py"),
    ("the surveyed-ground map", "test_coverage.py"),
    ("where to land", "test_land.py"),
    ("updates download, install on a click", "test_update.py"),
    ("rigs down, and too far from them", "test_rigs.py"),
    ("the map opens on the signal, keys and flashes", "test_signal_view.py"),
    ("what is aboard, and where to sell it", "test_hold.py"),
    ("the guide, rig types and the targeted signal", "test_guide.py"),
    ("themes for the app and the overlay", "test_themes.py"),
    ("UK English, everywhere it is read", "test_spelling.py"),
    ("my sites, on every body", "test_sites.py"),
    ("what the testers hit on 1.10029", "test_field.py"),
    ("what 1.10031 adds", "test_110031.py"),
    ("what 1.10032 adds", "test_110032.py"),
    ("what 1.10033 adds", "test_110033.py"),
    ("what 1.10034 adds", "test_110034.py"),
    ("what 1.10035 fixes", "test_110035.py"),
    ("1.10035: the map, the scope and the rig radar", "test_110035_map.py"),
    ("1.10035: hold, session ledger, map picture and Discord", "test_110035_output.py"),
    ("1.10035: Find filters, body search and Powerplay", "test_110035_search.py"),
    ("1.10035: guided survey, pointers, orbit line, rig radar band and planner", "test_110035_survey.py"),
    ("1.10035: one stop for the whole hold, within N jumps, price trends", "test_110035_sell.py"),
    ("1.10035: marking from range, chat commands, joystick buttons and the long press", "test_110035_input.py"),
    ("1.10035: imports, regrowth, My sites bin and stars, map filters, prompts", "test_110035_sites.py"),
    ("1.10036: the community leaderboard", "test_110036_leaderboard.py"),
    ("1.10036: regrowth and rig spacing measured by the community", "test_110036_crowd.py"),
    ("1.10036: the tools as tabs of the main window", "test_110036_tabs.py"),
    ("1.10036: journal-check fixes and the pre-sale line", "test_110036_journal.py"),
    ("1.10036: the rig button from the game's own binds", "test_110036_binds.py"),
    ("1.10036: Find past 500, merits earned on Earnings", "test_110036_find.py"),
    ("1.10036: mining bodies near me, galaxy-wide, with ground odds", "test_110036_galaxy.py"),
    ("1.10037: the results box no longer loops itself to death", "test_110037_scroll.py"),
    ("1.10038: Find one search at a time, and any tool tab pops out", "test_110038_find.py"),
    ("1.10038: Earnings in four pages, and short Why cells", "test_110038_earnings.py"),
    ("1.10038: the leaderboard's three views, far from Sol, your standing", "test_110038_board.py"),
    ("1.10038: the mining location you are in, without targeting it", "test_110038_zone.py"),
    ("1.10039: the overlay boxes change shape - a keystone and a bend", "test_110039_warp.py"),
    ("1.10039: Powerplay themes, match my in-game HUD colours, the Theme tab", "test_110039_theme.py"),
    ("1.10039: Linux - the journal in a Wine prefix, joystick, hotkeys, overlay, packaging", "test_110039_linux.py"),
    ("1.10040: one build per version, on the website and on GitHub alike", "test_110040_release_pipeline.py"),
    ("1.10040: the EDSMT page looks like the rest of radioraxxla.com, with the weekly update", "test_110040_site.py"),
    ("1.10040: the welcome window, the EDSMT logo and Help", "test_110040_welcome.py"),
    ("1.10040: the overlay uses the app theme", "test_110040_overlay_theme.py"),
    ("1.10040: status strip, chevron tabs, shortcut bar, spacing and theme arrows", "test_110040_chrome.py"),
    ("1.10040: a launcher can see EDSMT is running", "test_110040_hub.py"),
    ("1.10040: several Discord webhooks of your own, every address a secret", "test_110040_webhooks.py"),
    ("1.10040: streamer mode - names hidden for a delay, posts held, bigger text", "test_110040_streamer.py"),
    ("1.10040: the session on a stream - the OBS page, the viewer card, the session card, the text shadow", "test_110040_stream.py"),
    ("1.10040: the EDSMT logo is the icon in both builds, the installer and the favicon", "test_110040_logo_build.py"),
    ("1.10040: the settings a new install starts with", "test_110040_defaults.py"),
    ("1.10040: EDSMT's own address, with the first one as a fallback", "test_110040_address.py"),
    ("1.10040: a dark backdrop behind the overlay on bright ground", "test_110040_backdrop.py"),
    ("1.10040: pairing with the member page on radioraxxla.com", "test_110040_pairing.py"),
    ("1.10040: one tick chain, however often tick is called", "test_110040_tick.py"),
    ("1.10040: a site card from Find and Where to land", "test_110040_sitecard.py"),
    ("1.10040: the ship minimap - the scope up by itself low over a body with finds", "test_110040_shipview.py"),
    ("1.10040: signed updates - version.json signed on the build machine, checked by the app", "test_110040_signed.py"),
    ("1.10040: the scope comes back once every pin has a rig on it", "test_110040_plan_done.py"),
    ("1.10040: a site takes twelve rigs - two Rhinos' worth - the Rhino itself still six", "test_110040_rigs.py"),
    ("1.10040: Share my week - your week on the surface as a card from the community map", "test_110040_weekcard.py"),
    ("1.10040: the squadron share - carriers, orders, Powerplay and hauling to your squadron's site, off by default", "test_110040_squadron.py"),
    ("1.10040: mining locations to EDDN - live FSS events only, cross-checked, one schema", "test_110040_eddn.py"),
    ("1.10040: one signal as a CSV file - deposits, centre, border, traces, pins, drive", "test_110040_signal_csv.py"),
    ("1.10040: Celestia, the main voice - comms that follow ship, SRV and on foot", "test_110040_celestia.py"),
    ("1.10040: Celestia's cues - voice-pack reminders, reactions and asides from the journal", "test_110040_voicecues.py"),
    ("1.10040: this copy's own key for the community map, kept and sent, never shown", "test_110040_install_key.py"),
    ("1.10040: the 4.5 km planning circle on the map and the scope", "test_110040_planning_circle.py"),
    ("1.10040: /state.json for other tools - schema, version, every field written up", "test_110040_local_data.py"),
    ("1.10040: Discord Rich Presence - the session on your profile, 15 s apart, streamer mode kept", "test_110040_rich_presence.py"),
    ("1.10040: best to mine, the Value sort, by ground, the location line worth most first", "test_110040_bestmine.py"),
    ("1.10040: good and bad marks on a shared site, kept until they can be sent", "test_110040_marks.py"),
    ("1.10040: you on the map and the scope in a colour of your own", "test_110040_srv_colour.py"),
    ("1.10040: the wing - linked from the in-game wing, one shared survey, pins split", "test_110040_wing.py"),
    ("1.10040: the wing on the map, the scope and in Settings", "test_110040_wing_gui.py"),
    ("1.10040: choose which materials the commodity lists offer", "test_110040_materials.py"),
    ("1.10040: Find's Powerplay search, mine-to-sell rows for a goal", "test_110040_powerplay.py"),
    ("1.10040: Voice Mode, spoken directions, the proximity sonar and a VoiceAttack profile", "test_110040_voice.py"),
    ("1.10040: the big tables on the tree view, 2,000 rows drawn and scrolled in a budget", "test_110040_tables.py"),
    ("1.10040: the journal read in chunks off the window's thread, timed", "test_110040_speed.py"),
    ("1.10040: the journal's own checks on a session - transfers, Statistics, ejected tonnes, trace, prices", "test_110040_journal_rows.py"),
    ("1.10041: a find never leaves without the CMDR name - looked up, held, then sent", "test_110041_nameless.py"),
    ("1.10041: HTTPS no longer refused over a run-out certificate left in the Windows store", "test_110041_certs.py"),
    ("1.10041: the libraries' licences go with every form EDSMT ships in", "test_110041_notices.py"),
    ("1.10041: a release page is short, and links to the full patch notes", "test_110041_release_notes.py"),
    ("1.10041: the wing link is not called beta; Rich Presence in Discord's own words", "test_110041_words.py"),
    ("1.10042: a closed window takes its timers with it", "test_110042_timers.py"),
    ("1.10042: everything recorded, read as system, body, location, deposit", "test_110042_sitetree.py"),
    ("1.10042: My sites lists the picked site's deposits - rigs, from centre, mined, est. left", "test_110042_datawindow.py"),
    ("1.10042: Last there is the day you were there, not the day of an import", "test_110042_lastthere.py"),
    ("1.10042: the one-file program restarts and updates itself cleanly", "test_110042_restart.py"),
    ("1.10042: how long a hold counts as a rig placed is a setting, 1 to 5 seconds", "test_110042_righold.py"),
    ("1.10042: the stream card says what you are doing now, from the first rig down", "test_110042_doing.py"),
    ("1.10042: a voice that cannot speak says why, and Test voice waits for the result", "test_110042_voicefault.py"),
    ("1.10042: more than one take of a recorded line, never the one played last", "test_110042_takes.py"),
    ("1.10042: live status for the Twitch bot - the ranks, the status, when it is sent", "test_110042_now.py"),
    ("1.10042: Do you want EDSMT to speak? asked once, before any voice", "test_110042_voiceask.py"),
    ("1.10042: an Audio tab holds every voice and sound setting", "test_110042_audiotab.py"),
    ("1.10042: Flight controller and Radio Raxxla on-air play their recordings, as Celestia does, and nothing without them", "test_110042_themes.py"),
    ("1.10042: numbers, distances and directions from building blocks, joined with no gap, else not said", "test_110042_blocks.py"),
    ("1.10042: an output device for the voice and sounds, the default when it is gone", "test_110042_device.py"),
    ("1.10042: the Powerplay tool and the Leaderboard no longer hold the window - a search off its thread, twenty rows a page", "test_110042_powerplay.py"),
    ("1.10042: the source zip holds the whole project, new files included", "test_110042_sourcezip.py"),
    ("1.10042: every link to the source points at RadioRaxxla/EDSMT, where the repository now lives", "test_110042_repohome.py"),
    ("1.10042: EDSMT in numbers on the page - the community map's own counts, nothing written in by hand", "test_110042_sitestats.py"),
    ("1.10042: the HCS Voice Packs link, always shown with what it is", "test_110042_hcs.py"),
    ("1.10042: the map explained - a key, a switch for every layer, right-click to remove, LANDED, you in white", "test_110042_mapkey.py"),
    ("1.10042: the scope - scale bar, centre, km2, keys behind a switch, zoom kept; skip this pin; chat words", "test_110042_scope.py"),
    ("1.10042: the tour's card stays in the window, clear of what it names, and its ring moves nothing", "test_110042_tour.py"),
    ("1.10042: the data window's records - systems, grounds, locations folding, top patch first, the deposit card", "test_110042_datatree.py"),
    ("1.10042: the data window's parts - your own marks, guiding to any body, worth mining, pictures of sites and areas", "test_110042_dataparts.py"),
    ("1.10042: My sites is the one data window - places, deposits, card, map, guiding, marks, a key", "test_110042_dataview.py"),
    ("1.10042: backups at every start, map picture count", "test_110042_backups.py"),
    ("1.10042: SRV fuel, tonnes an hour and merits on the STATUS box", "test_110042_statuslines.py"),
    ("1.10042: how long the Rhino and the ship take to fill", "test_110042_filltimer.py"),
    ("1.10042: tonnes left for everyone - your own figure, the range, \"not measured yet\"", "test_110042_tonnesleft.py"),
    ("1.10042: keeping the map right - still there? asked once, the visited list, Due a check, may be back, the first tonne takes the mark off", "test_110042_checks.py"),
    ("1.10042: settings to and from a file", "test_110042_settingsfile.py"),
    ("1.10042: what did it say - the last 50 spoken lines", "test_110042_voicehistory.py"),
    ("1.10042: Export CSV on Earnings and Find", "test_110042_csvexport.py"),
    ("1.10042: Rhino totals and the wing line on Earnings", "test_110042_wingtotals.py"),
    ("1.10042: the previous program file kept for going back", "test_110042_rollback.py"),
    ("1.10042: the import finished - found by itself, tonnes, dates, marks, maps, others' finds kept apart, what is new since", "test_110042_import.py"),
    ("1.10042: the build workflow - artifacts on tags and manual runs only, both Windows files and the Linux file from the tag, the racing test waits", "test_110042_workflow.py"),
    ("1.2: when the new Basic lines are said - value, rich patch, selling here, hold full, left, due a check, live status, ribbons", "test_12_basiccues.py"),
    ("1.2: the app says each new Basic line where it belongs, once for what it is about", "test_12_basiclines.py"),
    ("1.2: how full each rig is, counted from the journal - 12 a rig, ~ when rigs share a commodity", "test_12_rigfill.py"),
    ("1.2: Still there? and Due a check for other commanders' finds - the answer goes on the map", "test_12_theirs.py"),
    ("1.2: called 1.2, 1.20000 underneath, so every older copy is offered it", "test_12_version.py"),
    ("1.2: the voices, sounds and logo are Radio Raxxla's, for use within EDSMT only", "test_12_assets.py"),
    ("1.201: the release card reads as sentences, not a column broken at 80", "test_1201_card.py"),
    ("1.201: supporter voice packs - fetched for a grant or a staff key, kept sealed, played from memory; the free install holds the Basic lines", "test_1201_packs.py"),
    ("1.201: a tester's notes - Show opens the deposit, DEPLETED and the day on the map, Deposit depleted and Location depleted", "test_1201_tester.py"),
    ("1.201: the voice picked is the only one heard - a line it has no recording of is not said, never read by another", "test_1201_voice_own.py"),
    ("1.201: supporter voices come whole - a pack in one file, each recording checked and sealed, on a thread of its own", "test_1201_packs_whole.py"),
    ("1.201: recordings fetched one at a time go a few at a time - a pause between, stopped at once when the map is busy, carried on after", "test_1201_packs_pace.py"),
    ("1.202: the release card lists what is new, changed and fixed, under the opening lines", "test_1202_card.py"),
    ("1.202: SRV fuel reads the Rhino's own tank", "test_1202_fuel.py"),
    ("1.202: a find on the map under your CMDR name is yours - brought back, UPDATE on any deposit, MARK beside one asks, staff take one off", "test_1202_ownfinds.py"),
    ("1.202: Still there? is for coming back to a site, not for working it", "test_1202_stay.py"),
    ("1.202: sonar off, overlay only in the Rhino for a new install, testers, Inara said once with since when, three Earnings cards", "test_1202_small.py"),
    ("1.202: first steps on the welcome window, by the website's addresses", "test_1202_firststeps.py"),
    ("1.202: the session's merits from what a tonne has been paid", "test_1202_merits.py"),
    ("1.202: the rig spacing warning says what it measures", "test_1202_rigspacing.py"),
    ("1.202: Where it counts says how old each state is", "test_1202_powerage.py"),
    ("1.202: one label on every HCS address, and a place for a code", "test_1202_hcs.py"),
    ("1.202: tests never write into the real backup folder or Documents", "test_1202_realfolders.py"),
    ("1.202: A site from landing to leaving - what EDSMT does by itself and what you press", "test_1202_sitewalk.py"),
    ("1.202: prices for what the Rhino digs - the map's times read, all its commodities shared, Demand 0 at a station kept, your own read on System prices, sell one tonne first", "test_1202_prices.py"),
    ("1.202: Still there? is never asked again inside a visit - not by distance, not for a rig or mined deposit", "test_1202_visit.py"),
    ("1.202: Rhino full and Ship full come from the session's own average", "test_1202_fill.py"),
    ("1.202: System prices, Find and the ship's estimates list only what the Rhino digs, under the for box", "test_1202_minedonly.py"),
    ("1.202: no wording asks the commander to board the ship; the hold is kept from the journal's transfers", "test_1202_shiphold.py"),
    ("1.202: Show me round brings the Map forward first, from any tab", "test_1202_tour.py"),
    ("1.202: Find > Deposits has an Amount column, Depleted marked, in the table, Copy all and CSV", "test_1202_findamount.py"),
    ("1.202: three recorded lines that nothing said - none in range, clear to deploy, landing list ranked", "test_1202_unspoken.py"),
    ("1.202: deleting a find takes it off the community map, kept until it has, and it is never brought back - after a restart, and for every copy of that spot", "test_1202_delete.py"),
    ("1.202: Tidy my finds merges your own doubles into one, here and on the map", "test_1202_tidy.py"),
    ("1.202: staff correct a find, or merge the finds on one spot, from the map window", "test_1202_staffmap.py"),
    ("1.202: a key for each of the second Rhino's rigs, and a Rhino is not asked to collect the other's", "test_1202_rigkeys.py"),
    ("1.202: double-click the system and body line to copy it", "test_1202_copywhere.py"),
    ("1.202: closing the window cancels its timers, and say() and show_welcome() do nothing once it has gone", "test_1202_closing.py"),
    ("1.202: the Map tab's band carries every Earnings card, from the same figures, in as many rows as the window needs", "test_1202_mapband.py"),
    ("1.202: every figure on the session cards checked against arithmetic done by hand", "test_1202_cardsums.py"),
    ("1.202: every stat card in the app wears one look, made by the one helper", "test_1202_cardlook.py"),
    ("1.202: the OBS pages' rows sit on one baseline; the Earnings cards page /cards, its switches and figures", "test_1202_obscards.py"),
    ("1.202: more takes and asides for Celestia, and a take is never one of the last two said", "test_1202_voicepicks.py"),
    ("1.202: Still there? is a recording in every voice (71 Basic lines a voice)", "test_1202_stillthere.py"),
    ("1.202: a distance and a clock position from a voice's recordings, else not said", "test_1202_clockblocks.py"),
    ("1.202: one deposit is one target on the compass, the targets list and nearest", "test_1202_onespot.py"),
    ("1.202: the due-a-check line is not said while he works, and once a visit", "test_1202_duecheck.py"),
    ("1.202: arriving says one line at most, once a visit, never with a rig on it", "test_1202_arrival.py"),
    ("1.202: Settings opens once, and asking again brings it forward", "test_1202_onesettings.py"),
    ("1.202: the high-gravity warning is for a landing, never for flying past a body or beside a gas giant", "test_1202_gravity.py"),
    ("1.202: the tick is cheap when nothing has changed - boxes drawn again only for what changed, words measured once, a slow tick says so in the log", "test_1202_ticktime.py"),
    ("1.202: Help fix EDSMT - a support bundle after each session, once, kept five, nothing secret, nothing over 8 MB", "test_1202_testerbundle.py"),
    ("1.202: Inara's address with its slash, a redirected POST keeps its body on the same host only, and no blame without proof", "test_1202_inara.py"),
    ("1.202: a line that was thrown out is gone everywhere it could be said from", "test_1202_rejected.py"),
    ("1.202: the Visited, not updated list is shown once, says where the answer is given, and a rig or a tonne answers", "test_1202_visitlist.py"),
    ("1.202: the hologram - a sign after the game's own while a voice speaks, a voice's films from its pack, on the overlay and the stream", "test_1202_hologram.py"),
    ("1.202: the newer ships by name and by size - Type-11 Prospector, Caspian Explorer, Kestrel Mk II, Lynx Highliner, Anaconda Mk II, Copperhead", "test_1202_shiplist.py"),
    ("1.202: a pasted share line is never the importer's find, no location number is never signal 1, and a session's finds are the ones marked in it", "test_1202_importrules.py"),
    ("1.203: a ship is sent and shown by its name, never the game's symbol (the Copperhead in the live status)", "test_1203_shipshown.py"),
    ("1.204: the supporter chip is told once for each commander and grant, only while supporter voices hold", "test_1204_supporter.py"),
    ("1.204: the ship left by the Rhino under fire - warned once a minute, never for fire on you or a fighter", "test_1204_shipattack.py"),
    ("1.204: the first Rhino out in a run shows the line about the ship's pips, once, and nothing is spoken", "test_1204_syspips.py"),
    ("1.204: the Linux build finds the system's certificates on Fedora, Arch and openSUSE too", "test_1204_linuxcerts.py"),
    ("1.204: Report a problem / Suggest an idea - the support bundle made, a report copied, the Discord opened", "test_1204_reportflow.py"),
    ("1.204: a recording added to a pack later is said without a new EDSMT", "test_1204_voicelater.py", "test_1204_voiceparts.py"),
    ("1.204: the whole-trip rate beside the mining one - from leaving the station, search and flight included", "test_1204_triprate.py"),
    ("1.204: a saved map picture follows the map's switches - no driven line or golden circles when off", "test_1204_picturetrail.py"),
    ("1.204: fire held in Combat mode is the weapon, not a rig - only Analysis mode counts", "test_1204_rigmode.py"),
    ("1.204: after a restart the pick-up keys still work on the rigs marked before it", "test_1204_rigrestart.py"),
    ("1.204: a rig warning says how to clear a destroyed rig - its key or Pick it up", "test_1204_rigdestroyed.py"),
    ("1.204: My sites opens on the list - one row of controls, the rest under More", "test_1204_sitessimple.py"),
    ("1.204: a raw material at its cap is said once - the Rhino throws the next away", "test_1204_rawfull.py"),
    ("1.204: a support bundle carries no user name, and the session zips are removed after 90 days", "test_1204_bundlekeep.py"),
    ("1.204: the newest journal is chosen by the time in its name, not its modification time", "test_1204_journalorder.py"),
    ("1.204: every colour theme matches the shared Radio Raxxla theme file", "test_1204_themesdrift.py"),
    ("1.204: the stream pages start in the shared cockpit colours", "test_1204_streamdrift.py"),
    ("1.204: what points off the edge of the map is not the commander's own marker", "test_1204_pointer.py"),
    ("1.204: the main window lists a signal's deposits top patch first, as the Sites window does", "test_1204_listorder.py"),
    ("1.204: a warning before boarding the ship with rigs still down", "test_1204_boardwarn.py"),
    ("1.204: nothing nags - no Still there? unless switched on, and no window behind the app", "test_1204_quiet.py"),
    ("1.204: a deposit's row says note when the commander wrote one", "test_1204_notemark.py"),
    ("1.204: making a support bundle says nothing was sent, where it is, and how it reaches the team", "test_1204_bundlewords.py"),
    ("1.204: while Help fix EDSMT is on each start says so once, and Help can send a bundle", "test_1204_testerremind.py"),
    ("1.204: every build checks its libraries for known vulnerabilities before anything is compiled", "test_1204_audit.py"),
    ("1.204: a find the map could not take is kept, said once, and goes up by itself later", "test_1204_unsent.py"),
    ("1.204: three all-in-one OBS pages - strip, panel and bar - each a choice, with Copy and Preview", "test_1204_obslayouts.py", "test_1204_scannerring.py", "test_1204_stopguide.py", "test_1204_statusbest.py", "test_1204_cursorreadout.py", "test_1204_unpaidsale.py", "test_1204_statuslog.py", "test_1204_recover.py", "test_1204_sessionreport.py", "test_1204_spokencount.py", "test_1204_welcomecustomise.py", "test_1204_signalwording.py", "test_1204_sitepicgolden.py", "test_1204_rigreach.py", "test_1204_zoommap.py", "test_1204_mapcolourby.py", "test_1204_shipdrop.py", "test_1204_terrain.py", "test_1204_rigmedals.py", "test_1204_supporterkeys.py", "test_1204_srvdrop.py", "test_1204_supportergate.py", "test_1204_twitch.py", "test_1204_twitchsetup.py", "test_1204_miningrun.py", "test_1204_rigrecharge.py", "test_1204_ratehold.py", "test_1204_rawcolumn.py", "test_1204_twitchtitle.py", "test_1204_twitchmoments.py", "test_1204_riglayout.py", "test_1204_rigshot.py", "test_1204_rigedit.py", "test_1204_vrscope.py", "test_1204_bodyid.py", "test_1204_ppserver.py", "test_1204_carriersale.py", "test_1204_amounthistory.py", "test_1204_settingstab.py", "test_1204_extras.py", "test_1204_badges.py", "test_1204_firstdrive.py", "test_1204_cmdrbooks.py", "test_1204_wingtogether.py", "test_1204_expectedsites.py", "test_1204_voicemoments.py", "test_1204_reformation.py", "test_1204_netshare.py", "test_1204_bearingexport.py", "test_1204_linuxbase.py", "test_1204_firststart.py", "test_1204_hashlock.py", "test_1204_privacypage.py", "test_1204_speechvolume.py", "test_1204_streamertab.py", "test_1204_wsclient.py", "test_1204_widefind.py", "test_1204_mapmarks.py", "test_1204_headingup.py", "test_1204_refcard.py", "test_1204_findnocap.py", "test_1204_readme.py", "test_1204_amountfilter.py", "test_1204_workedhook.py", "test_1204_seennote.py", "test_1204_deckbuttons.py", "test_1204_accountwords.py", "test_1204_tonnestable.py", "test_1204_regrowthmeasured.py", "test_1204_scanfire.py", "test_1204_posstep.py", "test_1204_ownsweep.py", "test_1204_underfire.py", "test_1204_doubles.py", "test_1204_figures.py", "test_1204_labels.py", "test_1204_norecordings.py", "test_1204_tracker.py", "test_1204_reportroutes.py", "test_1204_spokenlines.py", "test_1204_voicegaps.py", "test_1204_hololag.py", "test_1204_tablespare.py", "test_1204_dailyhook.py", "test_1204_patchnotes.py", "test_1204_groundfilter.py", "test_1204_mapleft.py", "test_1204_wingwords.py", "test_1204_journalshare.py", "test_1204_regrowthbounds.py", "test_1204_groundtexture.py", "test_1204_rhinoanim.py", "test_1204_language.py", "test_1204_startmark.py", "test_1204_olderstay.py", "test_1204_sweeppages.py", "test_1204_streamalerts.py", "test_1204_crewcredit.py", "test_1204_crewwire.py", "test_1204_twitchevents.py", "perf_1204_speed.py", "test_1204_depositlist.py", "test_1204_materialsfind.py", "test_1204_traillook.py", "test_1204_shipstops.py", "test_1204_sharerules.py", "test_1204_sitebits.py", "test_1204_landline.py", "test_1204_powerwords.py", "test_1204_boardonce.py", "test_1204_mapclear.py", "test_1204_textfit.py", "test_1204_holdtable.py", "test_1204_priceage.py", "test_1204_musicnotes.py", "test_1204_overlaysoak.py", "test_1204_rigsconsensus.py", "test_1204_depositkey.py", "test_1204_prompts.py", "test_1204_contrast.py", "test_1204_typedpos.py", "test_1204_shipleft.py", "test_1204_glide.py", "test_1204_deckprofile.py", "test_1204_slant.py", "test_1204_goalbar.py", "test_1204_sessionpage.py", "test_1204_mapnote.py", "test_1204_secondscreen.py", "test_1204_screenhologram.py", "test_1204_obsthemes.py", "test_1204_obsscope.py", "test_1204_cardlook.py", "test_1204_datafiles.py", "test_1204_rigclick.py", "test_1204_refineauto.py", "test_1204_bearingcentre.py", "test_1204_tableedit.py", "test_1204_badgetally.py", "test_1204_textsize.py", "test_1204_accessibility.py", "test_1204_sweptpaint.py", "test_1204_regrowthupdates.py", "test_1204_regrowthkept.py", "test_1204_rigminutes.py", "test_1204_monthbook.py", "test_1204_routefind.py", "test_1204_rigloads.py", "test_1204_importspeed.py", "test_1204_streampc.py", "test_1204_smallwindow.py", "test_1204_syssecurity.py", "test_1204_edsm.py", "test_1204_smallrows.py", "test_1204_voiceorders.py", "test_1204_waits.py", "test_1204_wraprows.py", "test_1204_longlines.py", "test_1204_constructors.py", "test_1204_wingground.py", "test_1204_stepaside.py", "test_1204_siteadd.py", "test_1204_miningmissions.py", "test_1204_beta.py", "test_1204_vrguard.py", "test_1204_checkorder.py", "test_1204_budgets.py", "test_1204_discordlink.py", "test_1204_rigsleft.py", "test_1204_noteslook.py", "test_1204_rigrings.py", "test_1204_riggone.py", "test_1204_findground.py", "test_1204_openall.py", "test_1204_sitesopenhere.py"),
    ("1.204: ready for a map that asks for a key - no find lost, asked again by itself, an unknown one replaced", "test_1204_keyready.py", "test_1204_wingarea.py", "test_1204_seenshare.py", "test_1204_records.py"),
    ("1.203: the Ship computer, Flight controller and on-air as full as Celestia (takes, Short, their own lines)", "test_1203_voicesfull.py"),
    ("1.203: the page says the game version, no scouting from orbit, and how to keep the map right", "test_1203_pagewords.py"),
    ("every text file is opened with its encoding named - the app, the build scripts and the tests", "test_text_encoding.py"),
    ("1.10042: what a paired install may have - supporter voices, checked offline", "test_110042_perks.py"),
    ("public rules: the commit-msg hook, what the documents say about names, EDDN and linking, comment and changelog tone", "test_public_rules.py"),
    ("the real toolkit, on a real display", "test_gui.py"),
]
# A row may name several files: each is its own check, under the same label.
CHECKS = [(row[0], script) for row in CHECKS for script in row[1:]]
# More checks kept on this machine only: EDSMT_EXTRA_CHECKS names one or more
# folders (separated as PATH is) whose test_*.py files run with everything
# else, each told where this project is through EDSMT_REPO.
REPO_DIR = os.path.dirname(HERE)
os.environ["EDSMT_REPO"] = REPO_DIR
for _folder in [f for f in os.environ.get("EDSMT_EXTRA_CHECKS", "").split(os.pathsep) if f]:
    if os.path.isdir(_folder):
        for _name in sorted(os.listdir(_folder)):
            if _name.startswith("test_") and _name.endswith(".py"):
                CHECKS.append(("local: " + _name[5:-3].replace("_", " "),
                               os.path.join(_folder, _name)))

# EDSMT_TESTS_FIRST names checks to run before the rest (the timed ones, on a
# machine that is about to get busy). Every check still runs, once.
import checkorder  # noqa
CHECKS = checkorder.first(CHECKS, checkorder.names(os.environ.get("EDSMT_TESTS_FIRST")))

# --quiet (the public build): a check that passes is one line, a failure
# prints in full. The full output is for the machine that builds releases.
QUIET = "--quiet" in sys.argv[1:]
passed, skipped, failed = 0, [], []
for label, script in CHECKS:
    print("=" * 66); print(label); print("=" * 66)
    result = subprocess.run([sys.executable, os.path.join(HERE, script)],
                            capture_output=True, text=True)
    out = result.stdout + result.stderr
    if (label.startswith("local:") or QUIET) and result.returncode == 0:
        # A pass is one line: nothing to read, and a screen that might be
        # shared or streamed has no use for the detail. A failure prints in
        # full.
        print("  %d checks passed" % out.count("  PASS  "))
    else:
        print(out.rstrip())
    print()
    passed += out.count("  PASS  ")
    if "  SKIP  " in out:
        skipped.append(label)
    if result.returncode != 0:
        failed.append((label, script))

# EDSMT_TESTS_AGAIN=1, on a machine somebody is using: a check that failed
# runs once more, alone. It is named below either way, never passed quietly.
came_good = []
if failed and checkorder.again(os.environ.get("EDSMT_TESTS_AGAIN")):
    def _alone(script):
        result = subprocess.run([sys.executable, os.path.join(HERE, script)],
                                capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr
    failed, came_good, _said = checkorder.second_run(failed, _alone)
    for label, out in _said:
        print("=" * 66); print("run again, alone: " + label); print("=" * 66)
        print(out.rstrip()); print()

print("=" * 66)
print("%d assertions passed" % passed)
# A skipped suite is not a pass, so it is said out loud.
for label in skipped:
    print("SKIPPED: %s - see the note above it" % label)
for label, _script in came_good:
    print("PASSED ONLY WHEN RUN AGAIN: %s - its first run is above" % label)
if failed:
    print("FAILED: " + ", ".join(label for label, _script in failed))
    raise SystemExit(1)
print("Everything passed.")
