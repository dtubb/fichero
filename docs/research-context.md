# Research context

> 🤖 *AI Drafted (Not reviewed)*

Fichero did not invent how to read a manuscript with a computer. It puts the work of the handwritten text recognition (HTR) community into a Mac app, beside general vision models, so that a researcher can use both on their own photographs. This page says what it builds on and what it does not yet do.

## Local first

Your projects and their files stay on your Mac. The part of the app that does the reading runs on the Mac too, sandboxed, and reaches only the folders you pick. A fresh install runs its default workflows with models on the Mac: Apple's text recognition, Kraken, and models you download and run locally.

A cloud model is used only when you choose one and give Fichero your own API key for that provider. Start shows the estimated cost for each provider before a run, with a spend cap you set. When a step uses a cloud model, the page images or text for that step are sent to that provider.

## Kraken

[Kraken](https://kraken.re) is an open-source system for recognising historical and non-Latin scripts. Fichero uses it in two places:

- **Finding lines.** [Detect Segments (Kraken)](reference_manual/tool_references/workflows/detect-segments-kraken.md) uses Kraken's segmenter to find baselines and line regions.
- **Reading lines.** [Transcribe (Kraken)](reference_manual/tool_references/workflows/transcribe-kraken.md) reads each line with a Kraken recognition model. The reference page names the model the preset uses and its licence.

Set Up's **Find a Reader** says which readers ship with Fichero, which are on this Mac and which would download, and can search Hugging Face for manuscript readers. Each model is shown with its licence.

## Vision models

Fichero can also read a page or a line with a general vision model, run on the Mac or in the cloud. These models read a wide range of hands without training, and they can also invent text. That is why the two things below matter.

## Corrected pages and error rates

The HTR community measures a reader against ground truth: pages a person has transcribed. Fichero does the same on your material. Pages you have corrected are the measure, and **Compare on your pages** reports each reader's character error and word error against them. A number from someone else's benchmark says little about your scribe; a number from twenty of your own pages says a lot.

Text you edited by hand outranks a machine reading when a workflow reads the page again.

## Traced to the page

A transcription is kept line by line, each line with its shape on the photograph. Names, dates, quotations and statements are attached to the line and the reading they came from. A knowledge graph built this way can always be checked: every statement leads back to the words, and the words to the image.

## Formats

Fichero imports the layout and transcription formats the community already uses. Dropped together with their images, these pair with them:

- PAGE XML
- ALTO XML
- hOCR
- TEI
- Tesseract `.box`, which becomes character segments
- a `.txt` file beside an image, which becomes its transcription

Export writes Markdown, Word and Excel: see [Export to Desktop](reference_manual/tool_references/workflows/export-to-desktop-md-docx-xlsx.md).

## Not yet

- **IIIF.** Support for IIIF is in development and is not part of a release build.
- **A published user manual.** See the [guide by task](user-guide.md) in the meantime.
