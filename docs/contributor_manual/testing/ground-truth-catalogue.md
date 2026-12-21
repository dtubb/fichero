# Ground-truth catalogue for under-served languages and scripts (#8277)

Step 1 of 2: a catalogue, no downloads. Step 2 fetches the list at the end under a 3 GB budget.

## How to read this

- **VERIFIED** means I am sure the source exists and the url is real. It does not mean the data are aligned images and lines, or that the licence fits our use: the notes say what is missing.
- **UNVERIFIED** means a candidate from memory. The url is `none known` rather than guessed; resolve it through the discovery sources (Zenodo, Hugging Face, HTR-United) before fetching.
- Sizes and the fetch estimates are guesses, not measurements. Glottolog codes marked with `?` or incomplete are to be checked.
- Citation: none is given where the dataset's paper is not certain; the notes name the authors I recall.

## Already covered (45 sets under the gate's `gt/sets`, names in `slugs.json`)

Aljamiado, Maghrebi Arabic, Persian, Ottoman Turkish, Urdu, Malay Jawi, Fulfulde Ajami, Syriac (3 sets), Hebrew, Classical Armenian, polytonic Greek and Greek papyri, Chinese classical vertical, Japanese vertical print, Hindi, Malayalam, Newa Pracalit, Tibetan (layout only), Cherokee, Cree syllabics (handwritten), Nahuatl (Florentine Codex Book 12), Old Irish and other medieval vernaculars, Old French, Old Occitan, medieval Spanish, Old English, Czech, Latin variants, plus German, French, English and layout-model sets.

Gaps this catalogue addresses: all Southeast Asian and Indonesian scripts, Ethiopic, Tifinagh, N'Ko, Vai, Bamum, Coptic, Mongolian, Manchu, Tangut, Yi, Inuktitut and print syllabics, Quechua, Aymara, Guarani, Maya, Mixtec, Lakota, Sámi, Welsh, Basque, Glagolitic, runes, Pacific languages, and every ancient or sign-only script.

## Candidates

