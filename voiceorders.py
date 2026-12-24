"""Orders spoken to EDSMT, heard by Windows itself (1.204).

"Rhino, mark deposit", "Rhino, rig two down": the job that key does in
EDSMT, done by EDSMT. Off until it is switched on in Settings.

The listening is done by the speech recogniser that comes with Windows, in a
hidden process that ends when this is switched off or when EDSMT goes. It
works on this PC with no connection. No sound is kept and none is sent
anywhere, and it knows only the orders below. EDSMT presses no key and
nothing goes to the game.

Every order starts with the word Rhino, so talk in the room or on a stream
is not taken for one. Orders that tell other commanders something, such as
a signal being worked out, are left to a key.

No toolkit in here; edsmt.py wires it.
"""

import os
import queue
import threading

# What starts every order, and how sure Windows has to be of what it heard.
CALL = {"en": "Rhino", "de": "Rhino", "fr": "Rhino", "es": "Rino"}
SURE = 0.7
# Russian has no such recogniser in Windows.
LANGUAGES = tuple(CALL)

_NUMBERS = {"en": ("one", "two", "three", "four", "five", "six"),
            "de": ("eins", "zwei", "drei", "vier", "fünf", "sechs"),
            "fr": ("un", "deux", "trois", "quatre", "cinq", "six"),
            "es": ("uno", "dos", "tres", "cuatro", "cinco", "seis")}
# EDSMT's action, then what is said for it in each language, in CALL's order.
_ORDERS = (
    ("location", "mark signal", "Signal markieren", "marquer le signal", "marcar señal"),
    ("border", "set border", "Grenze setzen", "poser la limite", "poner borde"),
    ("deposit", "mark deposit", "Vorkommen markieren", "marquer le gisement", "marcar yacimiento"),
    ("update", "update deposit", "Vorkommen aktualisieren", "actualiser le gisement",
     "actualizar yacimiento"),
    ("rig%d", "rig %s down", "Anlage %s unten", "foreuse %s posée", "plataforma %s abajo"),
    ("rig%dup", "rig %s up", "Anlage %s oben", "foreuse %s levée", "plataforma %s arriba"),
    ("allup", "all rigs up", "alle Anlagen oben", "toutes les foreuses levées",
     "todas las plataformas arriba"),
    ("wp_next", "next waypoint", "nächster Wegpunkt", "point suivant", "siguiente punto"),
    ("stop_guiding", "stop guiding", "Führung beenden", "arrêter le guidage", "detener guía"),
    ("zoom", "scope zoom", "Radar zoomen", "zoom de la carte", "ampliar mapa"),
    ("overlay", "overlay", "Overlay", "superposition", "superposición"),
    ("lock", "lock overlay", "Overlay sperren", "verrouiller la superposition",
     "bloquear superposición"))

SCRIPT = "\n".join((
    "$ErrorActionPreference = 'Stop'",
    "$out = [Console]::Out",
    "try {",
    "  Add-Type -AssemblyName System.Speech",
    "  $want = $env:EDSMT_LISTEN_LANG",
    "  $all = @([System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() |"
    " Where-Object { $_.Culture.TwoLetterISOLanguageName -eq $want })",
    "  if ($all.Count -eq 0) { $out.WriteLine('NONE'); exit }",
    "  $here = (Get-UICulture).Name",
    "  $one = @($all | Where-Object { $_.Culture.Name -eq $here }) + $all | Select-Object -First 1",
    "  $ear = New-Object System.Speech.Recognition.SpeechRecognitionEngine($one)",
    "  $n = 0",
    "  foreach ($words in ($env:EDSMT_LISTEN_WORDS -split '\\|')) {",
    "    $say = New-Object System.Speech.Recognition.GrammarBuilder",
    "    $say.Culture = $one.Culture",
    "    $say.Append($words)",
    "    $grammar = New-Object System.Speech.Recognition.Grammar($say)",
    "    $grammar.Name = 'order' + $n",
    "    $ear.LoadGrammar($grammar)",
    "    $n++",
    "  }",
    # Ordinary talk goes to this one and is dropped, rather than being taken
    # for the order it sounds most like. Its words are never written out.
    "  $talk = New-Object System.Speech.Recognition.DictationGrammar",
    "  $talk.Name = 'talk'",
    "  $talk.Weight = 0.3",
    "  $ear.LoadGrammar($talk)",
    "  $file = $env:EDSMT_LISTEN_WAV",
    "  if ($file) { $ear.SetInputToWaveFile($file) } else { $ear.SetInputToDefaultAudioDevice() }",
    "  $out.WriteLine('READY ' + $one.Culture.Name)",
    "} catch { $out.WriteLine('FAILED ' + ($_.Exception.Message -replace '\\s+', ' ')); exit }",
    "$wait = [TimeSpan]::FromSeconds(10)",
    "while (Get-Process -Id $env:EDSMT_PARENT -ErrorAction SilentlyContinue) {",
    "  try { $got = $ear.Recognize($wait) }",
    "  catch { $out.WriteLine('FAILED ' + ($_.Exception.Message -replace '\\s+', ' ')); exit }",
    "  if ($got -and $got.Grammar.Name -like 'order*') {",
    "    $out.WriteLine('HEARD ' + $got.Grammar.Name.Substring(5) + ' ' + "
    "[int]($got.Confidence * 100))",
    "  } elseif ($file -and -not $got) { exit }",
    "}",
))


