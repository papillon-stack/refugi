# Refugi

Refugi maps Barcelona's official climate shelters and public drinking fountains on one screen, so anyone caught out in the heat can find the nearest cool place or drink of water from their phone.

## What it does

- Shows 543 climate shelters and 1,760 drinking fountains as two toggleable map layers.
- Gives each shelter's opening hours, translated to English, with seasonal periods kept intact.
- Badges the 30 shelters the city itself warns are outdoor spaces that may not offer relief in extreme heat.
- "Find nearest" uses your location to point you to the closest shelter and fountain.
- Still works, and still looks deliberate, if the map tiles or the data fail to load.

## Live

https://papillon-stack.github.io/refugi/

## How to use it

1. Open the link. The map opens on Barcelona with every shelter (green) and fountain (blue).
2. Tap any marker for its name, address, district and — for shelters — opening hours. Use the toggle (top right) to show or hide either layer.
3. Tap **Find nearest** and allow location access to see the closest shelter and fountain to you.

## Known limitations

The data comes from Open Data BCN and is shown as plainly and honestly as possible. What this app deliberately does **not** do:

- **Hours are displayed, not computed.** It shows each shelter's published hours; it does not tell you whether a place is open right now. The city's timetables are seasonal and carry holiday exceptions and closure clauses — one venue lists "Every day and public holidays — 10.00–20.00", "Except 24 and 31 December and 5 January" and "Closed 25 December, 1 and 6 January" in a single entry — so a computed "open now" would risk stating something false.
- **82 of 543 shelters (15%) close entirely for August**, the month the app is most needed.
- **69 shelters publish no hours at all**, shown as "Hours unknown".
- **There is no venue-type field.** The city publishes none, so the shelter layer mixes libraries and civic centres with parks, school playgrounds and private businesses (*microrefugis*): a dental clinic sits alongside a library. All are official refuges, and none can be filtered by kind.
- **30 shelters carry the city's own warning** that outdoor spaces may not offer adequate thermal comfort in extreme heat. These are badged in their popup.
- **349 of 1,760 fountains have no name** in the source. They appear as "Drinking fountain" with their address.
- **Distances are straight-line**, not walking routes.
- **The data is a snapshot** committed when the site was built, not a live feed.
- **Barcelona only.**

## Data and credits

Climate shelters and drinking fountains: Open Data BCN (Ajuntament de Barcelona). Map tiles: OpenStreetMap contributors. Every figure above is computed from `data/refugi.json`.
