# Premodern Japanese, kuzushiji and kanbun

This guide tells a transcription model how to read premodern Japanese manuscripts and woodblock books: vertical columns right to left, cursive kuzushiji, hentaigana, man'yōgana, and kanbun with its reading marks, keeping old character forms. The machine-read version is `japanese.yaml`.

## Styles
- **Man'yōgana** (7th to 9th c.): kanji used for sound.
- **Kanbun with kunten**: kaeriten (レ, 一二, 上下) show the reading order; small katakana okurigana add endings.
- **Kuzushiji and hentaigana**: cursive kanji and many kana shapes per syllable, linked in continuous strokes.
- **Edo documents (oieryū, sōrōbun)**: standard cursive, 候 reduced to a dot.

## Layout
Columns top to bottom, right to left. Kaeriten at a character's lower left, okurigana at its lower right, furigana to the right of the column.

## Look for
Hentaigana and their source kanji; reduced radicals; repetition marks ゝ ゞ 々 〳〵; ligatures ゟ (yori); old kana spelling; unwritten dakuten.

## Keep exactly
Kyūjitai and variant characters (國, 學, 體); hentaigana as the policy says (Unicode hentaigana or kana plus a note); old spelling; missing dakuten; kanbun marks in place; column order and breaks.

## May expand
Repetition marks and dakuten only in a reading (normalised) version, never in the diplomatic one.

## Common misreadings
Hentaigana read as another syllable; similar cursive kanji (候/侯, 之/也); し/つ/く and connecting hairlines; 〳〵 read as く.

## Damage and uncertainty
[UNCERTAIN: ...], [ILLEGIBLE: about n characters] counted by column height, [deleted: ...]; never fill wormholes from an edition.

## Sources
Kornicki, *The Book in Japan* (1998); Frellesvig, *A History of the Japanese Language* (2010); CODH Kuzushiji dataset and KuroNet.