| id | name | languages (Glottolog) | script (ISO 15924) | period | kind | size | licence | url | format | status |
|---|---|---|---|---|---|---|---|---|---|---|
| htr-united | HTR-United catalogue | many | many | many | handwritten, print | index of 100+ sets; each set has its own size | per set (mostly CC BY / CC0 / Etalab) | https://github.com/HTR-United/htr-united | YAML catalogue entries pointing at ALTO/PAGE repos | VERIFIED |
| wikisource-proofread | Wikisource proofread page+image pairs (Index: namespace) | many; availability per language edition UNVERIFIED (candidates: cym, eus, sme, gle, jav, mya, khm, ban, mri, haw) | many | 19th-20th c. prints mostly | print, some handwritten | per language from a few hundred to tens of thousands of pages (UNVERIFIED) | CC BY-SA text, scans public domain | https://wikisource.org (per-language subdomain, MediaWiki API) | MediaWiki API: page image (Commons/IA scan) + proofread wikitext, no line boxes | VERIFIED |
| zenodo-search | Zenodo community search (keywords: HTR, OCR ground truth, transcription, per language) | many | many | many | mixed | varies | varies (check per record) | https://zenodo.org | record-dependent | VERIFIED |
| hf-datasets | Hugging Face datasets (task: image-to-text, per language) | many | many | many | mixed | varies | varies | https://huggingface.co/datasets | parquet / image folders | VERIFIED |
| escriptorium-public | eScriptorium public instances and Kraken model repository (zenodo-hosted models list their training sets) | many | many | many | handwritten, print | varies | varies | https://escriptorium.org | ALTO/PAGE export | VERIFIED |
| nah-alpha | Nahuatl, alphabetic colonial texts beyond the Florentine Codex | nahu1250/nhn | Latn | 16th-18th c. | handwritten | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| qu-colonial | Quechua and Aymara colonial and modern prints | cusc1236, nort2976 (Quechua), cent2142 (Aymara) | Latn | 16th c. to present | print and handwritten | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| grn-print | Guarani print | para1311 | Latn | 19th c. to present | print | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| myn-glyphs | Maya hieroglyphs: codices and inscription sign catalogues | maya1287 and Classic Mayan (cho), | Maya | Classic, 250-900 CE; codices to 15th c. | sign-only, painted and carved | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| mix-codex | Mixtec codices (pictographic) | mixt1426 | none (pictographic) | pre-1521 | pictographic manuscript | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| oji-syll | Ojibwe, Inuktitut, Cree and other Canadian syllabics print | ojib1240, inui1246, cree1271 | Cans | 19th c. to present | print, hymnals and Bibles | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| lkt-print | Lakota (Dakota) missionary prints | lako1247 | Latn | 19th c. | print | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| gez-ethiopic | Ge'ez and Amharic Ethiopic manuscripts and print | ethi1236 (Ge'ez), amha1245 | Ethi | medieval to present | handwritten and print | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| tifinagh-amhcd | AMHCD Amazigh handwritten character database | tuar1242, kabyl1... (Tamazight) | Tfng | 2010 | handwritten characters | about 25,000 character images (UNVERIFIED) | UNVERIFIED | none known | isolated character images | UNVERIFIED |
| nko-vai-bamum | N'Ko, Vai and Bamum | nkoo1234? (UNVERIFIED code), vaii1243, bamu1253 | Nkoo, Vaii, Bamu | 19th-21st c. | print and handwritten | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| cop-coptic | Coptic manuscripts | copt1239 | Copt | 4th-13th c. | handwritten | UNVERIFIED | CC BY-SA for text | https://copticscriptorium.org | text corpora; images not aligned (UNVERIFIED) | VERIFIED |
| ajami-hausa-etc | Ajami beyond Fulfulde: Hausa, Wolof, Swahili | haus1257, wolo1247, swah1253 | Arab | 18th-20th c. | handwritten | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| lontar-amadi | AMADI LontarSet (Balinese palm leaf) | bali1278 | Bali | unknown (palm leaf) | handwritten, palm leaf | about 100 leaves, annotated (UNVERIFIED) | UNVERIFIED | none known | word and character annotations | UNVERIFIED |
| sleukrith-khmer | SleukRith Set (Khmer palm leaf) | khme1253 | Khmr | unknown | handwritten, palm leaf | about 90 leaves (UNVERIFIED) | UNVERIFIED | none known | image + character/word/line annotation | UNVERIFIED |
| jav-lontara-batak | Javanese, Lontara, Batak, Lampung scripts | java1253, bugi1244, batk1245 | Java, Bugi, Batk | 19th c. manuscripts and modern prints | handwritten and print | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| mya-burmese | Burmese print and palm leaf | nucl1310 | Mymr | 19th c. to present | print and palm leaf | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| lao-tham-thai | Lao and Thai palm leaf; Tai Tham | laoo1244, thai1261, nort2740 | Laoo, Thai, Lana | 18th-19th c. | handwritten, palm leaf | UNVERIFIED | UNVERIFIED | http://laomanuscripts.net | images, with metadata (UNVERIFIED about transcriptions) | UNVERIFIED |
| mong-manchu | Mongolian vertical script and Manchu | mong1331, manc1252 | Mong, (Manchu uses Mong block) | 17th-20th c. | print and handwritten | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| tangut-yi | Tangut and Yi | tang1334, nuos1241 | Tang, Yiii | 11th-13th c. (Tangut); 16th c. to present (Yi) | print and woodblock; manuscript | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| baybayin | Baybayin (Philippines) | taga1270 | Tglg | 16th-18th c. | handwritten and print | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| ougr-sogd | Old Uyghur and Sogdian | oldu1237, sogd1245 | Ougr, Sogd | 8th-14th c. | handwritten | UNVERIFIED | UNVERIFIED | https://turfan.bbaw.de | transcriptions in TurfanForschung; line images not aligned (UNVERIFIED) | VERIFIED |
| haw-mri-pap | Hawaiian and Māori newspapers | hawa1245, maor1246 | Latn | 19th c. | print, newspaper | Papers Past: millions of pages, OCR text corrected by volunteers on some | CC BY-NC-SA for Papers Past text (UNVERIFIED for each title) | https://paperspast.natlib.govt.nz | OCR text, page image; Ulukau (https://ulukau.org) for Hawaiian | VERIFIED |
| sme-sami | Sámi (North, South, Lule) | nort2671, sout2674, lule1254 | Latn | 19th-20th c. | print | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| gle-gaelic | Irish and Scottish Gaelic hands and Gaelic type | iris1253, scot1245 | Latn (Gaelic type forms) | medieval to 20th c. | handwritten and print | UNVERIFIED | UNVERIFIED | https://www.isos.dias.ie | manuscript images with metadata; transcription alignment UNVERIFIED | VERIFIED |
| cym-welsh | Welsh newspapers and manuscripts | wels1247 | Latn | 18th-20th c. | print | about 1.1 million newspaper pages; text only OCR | CC0 for Welsh Newspapers Online (UNVERIFIED for all titles) | https://newspapers.library.wales | OCR text, not corrected | VERIFIED |
| eus-basque | Basque early print | basq1248 | Latn | 16th-19th c. | print and handwritten | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| glag-ocs | Glagolitic and Old Church Slavonic | chur1257 | Glag, Cyrl | 10th-17th c. | handwritten and print | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| runes | Old Norse runes (inscriptions) | oldn1244 | Runr | 8th-14th c. | inscription | Rundata: thousands of inscriptions, text only | UNVERIFIED | none known | text transliteration, no images aligned | VERIFIED |
| cuneiform-sign | Cuneiform sign detection dataset | akka1240, sume1241 | Xsux | 3rd-1st millennium BCE | inscription, tablets | about 2,000 annotated tablet image crops (UNVERIFIED) | UNVERIFIED | none known | bounding boxes per sign | UNVERIFIED |
| hieroglyph-hieratic | Egyptian hieroglyphs and hieratic | egyp1253 | Egyp, Egyh | 3000 BCE-4th c. CE | inscription (hieroglyphs), handwritten (hieratic) | UNVERIFIED | UNVERIFIED | none known | UNVERIFIED | UNVERIFIED |
| linear-ab | Linear A and Linear B | mino1241, myce1241 | Lina, Linb | 2nd millennium BCE | inscription, tablets | SigLA: sign database of Linear A; DAMOS: Linear B texts | UNVERIFIED | https://sigla.phis.me | sign images with identifiers (SigLA); text (DAMOS, https://damos.hf.uio.no) | VERIFIED |
| indus | Indus signs | indu1233 (undeciphered) | Inds | 3rd millennium BCE | inscription, seals | about 4,000 inscriptions in Mahadevan's concordance | UNVERIFIED | none known | sign sequences (Interactive Corpus of Indus Texts UNVERIFIED) | UNVERIFIED |
| rongorongo | Rongorongo | rapa1244 (undeciphered) | Roro? (UNVERIFIED ISO code) | unknown | inscription, wood tablets | about 26 objects | UNVERIFIED | none known | Barthel's transcription; images UNVERIFIED | UNVERIFIED |

