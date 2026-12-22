"""The effects that video_effects.py and image_effects.py share. Not meant to be run by itself.

Every effect is a function that takes a width, a height and a strength from 0 to 1, and returns an ffmpeg filter graph
that turns [in] into [out]. Its docstring is the description that people see.
"""
import argparse
import math

from video_common import number

EFFECTS = {}


def effect(function):
    """Add a function to the list of effects, under its own name."""
    EFFECTS[function.__name__] = function
    return function


def mix(low, high, strength):
    """Return a number between low and high. A strength of 0 gives low, and 1 gives high."""
    return low + (high - low) * strength


def simple(filters):
    """Return the graph for a plain chain of filters."""
    return f"[in]{filters}[out]"


def describe(name):
    """Return what an effect does, in one line."""
    return EFFECTS[name].__doc__.splitlines()[0]


def add_effect_arguments(parser):
    """Add the name of the effect and --strength. --help lists all effects below the options."""
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.epilog = "effects:\n" + "\n".join(f"  {name:13} {describe(name)}" for name in EFFECTS)
    action = parser.add_argument("effect", choices=list(EFFECTS), metavar="effect", help="what it should look like")
    action.meanings = {name: describe(name) for name in EFFECTS}  # the web app shows them beside the names
    parser.add_argument("--strength", type=number(1, 100, int), metavar="PERCENT", default=50,
                        help="1 is subtle, 100 is extreme (default: 50)")


# --- Colors ---

@effect
def posterize(_width, _height, strength):
    """Only a few shades of each color, like a printed poster"""
    steps = round(mix(12, 1, strength))
    return simple(f"format=rgb24,lutrgb={every_channel(f'round(val*{steps}/255)*255/{steps}')}")


def every_channel(expression):
    """Return lutrgb options that change red, green and blue in the same way."""
    return ":".join(f"{channel}='{expression}'" for channel in "rgb")


@effect
def grayscale(_width, _height, strength):
    """Less color, down to black and white"""
    return simple(f"hue=s={mix(0.6, 0, min(1, strength * 2)):.3f}")


@effect
def sepia(_width, _height, strength):
    """Brown tones, like an old photo"""
    brown = (0.393, 0.769, 0.189, 0.349, 0.686, 0.168, 0.272, 0.534, 0.131)
    names = ("rr", "rg", "rb", "gr", "gg", "gb", "br", "bg", "bb")
    amount = min(1, strength * 2)
    values = (f"{name}={mix(float(name[0] == name[1]), value, amount):.3f}" for name, value in zip(names, brown))
    return simple(f"format=rgb24,colorchannelmixer={':'.join(values)}")


@effect
def negative(_width, _height, strength):
    """Opposite colors, like a film negative"""
    amount = min(1, strength * 2)
    return simple(f"format=rgb24,lutrgb={every_channel(f'val+(255-2*val)*{amount:.3f}')}")


@effect
def solarize(_width, _height, strength):
    """Bright parts turn dark, like a photo that got light in the darkroom"""
    limit = round(mix(230, 40, strength))
    return simple(f"format=rgb24,lutrgb={every_channel(f'if(gt(val,{limit}),255-val,val)')}")


@effect
def vivid(_width, _height, strength):
    """Stronger colors and contrast"""
    return simple(f"eq=saturation={mix(1.1, 2.6, strength):.3f}:contrast={mix(1.02, 1.3, strength):.3f}")


@effect
def warm(_width, _height, strength):
    """Evening light"""
    return simple(f"format=rgb24,colorchannelmixer=rr={mix(1.03, 1.3, strength):.3f}:bb={mix(0.95, 0.5, strength):.3f}")


@effect
def cold(_width, _height, strength):
    """Winter light"""
    return simple(f"format=rgb24,colorchannelmixer=rr={mix(0.95, 0.5, strength):.3f}:bb={mix(1.03, 1.3, strength):.3f}")


@effect
def thermal(_width, _height, strength):
    """False colors, like a heat camera"""
    contrast = mix(0.8, 1.6, strength)
    return simple(f"hue=s=0,eq=contrast={contrast:.3f},format=rgb24,lutrgb=r='clip(val*2.6-120,0,255)'"
                  ":g='clip(if(lt(val,170),val*1.6-130,142+(val-170)*1.33),0,255)'"
                  ":b='clip(if(lt(val,96),val*2.2,if(lt(val,200),211-(val-96)*2.6,(val-200)*4.6)),0,255)'")


