# VideoSave design

Applies to the whole app. Direction approved by the owner on 27 December 2026: light theme, **studio hardware**
in 3D, real animation, and a separate Remix screen. Sources: UI UX Pro Max (depth, motion and touch rules).

**The idea:** VideoSave is a light, physical music device. You put a link in the slot, set a switch, and press a
key. The waveform is its one signature: a real 3D object on public pages, and the working timeline on Remix.

## Materials
One light, top left. Every highlight sits on the top and left, every shadow falls down and to the right.

| Material | What it is | Built with | Used for |
|---|---|---|---|
| Casing | The body of the device | `--background` | The page |
| Raised panel | A white slab with a lit top edge and a 3px solid lower edge | `panel` | Device, result tray, steps, comparison, FAQ, lists, dialogs, menus |
| Sunken well | A shallow recess with a shadow inside its top edge | `well` | Waveforms, the timeline deck, switch tracks, thumbnails |
| Field | A well with a clear outline, light inside | `field` | Text boxes and the link slot |
| Key | A button with a solid lower edge that goes down when pressed | `key` | Every main or outlined button |

- A panel never contains another panel. Inside one: wells, keys, grooves (1px dark line with a light line under it).
- Shadows are ink-coloured (`#12211F` at low opacity), in two layers: one tight, one soft. Never a coloured glow.
- Shading stays within one colour, to show form. No glass, neon, blur, decorative gradients or brand colours.

## Colour (light only)
| Role | Token | Hex | Used for |
|---|---|---|---|
| Casing | `--background` | `#E9EFEF` | The page |
| Surface | `--card` | `#FFFFFF` | Panels, menus, dialogs, white keys |
| Well | `--muted` | `#DDE6E6` | Recesses, skeletons |
| Line | `--border` | `#CBD6D6` | Grooves and the panel's lower edge |
| Control line | `--input` | `#738282` | Outline of fields and small controls |
| Ink | `--foreground` | `#12211F` | Text |
| Quiet ink | `--muted-foreground` | `#465654` | Details |
| **Accent** | `--primary` | `#0F766E` | Main key, chosen part, focus, progress |
| Accent dark | `--primary-strong` | `#0B5C56` | Side of the teal key, teal text on wells |
| Accent tint | `--accent` | `#D3ECE8` | Chosen rows, blocks |
| Error | `--destructive` | `#B42318` | Always with an icon and words |
| Warning | `--warning` | `#7A4A00` | Out-of-date and expiring files |

Text has at least 4.5:1 contrast on the material it sits on. No status by colour alone.

## Type
- Plus Jakarta Sans for everything. Noto Sans Arabic and Noto Sans Devanagari cover Urdu and Hindi titles,
  which keep their own reading direction but stay left-aligned in lists, after their number.
- Public pages: heading 48/52 bold (32/38 on phones), section 28/34 bold, body 16/26.
- Remix and History: title 20/28, section 15/22 semibold, body 14/20, small 12/16.
- Times, tempo and sizes use tabular numbers. No all-caps labels and no label above a heading.

## Space and shape
- 4px steps: 4, 8, 12, 16, 24, 32, 48, 80.
- Radius: 8px for keys and fields, 16px for panels, 10px for wells inside them.
- Controls 36px in tools, 48px on the device, and at least 44px on touch screens.
- Icons: Lucide, 16px, with a visible label or a tooltip and an accessible name.

## Layout
- **Download pages:** heading, then the device. The device is one panel: site switch at the top, the 3D waveform
  on its floor, the link slot in front. The result slides out from under it like a tray. Steps, comparison and
  questions follow, one panel each.
- **Sign in and Create account:** form on the left, the 3D waveform on the right (hidden on phones).
- **Remix (`/remix`):** a full-width working screen without the site footer. Compact, because it is a work tool.
```
┌ VideoSave   TikTok YouTube Instagram Remix Blog History ───────────┐
├───────────────────┬────────────────────────────────────────────────┤
│ Songs | Remixes   │ Remix title              Saved   Video | MP3   │
│ [Search] [Import] │ ▟ deck: song blocks to scale, overlapping ───▙ │
│ ▣ Song A 4:12 98  │ ▜ ──────────────────────────────────────────▛  │
│ ▣ Song B 3:50 102 │ 1 Song A  ▶ ▁▃[▆█▆▃]▁  0:42 to 1:50  ↑ ↓ ✕     │
│                   │     Crossfade 4 s                              │
│                   │ 2 Song B  ▶ ▁▂[▅█▇▅]▂  1:10 to 2:30  ↑ ↓ ✕     │
│                   ├────────────────────────────────────────────────┤
│                   │ ⬭ Match tempo    Total 2:24      [Make remix]  │
└───────────────────┴────────────────────────────────────────────────┘
```
  Built for 1366×768 first, then 1920×1080. Below 1024px the library and the remix become two tabs.
  The deck stays in view while sections scroll, on screens at least 700px tall.

