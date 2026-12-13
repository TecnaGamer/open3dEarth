# EDIT-22: owner questions (AskUserQuestion-ready; up to 4 per call, so Q1-Q4 in one call and Q5 in a second)

Each: question, header (<= 12 chars), options (first = recommended default), consequence. Open `mockup/index.html` or `shots/` first.

## Q1 Layout
- header: `Layout`
- question: "Is this the right overall layout for the editor: the 3D view fills the page, five tools on a thin rail at the left, a contextual panel at the right, and one bottom bar with the change timeline, state and Save?"
- options:
  1. "Yes, build this (Recommended)": migration steps S0-S6 start when the current editor tasks land; no new compiler feature needed.
  2. "Yes, but tools along the top": same components, rail becomes a top strip; costs viewport height on wide screens.
  3. "Keep the current form layout, restyle only": cheapest; keeps tools and state in the right column.
- default if unanswered: 1.

## Q2 Save and compile
- header: `Save flow`
- question: "When you press Save, should the world re-compile by itself in the background (one button), or stay a separate Compile button as today?"
- options:
  1. "Compile by itself after Save (Recommended)": one button; the badge turns from Approximate to Final without another click; a newer save replaces a waiting job.
  2. "Separate Compile button": as today; fewer background jobs, one more thing to remember.
  3. "Automatic, with a pause switch": automatic by default plus a "pause compiling" toggle for long sessions on big windows.
- default if unanswered: 1.

## Q3 Painted masks
- header: `Masks`
- question: "When you paint a zone with the brush, may the editor turn it into a clean outline (polygon) when you release, or must it keep the exact painted pixels?"
- options:
  1. "Clean outline (Recommended)": one zone type (polygon, as designed in EDIT-16); small, exact, easy to edit corner by corner; fine wiggles are smoothed.
  2. "Keep exact painted pixels": needs a second mask type (a raster stored as a declared input with its own hash); more faithful, more compiler work.
  3. "Outline now, pixels later if I miss them": start with 1, revisit after real use.
- default if unanswered: 1.

## Q4 Colours and theme
- header: `Look`
- question: "The design keeps the editor frame grey and uses colour only for state (amber = not saved, blue = saved, green = compiled, red = refused) and violet for zones. Dark frame by default, light available. OK?"
- options:
  1. "Yes: grey frame, state colours, dark default (Recommended)"
  2. "Same, but light by default"
  3. "I want an accent colour / more personality in the frame": costs the "colour means state" rule; I will propose two options.
- default if unanswered: 1.

## Q5 What to build first after the new layout
- header: `Order`
- question: "After the new layout, timeline and state bar (which work on today's edits), which power feature should get its UI first?"
- options:
  1. "Terrain brush, then zones and the terrain layer stack, then rules (Recommended)": follows what the compiler already has in progress (terrain sculpt), each step usable alone.
  2. "Rules first (generator settings by zone)": biggest step toward 'as powerful as code', but needs the rule ops and registry routes first.
  3. "Building footprint handles first": most visible art tool; needs the deferred footprint op.
- default if unanswered: 1.