@effect
def night_vision(width, height, strength):
    """Green and grainy, like night goggles"""
    return simple(f"hue=s=0,eq=brightness=0.06:contrast=1.3,noise=alls={round(mix(8, 60, strength))}:allf=t,format=rgb24,"
                  f"colorchannelmixer=rr=0.15:gg=1:bb=0.2,vignette=PI/{mix(6, 3, strength):.3f}")


# --- Fewer colors with dots ---

def dither_with(colors, method):
    """Return a graph that draws a picture with only some colors.

    colors is a triple of expressions for the red, green and blue of color number N, which goes from 0 to 255.
    """
    red, green, blue = (color.replace("N", "(X+16*Y)") for color in colors)
    return (f"color=black:s=16x16:r=1:d=1,format=gbrp,geq=r='{red}':g='{green}':b='{blue}',format=bgra[palette];"
            f"[in]format=bgra[picture];[picture][palette]paletteuse=dither={method}[out]")


@effect
def dither(_width, _height, strength):
    """Few colors mixed with dots, like an old computer"""
    levels = round(mix(6, 2, strength))
    step = 255 / (levels - 1)
    # Counts through all mixes of red, green and blue. After the last one it starts again.
    colors = [f"mod(floor(N/{levels ** place}),{levels})*{step:.4f}" for place in range(3)]
    return dither_with(colors, "bayer:bayer_scale=1")


@effect
def newspaper(_width, _height, strength):
    """Only black and white dots"""
    shades = dither_with(["mod(N,2)*255"] * 3, "floyd_steinberg")
    return shades.replace("[in]", f"[in]hue=s=0,eq=contrast={mix(0.9, 1.8, strength):.3f},")


@effect
def pocket_game(width, height, strength):
    """Four shades of green and big pixels, like a handheld game of 1989"""
    small = max(8, round(mix(height / 2, 72, strength)))
    shades = dither_with(["gt(mod(N,4),1)*(139+(mod(N,4)-2)*16)+eq(mod(N,4),1)*48+eq(mod(N,4),0)*15",
                          "gt(mod(N,4),1)*(172+(mod(N,4)-2)*16)+eq(mod(N,4),1)*98+eq(mod(N,4),0)*56",
                          "gt(mod(N,4),1)*15+eq(mod(N,4),1)*48+eq(mod(N,4),0)*15"], "bayer:bayer_scale=2")
    return (shades.replace("[in]", f"[in]hue=s=0,scale=-2:{small}:flags=area,")
            .replace("[out]", f",scale={width}:{height}:flags=neighbor[out]"))


# --- Lenses ---

def bend(width, height, x, y):
    """Return a graph that takes each pixel from somewhere else in the picture.

    x and y are expressions for where. In them, U and V go from -1 to 1 across the longer side, with 0 in the middle,
    R is the distance from the middle, with 1 in the corners, and A is the angle.
    """
    # The remap filter takes the nearest pixel, which looks rough. At twice the size, that isn't visible any more.
    size = 2 if width * height <= 2_100_000 else 1
    wide, high = width * size, height * size
    longer = max(wide, high) / 2
    corner = math.hypot(wide, high) / 2 / longer
    parts = {"U": f"((X-{wide / 2 - 0.5})/{longer})", "V": f"((Y-{high / 2 - 0.5})/{longer})"}
    parts["R"] = f"(hypot({parts['U']},{parts['V']})/{corner:.6f})"
    parts["A"] = f"atan2({parts['V']},{parts['U']})"

    def pixels(expression, middle, last):
        for name, value in parts.items():
            expression = expression.replace(name, value)
        return f"clip(({expression})*{longer}+{middle},0,{last})"

    maps = f"nullsrc=s={wide}x{high}:r=1:d=1,format=gray16le,geq=lum="
    return (f"[in]scale={wide}:{high},format=gbrp[picture];{maps}'{pixels(x, wide / 2 - 0.5, wide - 1)}'[x];"
            f"{maps}'{pixels(y, high / 2 - 0.5, high - 1)}'[y];[picture][x][y]remap,scale={width}:{height}:flags=area[out]")


