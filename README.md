# Night Clerk

Night Clerk is a free headline font that looks like it belongs in an old hotel: tall, very narrow, polite, and a little off. In BLOOD, the first O is a slit and the second one tilts a little. A crossbar sits too low. Now and then an N is the wrong way round. The font does that by itself, once or twice in a word, and you can still read it.

![BLOOD, Written in Blood, Take responsibility and Room 237 set in Night Clerk](specimen.png)

It is made for everybody who builds with the [Blood programming language](https://blood-lang.org): for the name of your project, a release, a talk, a poster or a sticker. It is a community font, made independently of the Blood project.

Open [`preview.html`](preview.html) in your browser to type your own words and see every character.

## Install it

Download [`NightClerk-Regular.ttf`](https://github.com/vinchtech/night-clerk/releases/latest/download/NightClerk-Regular.ttf), open it, and choose Install. On Linux, copy it to `~/.local/share/fonts` and run `fc-cache`.

It then appears as "Night Clerk" in your design, video and text apps.

## Use it on a website

Put [`NightClerk-Regular.woff2`](https://github.com/vinchtech/night-clerk/releases/latest/download/NightClerk-Regular.woff2) next to your stylesheet:

```css
@font-face {
  font-family: "Night Clerk";
  src: url("NightClerk-Regular.woff2") format("woff2");
}

h1 {
  font: 400 160px/1.1 "Night Clerk", serif;
}
```

## The odd letters

- In a double O, the first is a narrow slit and the second is wider and tilts slightly to the left: BLOOD, Room, Notebook.
- One or two other letters in a word can change too: a B with a high waist, an A with a very low bar, a mirrored N, or an E or R with its bar moved. Many words have none.
- Numbers never change, so version numbers stay calm.

You decide how odd it gets:

| What you want | In a design app | On a website |
| --- | --- | --- |
| Everything | nothing to do | nothing to do |
| Only the double O | turn on Stylistic Set 1 | `font-feature-settings: "ss01"` |
| A plain font | turn off Contextual Alternates | `font-feature-settings: "calt" 0` |

Browsers also switch the odd letters off when you use `letter-spacing`. This brings them back:

```css
h1 { letter-spacing: .02em; font-feature-settings: "calt"; }
```

## In Blender and other simple apps

Some apps can't swap letters by themselves, so they show two ordinary O's. Copy one of these words instead, paste it into your app, and choose Night Clerk. It looks strange here, and right as soon as you choose the font.

BLOOD:

```text
LD
```

Blood:

```text
ld
```

You can also copy them from [`preview.html`](preview.html). To make other words, use these characters:

| Letter | Capital | Small capital |
| --- | --- | --- |
| Narrow O | U+E000 | U+E010 |
| Tilted O | U+E001 | U+E011 |
| B with a high waist | U+E002 | U+E012 |
| A with a low bar | U+E003 | U+E013 |
| Mirrored N | U+E004 | U+E014 |
| E with a high bar | U+E005 | U+E015 |
| R with a low bar | U+E006 | U+E016 |

## Good to know

- **Capitals.** Small letters show as small capitals. Type "Written in Blood" for large and small capitals together, or "BLOOD" for large ones only.
- **Size.** It is made for big headlines, and the letters nearly touch. Use it from about 48 px.
- **Characters.** Figures, punctuation, the signs programmers use (such as `{ } [ ] < > = _ | \ / * ~ ^ $ # @` and the backtick), arrows, and the accented letters of the European languages that use the Latin alphabet.

## Where it comes from

Night Clerk is a modified version of [Cormorant](https://github.com/CatharsisFonts/Cormorant), designed by Christian Thalmann of Catharsis Fonts. The small capitals, the serifs and the beautiful curves are theirs. Night Clerk makes the letters much taller and narrower, draws the strokes and the holes again to fit, sets the letters close together, and adds the odd ones. Cormorant's makers are not involved in this version.

## Build it yourself

You need Python 3.10 or newer.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python source/build.py
```

```bash
.venv/bin/python source/check.py
```

The first script makes the files in `fonts/` and `preview.html` from `source/cormorant/`. The second one checks them.

The tilt of the second O is one number at the top of `source/build.py`: `TILT = 1.8`, in degrees.

## Licence

You may use Night Clerk for free, also in paid work, and you may change it and share it. It has the [SIL Open Font License 1.1](OFL.txt), the same as Cormorant. You can't sell the font files by themselves, and a changed version keeps the same licence.
