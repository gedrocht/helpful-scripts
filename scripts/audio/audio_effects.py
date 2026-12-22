#!/usr/bin/env python3
"""Change how recordings, music and videos sound, with effects such as echo, robot, telephone and nightcore."""
import argparse

from audio_common import as_stereo
from level_audio import COVER_ART, KEEP
from video_common import (FILL_GAPS, MP4_TYPES, Media, VideoError, add_file_arguments, audio_codec, check_length,
                          choose_output, ffmpeg, number, report, run_each, safe_output, subtitle_options, track_names)

RATE = 48000  # every effect gets stereo sound at this rate
EFFECTS = {}


def effect(speed=None):
    """Add a function to the list of effects. speed is for those that change the length: how much shorter it gets."""
    def add(function):
        function.speed = speed
        EFFECTS[function.__name__] = function
        return function
    return add


def mix(low, high, strength):
    """Return a number between low and high. A strength of 0 gives low, and 1 gives high."""
    return low + (high - low) * strength


def pitch(factor, tempo=1):
    """Return the filters that make sound higher by a factor, and faster by tempo."""
    # Playing it at another rate changes both. atempo then corrects the speed, and takes 0.5 to 2 at a time.
    left, filters = tempo / factor, [f"asetrate={round(RATE * factor)}", f"aresample={RATE}"]
    while not 0.5 <= left <= 2:
        step = 2 if left > 2 else 0.5
        filters.append(f"atempo={step}")
        left /= step
    return ",".join([*filters, f"atempo={left:.5f}"])


def vibrato(speed, depth):
    """Return the filters that make sound higher and lower, speed times a second."""
    # In ffmpeg 4.2, this begins with a few milliseconds of whatever was in memory, sometimes as a loud crack.
    # So it begins with silence, which is cut off again.
    return f"adelay=50|50,vibrato=f={speed}:d={depth:.3f},atrim=start=0.05,asetpts=PTS-STARTPTS"


def dry_and_wet(filters, amount):
    """Return a filter graph that mixes the plain sound with a changed copy of it."""
    # The filters that work on pieces of sound lose the last one, so there is some silence after the end.
    return (f"apad=pad_len=4096,asplit[dry][copy];[copy]{filters},volume={amount:.3f}[wet];[dry][wet]amix=inputs=2:duration=first,volume=2,"
            "alimiter=limit=0.95")


# --- Rooms ---

@effect()
def echo(strength):
    """Repeats that fade away, as in the mountains"""
    last = mix(0.2, 0.7, strength)
    delays = "|".join(str(round(step * mix(250, 500, strength))) for step in (1, 2, 3))
    return f"aecho=0.8:0.9:{delays}:{last:.3f}|{last ** 2:.3f}|{last ** 3:.3f}"


@effect()
def hall(strength):
    """A big, empty room"""
    # Many close echoes blur into one another. These lengths share no rhythm.
    delays = [29, 37, 53, 71, 97, 131, 173, 229, 307, 409]
    decays = "|".join(f"{mix(0.18, 0.5, strength) * 0.85 ** index:.3f}" for index in range(len(delays)))
    return f"aecho=0.8:{mix(0.8, 0.6, strength):.3f}:{'|'.join(map(str, delays))}:{decays},alimiter=limit=0.95"


@effect()
def bathroom(strength):
    """A small room with tiles"""
    amount = mix(0.2, 0.55, strength)
    return f"aecho=0.8:0.75:11|17|23|31|43:{'|'.join(f'{amount * 0.9 ** step:.3f}' for step in range(5))},treble=g=4,alimiter=limit=0.95"


@effect()
def underwater(strength):
    """Dull and bubbly, as under water"""
    return f"lowpass=f={mix(1400, 350, strength):.0f},lowpass=f={mix(1800, 500, strength):.0f},{vibrato(4, mix(0.05, 0.3, strength))}"


@effect()
def next_door(strength):
    """Music from behind a wall"""
    return f"lowpass=f={mix(900, 180, strength):.0f},lowpass=f={mix(1200, 250, strength):.0f},bass=g=4,alimiter=limit=0.95"


# --- Devices ---

@effect()
def telephone(strength):
    """A phone call"""
    return (f"highpass=f={mix(200, 500, strength):.0f},highpass=f=300,lowpass=f={mix(4500, 2400, strength):.0f},lowpass=f=3400,"
            "acompressor=threshold=-24dB:ratio=6,volume=4dB,alimiter=limit=0.95")