@effect
def fisheye(width, height, strength):
    """The middle bulges out, like through a door viewer"""
    angle = mix(0.6, 1.36, strength)
    # How far from the middle a real fisheye lens puts things, compared to a normal one. The corners stay in place.
    scale = f"(if(lt(R,0.001),{angle / math.tan(angle):.6f},tan(R*{angle:.4f})/{math.tan(angle):.6f}/max(R,0.001)))"
    return bend(width, height, f"U*{scale}", f"V*{scale}")


@effect
def pinch(width, height, strength):
    """The middle is squeezed together"""
    power = mix(0.9, 0.35, strength)
    scale = f"pow(max(R,0.001),{power - 1:.4f})"
    return bend(width, height, f"U*{scale}", f"V*{scale}")


@effect
def swirl(width, height, strength):
    """The picture is stirred around its middle"""
    turn = f"(A+{mix(0.5, 6, strength):.3f}*pow(1-min(R,1),2))"
    distance = f"R*{math.hypot(width, height) / max(width, height):.6f}"
    return bend(width, height, f"{distance}*cos({turn})", f"{distance}*sin({turn})")


@effect
def ripple(width, height, strength):
    """Waves, like a reflection in water"""
    size = mix(0.004, 0.04, strength)
    return bend(width, height, f"U+{size:.4f}*sin(V*28)", f"V+{size:.4f}*sin(U*20)")


@effect
def mirror(_width, _height, _strength):
    """The left half is mirrored to the right. The strength makes no difference"""
    return "[in]crop=trunc(iw/4)*2:ih:0:0,split[left][copy];[copy]hflip[right];[left][right]hstack[out]"


@effect
def kaleidoscope(width, height, _strength):
    """One corner is mirrored to all four. The strength makes no difference"""
    return (f"[in]crop={width // 4 * 2}:{height // 4 * 2}:0:0,split[left][copy];[copy]hflip[right];"
            "[left][right]hstack,split[top][below];[below]vflip[bottom];[top][bottom]vstack[out]")


# --- Sharp and soft ---

@effect
def pixelate(width, height, strength):
    """Big square pixels"""
    block = max(2, round(max(width, height) * mix(0.004, 0.05, strength)))
    return simple(f"scale={max(1, round(width / block))}:{max(1, round(height / block))}:flags=area,"
                  f"scale={width}:{height}:flags=neighbor")


@effect
def blur(width, height, strength):
    """Everything out of focus"""
    return simple(f"gblur=sigma={max(width, height) * mix(0.001, 0.03, strength):.3f}:steps=3")


@effect
def sharpen(_width, _height, strength):
    """Crisper edges"""
    return simple(f"unsharp=5:5:{mix(0.4, 3, strength):.3f}:5:5:0")


@effect
def glow(width, height, strength):
    """Bright parts shine, like in a dream"""
    return (f"[in]format=gbrp,split[sharp][copy];[copy]gblur=sigma={max(width, height) * 0.012:.3f}:steps=2[soft];"
            f"[sharp][soft]blend=all_mode=screen:all_opacity={mix(0.2, 0.9, strength):.3f}[out]")


@effect
def tilt_shift(width, height, strength):
    """Sharp only in the middle, so that everything looks like a toy"""
    sigma = max(width, height) * mix(0.003, 0.015, strength)
    mask = (f"nullsrc=s={width}x{height}:r=1:d=1,format=gray,"
            "geq=lum='255*clip((abs(Y/H-0.5)-0.12)*5,0,1)',format=gbrp[mask]")
    return (f"{mask};[in]format=gbrp,eq=saturation=1.4,format=gbrp,split[sharp][copy];"
            f"[copy]gblur=sigma={sigma:.3f}:steps=2[soft];[sharp][soft][mask]maskedmerge[out]")


# --- Drawn ---

@effect
def edges(_width, _height, strength):
    """White outlines on black"""
    high = mix(0.3, 0.04, strength)
    return simple(f"format=gray,edgedetect=low={high / 2.5:.3f}:high={high:.3f}:mode=wires")


@effect
def sketch(_width, _height, strength):
    """A pencil drawing"""
    # A picture divided by a soft copy of itself is white, except where it changes.
    return ("[in]format=gray,split[picture][copy];"
            f"[copy]negate,gblur=sigma={mix(2, 14, strength):.3f}[soft];[picture][soft]blend=all_mode=dodge,format=gray,"
            "eq=gamma=0.35[out]")


