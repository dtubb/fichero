# Inscriptions, damaged texts and undeciphered signs

This guide tells a transcription model how to handle ancient or damaged inscriptions and signs nobody can read yet: state the direction, mark loss and uncertainty with the Leiden conventions, number signs against the person's sign list, and never guess a language, a value or a meaning. The machine-read version is `inscriptions-and-undeciphered.yaml`.

## First, describe
The object and surface, the inscribed field, breaks and wear, and the direction of writing (left to right, right to left, boustrophedon, vertical, around the object). Number lines as on the object.

## Look for
Word dividers, rulings, repeated sign groups, numerals vs other signs, erasures and recutting. Distinguish carved strokes (regular section and depth) from cracks and weathering.

## Keep exactly
Every sign as seen, carver's mistakes included; line division; sign numbers exactly as in `{sign_list}`. A sign not in the list gets a provisional label (X1, X2) and a description.

## The Leiden conventions
- `[abc]` lost, restored by the editor; `[- - -]` lost, length unknown; `[.3.]` three letters lost; `[-ca.5-]` about five.
- `ạ` (dot under) damaged, uncertain letter.
- `( )` expansion of an abbreviation: D(is) M(anibus).
- `< >` added or corrected by the editor; `{ }` superfluous, to be deleted.
- `⟦ ⟧` erased in antiquity; `\ /` added above the line by the carver; `vac.` deliberate blank.
- Another system only if the editorial policy names one; say which at the top.

## Never
Assign a language, a phonetic value or a meaning that is not in the sign list or given by the person. Never borrow a value from a look-alike sign of a known script. Restore only where a formula or duplicate makes it near certain and the policy allows.

## Common misreadings
Damage read as strokes; E/F, P/R, C/G/O, I/L/T in worn stone; mirrored letters in boustrophedon read as different letters; undeciphered signs given known values.

## Review checklist
Direction stated; brackets used in their Leiden meaning; gaps measured; signs numbered; nothing assumed.

## Sources
Dow, *Conventions in Editing* (1969); Krummrey and Panciera, "Criteri di edizione e segni diacritici" (*Tituli* 2, 1980); EpiDoc Guidelines; Daniels and Bright, *The World's Writing Systems* (1996).