## Notes per candidate

- **htr-united**: Index, not data. Filter entries by language before fetching; most are French, Latin, Spanish, German. Several already in our 45 sets.
- **wikisource-proofread**: Widest single source of print ground truth for small languages. Page level only; lines must be derived by the engine. Check each edition's proofread count before fetching.
- **zenodo-search**: Discovery channel, nothing to fetch itself. Use it to resolve the UNVERIFIED urls below.
- **hf-datasets**: Same discovery role; our Armenian set came from here.
- **escriptorium-public**: Model records on the Kraken repository often cite the training data location.
- **nah-alpha**: Florentine Codex Book 12 is already covered. Other Nahuatl alphabetic corpora exist as transcriptions (e.g. Wired Humanities projects); image-aligned releases not confirmed.
- **qu-colonial**: Wikisource has no large Quechua proofread set that I can confirm. Candidate: Wikimedia Quechua and Aymara editions, Bible and grammar scans on Internet Archive.
- **grn-print**: Candidate via Wikisource (gn edition) and Internet Archive catechisms.
- **myn-glyphs**: Candidates: Maya Hieroglyphic Database, Corpus of Maya Hieroglyphic Inscriptions (Harvard), Dresden/Madrid codex scans. Sign-level labels exist; line-level not.
- **mix-codex**: Mixtec Pictographic Manuscripts project. No text lines; layout/region ground truth at best.
- **oji-syll**: Our Cree set is handwritten Tesseract box files. Print syllabics ground truth would be new. Candidate: Internet Archive hymnals, Nunavut Hansard (parallel text, no images).
- **lkt-print**: Riggs and Williamson texts exist on Internet Archive; no proofread ground truth confirmed.
- **gez-ethiopic**: Beta maṣāḥǝft (https://betamasaheft.eu) holds transcribed texts and manuscript descriptions; image-aligned line data not confirmed. Amharic print synthetic corpora exist on Hugging Face (UNVERIFIED).
- **tifinagh-amhcd**: Es Saady et al. 2011. Character level only, no lines. Useful for a classifier probe, not for an OCR WER.
- **nko-vai-bamum**: No image-aligned set confirmed. N'Ko has an active Wikipedia and printed Bibles; Bamum archives at Foumban exist. Likely only synthetic data.
- **cop-coptic**: Coptic Scriptorium has normalised text, not line images. Image-aligned set would need an HTR-United entry (UNVERIFIED).
- **ajami-hausa-etc**: Candidates: Timbuktu and Northwestern University Arabic Script of Africa collections; no ground-truth transcriptions confirmed.
- **lontar-amadi**: Kesiman et al., ICFHR 2016 competition. Real dataset; I cannot confirm a current download URL.
- **sleukrith-khmer**: Chhay Sok et al. Real dataset; URL unconfirmed.
- **jav-lontara-batak**: Mostly character datasets on Kaggle (UNVERIFIED). Javanese Wikisource edition may carry proofread pages.
- **mya-burmese**: Candidate: Burmese Wikisource, and Burma palm-leaf collections at SOAS / British Library (images only).
- **lao-tham-thai**: Digital Library of Lao Manuscripts is real; transcribed lines not confirmed.
- **mong-manchu**: Manchu word recognition datasets published by Chinese groups (UNVERIFIED). Vertical layout would exercise our top-to-bottom, left-to-right path, which none of our 45 sets covers except Chinese and Japanese.
- **tangut-yi**: Tangut: block printed texts, Chinese Academy and Russian Institute collections. Yi: scriptures. Character-level sets likely.
- **baybayin**: Mostly modern synthetic or Kaggle character sets (UNVERIFIED).
- **ougr-sogd**: Digital Turfan Archive exists. Aligned lines not confirmed.
- **haw-mri-pap**: Page level only; corrections incomplete. Good for macrons and glottal marks (okina, kahako) that engines drop.
- **sme-sami**: Giellatekno / UiT holds corrected corpora (text); image alignment not confirmed. Sámi Wikisource.
- **gle-gaelic**: Irish Script on Screen is real. Our Old Irish set already covers glosses; Gaelic type print is new.
- **cym-welsh**: Ground truth would be Wikisource Welsh proofread pages instead.
- **eus-basque**: Candidates: Basque Wikisource and Euskal Herriko digital libraries. Nothing confirmed.
- **glag-ocs**: TOROT/PROIEL give text only. Glagolitic missal scans (Croatia) exist without transcription.
- **runes**: Samnordisk runtextdatabas is real; image-aligned data not.
- **cuneiform-sign**: Stötzner et al., 2023 paper; Zenodo record not confirmed. CDLI (https://cdli.mpiwg-berlin.mpg.de) and ORACC (https://oracc.org) are real, with transliterations at tablet level, no sign boxes.
- **hieroglyph-hieratic**: Thot Sign List and a hieroglyph detection dataset exist (UNVERIFIED urls).
- **linear-ab**: Sign-level only. Linear A is undeciphered: ground truth is sign identity, not reading.
- **indus**: Sign identity only.
- **rongorongo**: Sign identity only.

## Proposed first fetch list (budget 3 GB, estimated 3000 MB)

Ranked by coverage gained (a 1-9 judgement of how many languages or scripts the source adds that none of our 45 sets cover), ties broken by smaller size. UNVERIFIED rows are fetched only after the first task of step 2 resolves their url; any that does not resolve is dropped and the next row takes its budget.

| rank | id | status | est. MB |
|---|---|---|---|
| 1 | gez-ethiopic | UNVERIFIED | 300 |
| 2 | wikisource-proofread | VERIFIED | 900 |
| 3 | sleukrith-khmer | UNVERIFIED | 200 |
| 4 | lontar-amadi | UNVERIFIED | 300 |
| 5 | haw-mri-pap | VERIFIED | 400 |
| 6 | cuneiform-sign | UNVERIFIED | 500 |
| 7 | jav-lontara-batak | UNVERIFIED | 100 |
| 8 | glag-ocs | UNVERIFIED | 100 |
| 9 | oji-syll | UNVERIFIED | 150 |
| 10 | tifinagh-amhcd | UNVERIFIED | 50 |

Not in the list: discovery sources (`zenodo-search`, `hf-datasets`, `escriptorium-public`, `htr-united`'s index) and every row that did not fit the budget; those stay in the catalogue for later rounds.

## Stress cells (#8300)

An entry fills stress cells through a `stress` block in the YAML (fields and convention record: specs/harness/stress-corpus.md,
"The catalogue: stress fields"). No entry fills a cell yet; each entry that does is listed here by id, with its cells, pin, licence and
convention source, and `scripts/check_stress_catalogue.py` refuses a block that is not VERIFIED, not on the allowed licences, has fewer than
three pages, a page without a SHA-256, or an incomplete convention record.