@effect
def cartoon(_width, _height, strength):
    """Flat colors with dark outlines"""
    steps = round(mix(12, 4, strength))
    high = mix(0.3, 0.12, strength)
    return ("[in]format=gbrp,split[picture][copy];"
            f"[picture]smartblur=lr=3:ls=1:lt=20,eq=saturation=1.4,format=rgb24,"
            f"lutrgb={every_channel(f'round(val*{steps}/255)*255/{steps}')},format=gbrp[flat];"
            f"[copy]format=gray,gblur=sigma=1,edgedetect=low={high / 2.5:.3f}:high={high:.3f},negate,format=gbrp[lines];"
            "[flat][lines]blend=all_mode=multiply[out]")


@effect
def emboss(_width, _height, strength):
    """Pressed into metal"""
    force = mix(0.5, 2.5, strength)
    matrix = f"{-2 * force:.2f} {-force:.2f} 0 {-force:.2f} 1 {force:.2f} 0 {force:.2f} {2 * force:.2f}"
    matrix = " ".join(str(round(float(number))) for number in matrix.split())
    return simple(f"format=gray,convolution=0m='{matrix}':0rdiv=1")


# --- Old equipment ---

@effect
def vignette(_width, _height, strength):
    """Darker corners"""
    return simple(f"vignette=PI/{mix(8, 2.6, strength):.3f}")


@effect
def film_grain(_width, _height, strength):
    """Moving grain, like on film"""
    return simple(f"noise=alls={round(mix(6, 60, strength))}:allf=t+u")


@effect
def old_film(width, height, strength):
    """Brown, grainy, flickering and with dark corners"""
    return (sepia(width, height, 1)[:-len("[out]")]
            + f",eq=brightness='0.05*sin(n*2.1)*{strength:.3f}':contrast=1.15:eval=frame,"
            f"noise=alls={round(mix(8, 40, strength))}:allf=t+u,vignette=PI/{mix(6, 3, strength):.3f}[out]")


@effect
def vhs(width, height, strength):
    """Smeared colors, noise and lines, like a video tape"""
    shift = max(1, round(width * mix(0.002, 0.012, strength)))
    return simple(f"format=yuv444p,scale={max(2, round(width / mix(1.3, 3, strength)))}:{height},scale={width}:{height},"
                  f"format=rgb24,rgbashift=rh={shift}:bh={-shift},eq=saturation=1.3:contrast=0.92:brightness=0.03,"
                  f"noise=alls={round(mix(6, 36, strength))}:allf=t,{lines(height, mix(0.08, 0.3, strength))}")


def lines(height, darkness):
    """Return a filter that draws dark lines across the picture, like those of an old television."""
    return f"drawgrid=x=-1:y=0:w=0:h={max(2, round(height / 240) * 2)}:t={max(1, round(height / 480))}:c=black@{darkness:.3f}"


@effect
def scanlines(_width, height, strength):
    """Dark lines, like an old television"""
    return simple(lines(height, mix(0.2, 0.8, strength)))


@effect
def color_shift(width, _height, strength):
    """Red and blue slide apart, like a 3D film without glasses"""
    shift = max(1, round(width * mix(0.002, 0.03, strength)))
    return simple(f"format=rgb24,rgbashift=rh={-shift}:bh={shift}")


@effect
def glitch(width, height, strength):
    """Broken colors and stripes, like a bad connection"""
    shift = max(2, round(width * mix(0.01, 0.06, strength)))
    band = max(2, height // 12)
    chain = f"[in]format=rgb24,rgbashift=rh={shift // 2}:gv={max(1, shift // 6)}:bh={-shift // 2},split=3[base][one][two];"
    # Two stripes that jump up and down a few times a second. A still picture gets its two stripes too.
    return chain + (
        f"[one]crop={width}:{band}:0:'mod(floor(t*7)*{band * 5}+{band * 2},{height - band})'[one];"
        f"[two]crop={width}:{band // 2 or 1}:0:'mod(floor(t*5)*{band * 7}+{band * 7},{height - band})',negate[two];"
        f"[base][one]overlay=x={shift}:y='mod(floor(t*7)*{band * 5}+{band * 2},{height - band})'[half];"
        f"[half][two]overlay=x={-shift}:y='mod(floor(t*5)*{band * 7}+{band * 7},{height - band})'[out]")
