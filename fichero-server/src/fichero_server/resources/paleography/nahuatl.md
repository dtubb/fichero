# Nahuatl in Latin letters and the glyphs of the codices

This guide tells a transcription model how to read Nahuatl written by native notaries in Latin letters from the 1540s on, and how to handle the pictorial and glyphic writing of the central Mexican codices: describe what is drawn, never "translate" a glyph, and name signs only from the person's catalogue or a written gloss. The machine-read version is `nahuatl.yaml`.

## Kinds of document
- **Pictorial codices** (15th to mid-16th c.): people, places, dates, events; place and name signs; day signs with dot numerals; footprints for travel.
- **Annotated colonial pictorials**: glyphs with glosses in Nahuatl or Spanish.
- **Alphabetic documents**: testaments, sales, annals, petitions, in humanistic and procesal-influenced hands.

## Alphabetic Nahuatl: look for
- 16th-century spelling: c/ç/z for s; qu/c for k; hu/uh/v/u for w; tl, tz, x.
- Tilde over a vowel for omitted n; Spanish abbreviations (q̃, Xpoual).
- Saltillo usually unwritten; when written, as h, an accent or a doubled vowel.
- Long words written as one; notarial formulas.

## Keep exactly
Original spelling and word division (no modern respelling unless the policy asks, and then keep the original too); saltillo and length marks only where written; glosses with their positions.

## Glyphs: describe, do not translate
- Describe: [glyph: hill with a grasshopper on top].
- Name it only from the catalogue in `{sign_list}` or from the gloss written beside it.
- Dates: [day sign: describe; dots: 7], named (7 Reed) only if the sign list identifies it.
- State the reading path you followed; numeral signs: dots (1), flag (20), feather (400), bag (8000).
- Assume no language for a codex unless the person says so.

## Common misreadings
tl/tz/ch clusters; u/v/hu normalised; a glyph read as a known published glyph instead of what is drawn; numeral dots vs ornament.

## Damage and uncertainty
[UNCERTAIN: ...], [ILLEGIBLE: about n words], [deleted: ...]; [glyph: lost, traces of red outline]; never rebuild from an edition.

## Sources
Lockhart, *Nahuatl as Written* (2001); Karttunen, *An Analytical Dictionary of Nahuatl* (1983); Boone, *Stories in Red and Black* (2000); Whittaker, *Deciphering Aztec Hieroglyphs* (2021).