## The 3D waveform
Rounded bars standing on the panel's own surface, with real light and soft shadows (`components/three/`).

| State | What it does |
|---|---|
| Opens | Bars rise from the centre, once |
| At rest | One stretch is raised and teal, like a chosen part on the Remix screen. It follows the mouse |
| Reading a link, preparing a file | A ripple travels along the bars |
| Ready | Bars turn teal from left to right and stay |

- Loads after the page. The flat waveform (`Signal`) shows first and stays if 3D isn't available.
- Draws only while something moves. Stops off screen, in a hidden tab and once settled.
- Decoration only: the words beside it carry the status, and it is hidden from screen readers.

## Motion
Motion shows what changed. It never delays a click.

| Moment | What happens | Time |
|---|---|---|
| Key | Rises 1px on hover, goes down on press | 90ms |
| Switches and tabs | The raised thumb slides across its track | 180ms |
| Dialogs, menus, FAQ answers | Tilt into place from their top edge | 260ms |
| 3D waveform opens | Bars rise, once | 800ms |
| A video is found | The tray slides out from under the device | 300ms |
| Adding, moving, trimming or removing a section | Rows and blocks glide to their new place | 250ms |
| Playing | The playhead crosses, and bars rise as it passes | real time |
| Downloading | The bar follows the real percentage, with size, speed and time left under it. Getting ready, joining and converting have no percentage, so the bar only moves | live |
| Making a remix | The bar follows the real percentage, then the tick draws itself | live |

Easing `cubic-bezier(0.22, 1, 0.36, 1)`. With reduced motion on, things change without moving, the 3D waveform
is a still picture, and progress still updates. No invented percentages.

## Components
- **Link slot:** one field with Paste and one main key. Errors sit under it.
- **Slide switch:** a well with a raised white thumb. For Video/MP3, tabs and the choice of site.
- **Toggle:** the same, for on and off (Match tempo).
- **Fader:** a groove with a white cap. For volume, with a mark at 0 dB.
- **Song block:** an extruded teal-tinted block. Lifts when it is chosen or playing. Overlaps where songs crossfade.
- **Section row:** waveform well with the chosen part raised in accent, start and end grips, matching time fields,
  play, volume, move up, move down, remove.
- **Grips:** drag, or use arrow keys (0.1 s, with Shift 5 s).
- **Action bar (Remix):** fixed at the bottom, so the outcome is never off screen. It shows the last settings and
  "Make remix", then the real percentage with Cancel, then "Your remix is ready" with Download, or the error.
- **Import window:** two tabs, YouTube and From this laptop. Files show their own progress and go on copying when
  the window is closed.
- **Messages that pop up:** top centre, under the header, so they never cover the main button. Not used when the
  error already shows beside the thing that failed.
- **Dialogs:** only for importing songs and confirming deletion. A delete dialog names the item.

## Keyboard on Remix
Space plays or pauses · `[` and `]` set start and end at the playhead · Alt+↑/↓ moves the section ·
Ctrl+Enter makes the remix · `/` searches songs. Edits save by themselves, and the open
remix is kept in the address, so a reload brings it back.

## States
- **Loading:** placeholders in the shape of the content.
- **Empty:** one sentence and the button that fixes it.
- **Error:** what went wrong and what to do, beside the thing that failed. If the database can't be reached, it
  says so and suggests the VPN.
- **Temporary files:** "Download before 9:40 pm tomorrow". Later "File deleted", with Import again for YouTube
  songs and Choose the file again for laptop files.
- **Out of date:** "You've changed the remix since. Make it again to hear the changes." The old file can still be downloaded.
- **Signed out:** the Remix link stays in the menu, and its page explains Remix and offers Sign in.
- **No access:** says so and offers the way back. Only then is the Remix link hidden.