@effect()
def old_radio(strength):
    """Thin and rough, like an old radio"""
    return (f"pan=stereo|c0=0.5*c0+0.5*c1|c1=0.5*c0+0.5*c1,highpass=f=250,lowpass=f={mix(5000, 2500, strength):.0f},"
            f"volume={mix(3, 18, strength):.1f}dB,alimiter=limit=0.5,tremolo=f=0.7:d={mix(0.05, 0.3, strength):.3f}")


@effect()
def megaphone(strength):
    """Loud, narrow and distorted"""
    return (f"highpass=f=500,lowpass=f=4000,volume={mix(8, 30, strength):.1f}dB,alimiter=limit=0.4:attack=0.1:release=5,"
            "aecho=0.8:0.8:60:0.25")


@effect()
def retro_game(strength):
    """Crunchy sound with few steps, like an old game console"""
    return f"acrusher=bits={mix(8, 3, strength):.2f}:samples={mix(4, 24, strength):.0f}:mode=lin:mix=1"


# --- Voices ---

@effect()
def robot(strength):
    """A flat, metallic voice"""
    # Making every short piece start at the same phase takes the melody out of a voice.
    size = 1024 if strength < 0.5 else 2048 if strength < 0.85 else 4096
    return dry_and_wet(f"afftfilt=real='hypot(re,im)*sin(0)':imag='hypot(re,im)*cos(0)':win_size={size}:overlap=0.75", mix(0.5, 3, strength))


@effect()
def chipmunk(strength):
    """A high voice, at the same speed"""
    return pitch(mix(1.1, 2, strength))


@effect()
def giant(strength):
    """A deep voice, at the same speed"""
    return pitch(mix(0.95, 0.5, strength))


@effect()
def whisper(strength):
    """A voice without its tone"""
    return dry_and_wet("afftfilt=real='hypot(re,im)*cos((random(0)*2-1)*2*3.14)':imag='hypot(re,im)*sin((random(1)*2-1)*2*3.14)'"
                       ":win_size=512:overlap=0.8,highpass=f=300", mix(0.5, 2.5, strength))


@effect()
def karaoke(strength):
    """Softens what is in the middle, which is often the singer. It needs stereo music"""
    keep = 1 - mix(0.5, 1, min(1, strength * 1.6))
    # Bass is in the middle too, so it is kept.
    return ("asplit[low][high];[low]lowpass=f=140[bass];[high]highpass=f=140,"
            f"pan=stereo|c0={(1 + keep) / 2:.3f}*c0-{(1 - keep) / 2:.3f}*c1|c1={(1 + keep) / 2:.3f}*c1-{(1 - keep) / 2:.3f}*c0[sides];"
            "[bass][sides]amix=inputs=2:duration=first,volume=3,alimiter=limit=0.95")


# --- Music ---

@effect(speed=lambda strength: mix(1.05, 1.5, strength))
def nightcore(strength):
    """Faster and higher"""
    factor = nightcore.speed(strength)
    return f"{pitch(factor, factor)},treble=g=2,alimiter=limit=0.95"


@effect(speed=lambda strength: mix(0.97, 0.65, strength))
def slowed(strength):
    """Slower and deeper, with some reverb"""
    factor = slowed.speed(strength)
    return f"{pitch(factor, factor)},{hall(0.3)}"


@effect()
def bass_boost(strength):
    """More bass"""
    return f"bass=g={mix(3, 20, strength):.1f}:f=90,alimiter=limit=0.95"


@effect()
def bright(strength):
    """More treble"""
    return f"treble=g={mix(2, 14, strength):.1f}:f=4000,alimiter=limit=0.95"


@effect()
def around(strength):
    """Wanders from ear to ear. Best with headphones"""
    return f"apulsator=hz={mix(0.06, 0.4, strength):.3f}:amount=0.9"


@effect()
def wide(strength):
    """A wider stereo picture"""
    return f"extrastereo=m={mix(1.3, 4, strength):.2f},alimiter=limit=0.95"


@effect()
def chorus(strength):
    """As if several played together"""
    decay = mix(0.2, 0.5, strength)
    return f"chorus=0.6:0.9:45|60|38:{decay:.3f}|{decay * 0.8:.3f}|{decay * 0.7:.3f}:0.3|0.4|0.35:2|2.3|1.5"


