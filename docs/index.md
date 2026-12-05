---
hide:
  - navigation
  - toc
---

<p align="center">
  <img src="assets/icon.png" alt="Fichero icon" width="256">
</p>

# Fichero

Fichero is a Mac app for researchers who work from photographs of archival documents. You photograph the pages in the archive; Fichero helps you read them. It transcribes handwriting and print with models that run on your Mac or, when you choose, in the cloud. It finds the people, places, dates and events in the text, and it keeps every one of them tied to the line on the page it came from.

It is made for anthropologists and historians, by an anthropologist, and it draws on the tools of the handwritten text recognition community. [Getting started](getting-started.md) takes you from the download to a first transcribed folder.

**Fichero is open source. It is in early days, 100% vibe coded, and in Public Alpha.** Keep your original photographs.

<!-- screenshot slot: the main window. Un-comment when docs/assets/screens/main-window.png is there. -->
<!-- <p align="center"><img src="assets/screens/main-window.png" alt="The Fichero main window: a project's folders, a page photograph with its lines drawn over it, and the transcription beside it" width="900"></p> -->

<div style="text-align: center" markdown>

--8<-- "docs/_latest.md"

macOS 26+, Apple Silicon.

</div>

---

## Getting started in 5 minutes

1. **Install.** [Download Fichero](download.md), open the disk image and drag Fichero to Applications.
2. **Open a first library.** Make a project and add a small folder of page photographs or PDFs, twenty pages or so. Fichero ships no sample library, so start with pages of your own.
3. **Run a first recipe.** Choose **Project › Set Up…** and answer its questions. The plan it shows is the project's recipe. Choose **Project › Start**, and Fichero sorts the pages into blank, typed and handwritten and reads each with a reader for its kind. With the models on your Mac this needs no account and no API key, and costs nothing.

[Getting started, step by step](getting-started.md){ .md-button }

## The guide, by task

<div class="grid cards" markdown>

-   :material-camera: __Bring in what you photographed__

    ---

    Drop a folder of images or PDFs into a project. Layout and transcription files
    you already have (PAGE, ALTO, hOCR, TEI, plain text) pair with their images.

    <!-- ![Adding a folder of page photographs to a project](assets/screens/import.png) -->

    [Add your material](getting-started.md#2-make-a-project-and-add-your-material)

-   :material-format-line-spacing: __See the lines on the page__

    ---

    Source shows the photograph with a segment drawn over each line. Three line
    finders ship with Fichero, and you can draw, reshape, join and split lines by hand.

    <!-- ![Source: a page photograph with a segment drawn over each line](assets/screens/source-segments.png) -->

    [Find the lines on a page](user-guide.md#find-the-lines-on-a-page)

-   :material-book-open-variant: __Read and correct the transcription__

    ---

    The Reader shows the transcription beside the photograph, one line for each line
    of the page. Text you correct by hand outranks a machine reading when a workflow
    reads the page again.

    <!-- ![The Reader: the transcription beside the page photograph](assets/screens/reader.png) -->

    [Transcribe](user-guide.md#transcribe)

-   :material-magnify: __Search the archive__

    ---

    Search a project or a folder by keyword or by meaning. Each hit shows the passage
    with the matched words marked.

    <!-- ![Search results, each with its passage and the matched words marked](assets/screens/search.png) -->

    [Search](user-guide.md#search)

-   :material-progress-clock: __Follow a run__

    ---

    A large project is read a folder at a time. Activity says how many folders are
    done, and a run that stops picks up where it left off.

    <!-- ![Activity during a run](assets/screens/activity.png) -->

    [What Start does](getting-started.md#4-start)

-   :material-graph: __People, places, events, traced to the page__

    ---

    Names, dates and statements (who did what, where and when) sit on the line
    they were read from, and build into a knowledge graph you can correct.

    <!-- ![The knowledge graph of a project](assets/screens/knowledge-graph.png) -->

    [Find people, places, dates and events](user-guide.md#find-people-places-dates-and-events)

</div>

Every task, with the workflow that does it, is in [the guide](user-guide.md). [Research context](research-context.md) says which tools and formats Fichero builds on, and how to measure a reader on pages you have corrected.

[Download and release notes](download.md) · Fichero is [open source](https://github.com/dtubb/fichero) under [AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html).

---

