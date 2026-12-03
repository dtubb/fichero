# Getting started

> 🤖 *AI Drafted (Not reviewed)*

This page takes you from the download to a first folder of transcribed pages. It describes the Dev build that the [Download](download.md) page offers. Fichero is in Public Alpha: keep your original photographs somewhere else, and expect rough edges.

## What you need

- A Mac with Apple Silicon, running macOS 26 or later.
- Photographs or scans of documents: a folder of images, or PDFs.
- No account and no API key. A fresh install runs its default workflows on the Mac. A workflow that needs a key you have not set says so before it runs, and names the provider.

## 1. Install

[Download Fichero](https://github.com/dtubb/fichero/releases/latest/download/Fichero-dev.dmg), open the disk image and drag Fichero to Applications. After that, Fichero updates itself: choose **Fichero › Check for Updates…**.

## 2. Make a project and add your material

A project holds one body of material. Add a folder of images or PDFs to it. Every project has a **Sources** folder, where new material lands.

If you already have layout or transcription files for your images (PAGE, ALTO, hOCR, TEI, Tesseract `.box`, or a `.txt` beside each image), drop them together with the images. Each file pairs with its image, and the text and the line shapes come in with it.

## 3. Set Up

Choose **Project › Set Up…**. Set Up asks about your project, your material and what you want to do, and then shows a plan on a page called Ready. The goals read in order: transcribe, search, translate, then the knowledge graph, with names and statements under it.

Ready shows the plan, what will not run and why, and what has to download first. You can take a step out and put it back. Every step that runs a model offers **Choose a Model…**, which lists the models on this Mac and the ones you could download, with their size, their licence and where they run.

## 4. Start

Choose **Project › Start**. Before anything runs, Start shows what the plan will cost for each cloud provider you chose, with the spend cap beside the estimate. A plan that uses only models on your Mac costs nothing.

Start then works through the plan:

1. Pages are sorted into blank, typed and handwritten.
2. Each page is read by a reader for its kind. Faded pages are prepared first.
3. Names and dates are found.
4. **Find the Documents** proposes where each document starts and ends and what kind it is. You accept or reject the proposals in the folder's Inspector.

A large project is worked a folder at a time, so the first folder is readable early. The **Activity** window says how many folders are done, and a run that stops picks up where it left off.

## 5. Read and correct

Open a page. The Preview shows the photograph with the lines drawn over it; the Reader shows the transcription, one line for each line of the manuscript. Correct a line where the reading is wrong. Text you edited by hand outranks a machine reading when a workflow reads the page again.

Once you have corrected some pages, [measure the readers on them](user-guide.md#measure-a-reader-on-your-own-pages) before you run one over everything.

## Where next

- [The guide, by task](user-guide.md): which workflow does what.
- [Research context](research-context.md): the tools and formats Fichero builds on.
- [Download and release notes](download.md).