@effect()
def flanger(strength):
    """A whoosh like a passing jet"""
    return f"flanger=delay={mix(1, 8, strength):.2f}:depth={mix(1, 9, strength):.2f}:regen={mix(0, 60, strength):.0f}:speed=0.4"


@effect()
def phaser(strength):
    """Swirling, like an electric piano of the seventies"""
    return f"aphaser=in_gain=0.6:out_gain=0.8:delay=3:decay={mix(0.2, 0.7, strength):.3f}:speed=0.6:type=t"


@effect()
def tremble(strength):
    """Quickly louder and softer"""
    return f"tremolo=f=6:d={mix(0.2, 0.95, strength):.3f}"


@effect()
def wobble(strength):
    """Quickly higher and lower, like a worn tape"""
    return vibrato(5, mix(0.08, 0.8, strength))


@effect()
def distortion(strength):
    """Overdriven, like an electric guitar"""
    drive = mix(6, 36, strength)
    return f"volume={drive:.1f}dB,alimiter=limit=0.3:attack=0.1:release=1:level=0,acrusher=bits=12:mix=0.3,volume=6dB,lowpass=f=7000"


@effect(speed=lambda _strength: 1)
def backward(_strength):
    """Played from the end to the start. The strength makes no difference"""
    return "areverse"


def describe(name):
    """Return what an effect does, in one line."""
    return EFFECTS[name].__doc__.splitlines()[0]


def apply(path, args):
    """Save a copy of one file with an effect on every audio track. Pictures and subtitles are copied untouched."""
    media = Media(path)
    media.need_audio()
    chosen, strength = EFFECTS[args.effect], args.strength / 100
    if chosen.speed and media.video:
        raise VideoError(f"{args.effect} changes the timing, so the sound wouldn't fit the picture any more. "
                         "Save the sound with scripts/video/extract_audio.py first")
    if args.effect == "backward" and (media.duration or 0) > 1800:
        raise VideoError("backward holds the whole sound in memory, so it takes at most 30 minutes")
    extension = path.suffix.lower()
    target = choose_output(path, args.output, f"-{args.effect.replace('_', '-')}", extension if extension in KEEP else ".mkv")
    kind = target.suffix.lower()
    if kind not in KEEP:
        raise VideoError(f"can't write {kind} files; use .mp4, .mkv, .mp3, .m4a or .wav")
    graph, options = [], track_names(media.audio)
    for index, stream in enumerate(media.audio):
        # Labels inside an effect must not appear twice in one graph.
        filters = chosen(strength)
        for name in ("dry", "copy", "wet", "low", "high", "bass", "sides"):
            filters = filters.replace(f"[{name}]", f"[{name}{index}]")
        graph.append(f"[0:a:{index}]{FILL_GAPS},{as_stereo(stream)},aformat=sample_fmts=fltp:sample_rates={RATE},"
                     f"{filters},aresample={RATE},aformat=channel_layouts=stereo[a{index}]")
        codec, bitrate = audio_codec(kind, 2)
        options += ["-map", f"[a{index}]", f"-c:a:{index}", codec, *([f"-b:a:{index}", bitrate] if bitrate else [])]
    options += subtitle_options(media, kind)
    if kind in MP4_TYPES:
        options += ["-movflags", "+faststart"]
    with safe_output(target, args.inputs, args.overwrite) as partial:
        ffmpeg("-i", media.source, "-filter_complex", ";".join(graph), "-map", "0:v?" if kind in COVER_ART else "0:V?",
               "-c", "copy", *options, partial)
    report(target)
    length = media.length(media.audio)
    check_length(target, length and length / (chosen.speed(strength) if chosen.speed else 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="effects:\n" + "\n".join(f"  {name:11} {describe(name)}" for name in EFFECTS))
    action = parser.add_argument("effect", choices=list(EFFECTS), metavar="effect", help="what it should sound like")
    action.meanings = {name: describe(name) for name in EFFECTS}  # the web app shows them beside the names
    add_file_arguments(parser)
    parser.add_argument("--strength", type=number(1, 100, int), default=50, metavar="PERCENT",
                        help="1 is subtle, 100 is extreme (default: 50)")
    names = "|".join(name.replace("_", "-") for name in EFFECTS)
    run_each(parser.parse_args(), apply, label=f"-(?:{names})")


if __name__ == "__main__":
    main()
