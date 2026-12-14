"""Rebuild Butler's short, original mono hotel cues with only the standard library."""
from math import exp, pi, sin
from pathlib import Path
from random import Random
from array import array
import wave

ROOT = Path(__file__).resolve().parents[1] / "frontend/public/sounds"
RATE = 24000
rng = Random(31415)


def note(hz, start=0, duration=.18, volume=1, glide=0, bell=False):
    def sample(t):
        t -= start
        if not 0 <= t < duration:
            return 0
        phase = 2 * pi * (hz * t + glide * t*t / (2 * duration))
        overtone = .24 * sin(phase * 2.72) + .08 * sin(phase * 4.12) if bell else .1 * sin(phase * 2)
        return volume * (sin(phase) + overtone) * min(1, t/.004) * exp(-5*t/duration)
    return sample


def sweep(start, duration, volume):
    smooth = low = 0
    def sample(t):
        nonlocal smooth, low
        t = (t-start)/duration
        if not 0 < t < 1:
            return 0
        smooth += .52*(rng.uniform(-1, 1)-smooth)
        low += .17*(smooth-low)
        bristles = .76 + .12*sin(126*t) + .08*sin(57*t)
        return (smooth-low) * volume * bristles * sin(pi*t)**1.35
    return sample


def cue(name, length, *voices):
    samples = array("h")
    for i in range(round(RATE*length)):
        value = sum(voice(i/RATE) for voice in voices)
        samples.append(round(7500 * max(-1, min(1, value))))
    with wave.open(str(ROOT / (name+".wav")), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        f.writeframes(samples.tobytes())


# Reception chime, brass key, lift, and small housekeeping sounds.
cue("lobby", .47, note(659, 0, .4, .68, bell=True), note(988,.08,.39,.48, bell=True))
cue("rooms", .22, note(440,0,.12,.65), note(660,.064,.15,.58))
cue("key", .28, note(1175,0,.16,.38,bell=True), sweep(0,.065,.7), note(1568,.054,.2,.36,bell=True), note(880,.082,.17,.29))
cue("floor", .35, note(784,0,.3,.56,bell=True), note(988,.06,.29,.36))
cue("clean", .82, sweep(0,.35,1.18),sweep(.29,.34,1.05),sweep(.54,.23,.74),note(1046,.63,.18,.21))
cue("checkout", .34, note(275,0,.09,.6,-90), sweep(.04,.17,.7), note(1319,.14,.19,.4,bell=True))
cue("tidy", .21, note(410,0,.17,.74,660), note(990,.059,.14,.26))
cue("done", .24, note(660,0,.14,.64), note(880,.065,.17,.49))
cue("tap", .072, note(440,0,.068,.51,-210))
cue("close", .12, note(495,0,.11,.45,-370))
cue("page", .16, sweep(0,.12,.78),note(355,.04,.11,.32,-90))
cue("request", .21, note(625,0,.14,.61,260),note(830,.063,.14,.42,240))
cue("complaint", .21, note(520,0,.13,.62),note(390,.067,.14,.56))
cue("assistant", .35, note(587,0,.25,.53),note(880,.055,.25,.43),note(1175,.1,.24,.33))
cue("send", .23, sweep(0,.17,.78),note(460,.02,.21,.51,1080))
cue("reply", .39, note(784,0,.24,.55),note(1175,.084,.29,.54,bell=True))
cue("notify", .56, note(988,0,.52,.72,bell=True), note(1480,.017,.42,.26))
cue("review", .38, note(831,0,.26,.54,bell=True),note(622,.1,.27,.57))
cue("undo", .21, note(760,0,.17,.48,-420),note(510,.065,.14,.41,-135))
cue("profile", .15, note(493,0,.14,.58,120))
cue("morning", .49, note(659,0,.24,.42,160),note(988,.09,.24,.43,120),note(1318,.18,.3,.33))
cue("evening", .49, note(784,0,.38,.47,bell=True),note(587,.12,.36,.48))
cue("dark", .55, note(392,0,.54,.47),note(493,.09,.38,.34),note(784,.16,.36,.23))