def orders(language="en"):
    """[(what is said, EDSMT's action), ...] in a language, English for one
    Windows cannot listen in."""
    language = language if language in CALL else "en"
    column, call, out = 1 + LANGUAGES.index(language), CALL[language], []
    for row in _ORDERS:
        action, words = row[0], row[column]
        if "%d" in action:
            out += [("%s %s" % (call, words % said), action % n)
                    for n, said in enumerate(_NUMBERS[language], 1)]
        else:
            out.append(("%s %s" % (call, words), action))
    return out


def listen_language(app_language):
    return app_language if app_language in CALL else "en"


def parse(line, known, sure=SURE):
    """What one line from the listener means: ("order", action, words),
    ("ready", culture, ""), ("none", "", ""), ("failed", why, ""), or None
    for an order Windows was not sure of, and for anything else."""
    parts = str(line or "").strip().split(" ", 1)
    rest = parts[1].strip() if len(parts) > 1 else ""
    if parts[0] == "READY":
        return "ready", rest, ""
    if parts[0] == "NONE":
        return "none", "", ""
    if parts[0] == "FAILED":
        return "failed", rest[:160], ""
    if parts[0] == "HEARD":
        try:
            number, confidence = (int(part) for part in rest.split())
        except ValueError:
            return None
        if 0 <= number < len(known) and confidence >= sure * 100:
            words, action = known[number]
            return "order", action, words
    return None


def windows_spawn(command):
    """What starts the listener on Windows (`command` from the script), or
    None anywhere else."""
    if os.name != "nt":
        return None

    def spawn(language, words, wav=""):
        import subprocess
        env = dict(os.environ, EDSMT_LISTEN_LANG=language, EDSMT_LISTEN_WORDS="|".join(words),
                   EDSMT_LISTEN_WAV=wav, EDSMT_PARENT=str(os.getpid()))
        return subprocess.Popen(command(SCRIPT), env=env, creationflags=0x08000000,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
    return spawn


class Listener:
    """The hidden listener, followed from the app's tick."""

    def __init__(self, spawn):
        self.spawn = spawn
        self.process = None
        self.language = None        # what it was started in; None while off
        self._lines = queue.Queue()
        self._known = []

    def follow(self, on, language="en"):
        """Start, stop or restart it as Settings has it. A listener that ends
        by itself is not started again until it is switched off and on.
        True when it was started just now. Never raises."""
        wanted = listen_language(language) if on and self.spawn is not None else None
        if wanted == self.language:
            return False
        self.stop()
        if wanted is None:
            return False
        self.language, self._known = wanted, orders(wanted)
        lines = self._lines = queue.Queue()
        try:
            process = self.process = self.spawn(wanted, [words for words, _a in self._known])
            threading.Thread(target=self._read, args=(process.stdout, lines), daemon=True,
                             name="spoken-orders").start()
        except Exception as exc:
            self.process = None
            lines.put("FAILED %s" % exc)
        return True

    @staticmethod
    def _read(pipe, lines):
        try:
            for raw in iter(pipe.readline, b""):
                lines.put(raw.decode("utf-8", "replace"))
        except (OSError, ValueError):
            pass

    def take(self):
        """What has come in since last time, as parse() gives it."""
        out = []
        while True:
            try:
                got = parse(self._lines.get_nowait(), self._known)
            except queue.Empty:
                return out
            if got:
                out.append(got)

    def stop(self):
        process, self.process, self.language = self.process, None, None
        if process is not None:
            try:
                process.terminate()
            except Exception:
                pass


def said(kind, detail):
    """The status line for the listener, and whether it is trouble."""
    if kind == "ready":
        return "Listening for spoken orders. Start each with Rhino.", False
    if kind == "none":
        return ("Windows has no speech recogniser for this language, so spoken orders "
                "stay off. They need the speech part of Windows in English, German, French "
                "or Spanish, the same as EDSMT's language: Windows Settings, Time & "
                "language."), True
    return ("Spoken orders stopped (%s). Check that a microphone is set as the default "
            "in Windows and that desktop apps may use it, then switch them off and on "
            "in Settings." % (detail or "no reason given")), True


def sheet(language="en"):
    """The orders as text to copy or show, a line each."""
    return "\n".join(words for words, _action in orders(language))
