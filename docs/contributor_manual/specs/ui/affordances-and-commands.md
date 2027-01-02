# Affordances and Command Coverage — every action findable, every control legible — Design Spec (#TBD)

> Milestone: affordances-and-commands
> Manual: TBD — a section of "Finding your way around": that every action is in the menu bar and in the
> menu of the thing it acts on; what a right-click on empty space and on a path component does; how to
> reorder an outline by drag and by key; what the small icons in the Reader, the segment outline and the
> canvas say; and that a failed action always says so in an alert.
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it; code
> makes them pass. **Status: DRAFT — awaiting approval before tests/code.**
> Direction given by the owner 2026-11-28 (paraphrased throughout), after the article "Obvious
> Affordances Are Due for a Comeback" (<https://daringfireball.net/2026/11/obvious_affordances_are_due_for_a_comeback>,
> 2026-11-26; cited, not quoted). This file is the APP-WIDE rule and the audit behind it. It restates no
> other spec: `menus-and-commands.md` stays the owner of the menu bar's structure, the one command table
> and the chords; `panes-workspaces.md` of the pane heads and bars; `segment-editor.md` and
> `../source/segment-editor-crud.md` of the segment tools and the Order list; `reader-view.md` of the
> Reader; `canvas-organize.md` and `library-view-modes.md` of the canvas; `sidebar-crud.md` of the
> sidebar's verbs; `../safety/undo-trash-rollback.md` of undo. Ids here are `affordances.*`; the lines this step adds
> to the Reader and the segment editor are `reader.density.*` and `segment-editor.outline.*` /
> `segment-editor.density.*` in their own files.
> Extended 2026-12-01 (owner: "for source and editors we want affordances"): the Source view, the
> segment editor, the Reader and its line editor, the Segments pane, the Inspector's actions and the
> pane head are read control by control ("Source and the editors, control by control"), with their
> behaviours under J, their questions under "For the owner: Source and the editors", Stage 7 of the
> build order and a test per line.
> Tags: [OK] built · [PARTIAL] exists in part / not wired · [GAP] not built · [BROKEN] seen fail.
> A [GAP] here cites the nearest tracked issue; "file: A<n>" names the issue the manager still has to
> file (the list is "Issues to file", near the end).

## Questions for the owner (design choices, each with a recommendation)

These are the owner's to settle. Until one is answered, the behaviours below hold its recommendation
as the default.

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q1. Where do the Reader's density icons live?** The Reader's Options were ruled into its bottom bar
(`reader.content.options-in-the-bottom-bar`, a menu). The owner now asks for small visible icons.
*Recommendation:* keep ONE bar, the bottom bar. Its left end is a group of small show/hide toggles
(regions, lines, words, and one "more kinds" pop-up); its right end is four value buttons that show
the page's current direction, orientation, script and language and open a menu to change them. The
Options menu keeps what is rare (Neighbouring Pages, Notes, Readings). Nothing is added to the head.

```
┌─ Reader ─────────────────────────────────────────────────────────────────────────┐
│ ⌂ Library › ▤ Box 3 › ▢ Letter 12 › ▯ p. 2                                    ⋯ │  head: the path, the pane menu
├──────────────────────────────────────────────────────────────────────────────────┤
│  1 ▍Dear Sir,                                                                    │
│  2 ▍I have received yours of the 4th inst. and                                   │
│  3 ▍beg to say that the goods were shipped                                       │
│                                                                                  │
├──────────────────────────────────────────────────────────────────────────────────┤
│ [▣ Regions][☰ Lines][▭ Words][⋯ Kinds ▾]  │  Order: As written ▾  │              │
│                               [⇥ LTR ▾][⟳ 0° ▾][✎ Latin · cursive ▾][◍ en ▾] [☰▾]│  bottom bar
└──────────────────────────────────────────────────────────────────────────────────┘
   on = filled glyph, off = outline glyph; each has a tooltip naming the state ("Hide Regions")
   a value button always shows its value; "Mixed" when the lines differ; dimmed with a reason when no page
```

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q2. How dense is a row of the segment outline?** *Recommendation:* a row shows a value glyph only
where the segment DIFFERS from its parent (a right-to-left line in a left-to-right region, a region
turned 90°, a line in another script or language); an inherited value is not repeated. Each glyph is a
small menu button. The page's own values are in the outline's head row. The show/hide toggles are the
same group as the Reader's, in the outline's bottom bar beside its filter. No move buttons anywhere
(settled, #7111).

```
┌─ Segments ───────────────────────────────────────────────────────┐
│ ▯ p. 2   Order: As written ▾        [⇥ LTR ▾][⟳ 0° ▾][✎ Latin ▾][◍ en ▾] │  head row: the page and its values
├──────────────────────────────────────────────────────────────────┤
│ ▾ ▣ 1  Region · Heading                                          │
│      ☰ 1.1  Dear Sir,                                            │
│ ▾ ▣ 2  Region · Paragraph                              [⟳ 90°]   │  only what differs from the parent
│      ☰ 2.1  I have received yours of the 4th                     │
│      ☰ 2.2  שלום רב                          [⇤ RTL][◍ he]      │
│      ☰ 2.3  beg to say that the goods                            │
│ ▸ ▣ 3  Region · Marginal note                          (hidden)  │  a hidden kind is dimmed, never removed
│                                                                  │
│            (right-click here: the page's menu)                   │  empty space is the page
├──────────────────────────────────────────────────────────────────┤
│ [▣ Regions][☰ Lines][▭ Words][⋯ Kinds ▾]        ⌕ Filter         │  bottom bar: show/hide and the filter
└──────────────────────────────────────────────────────────────────┘
   drag a row: reorder; drop on a region: it becomes that region's; drop on empty space: out to the page
   ⌘↑ ⌘↓ move · Tab ⇧Tab in and out of a region · ↑ ↓ select · Return rename (Q3)
```

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q3. Which keys move a row when the outline has focus?** The owner leans to ⌘↑ / ⌘↓ (move) and
Tab / ⇧Tab (in and out of a region). Three things already hold those keys: `segment-editor.md`'s key
map gives ⌘↑ / ⌘↓ to "up to parent / down to first child" and Tab / ⇧Tab to "next / previous in
reading order" on the page; the 2026-11-08 chord audit gives ⌘↑ to Go › Enclosing Folder; and the
built Order list moves rows with ⌥⌘↑ / ⌥⌘↓ / ⌥⌘⇞ / ⌥⌘⇟. *Recommendation:* scope by focus, and keep one
chord in the menu. With the OUTLINE focused: ⌘↑ / ⌘↓ move, Tab / ⇧Tab indent and outdent, arrows
select, Return renames (the owner's set). With the PAGE focused the existing map is untouched. The menu
items Move Up / Move Down show ⌥⌘↑ / ⌥⌘↓ (unique app-wide, already built) and those keep working in
both places; ⌘↑ / ⌘↓ are the outline's focus-only keys, the way the list's own `onKeyPress` handlers scope
its keys to the focused list. The alternative is one chord only (⌥⌘↑ / ⌥⌘↓) and no ⌘↑ / ⌘↓.

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q4. A Segment menu, or Edit › Segments ▸?** The brief allows either; `menus.edit.segments-submenu`
was ruled on 2026-11-08 (Edit › Segments ▸), while `segment-editor.md`'s key map says "a Segment menu".
*Recommendation:* keep Edit › Segments ▸. One more top-level menu would make ten, and the verbs act on a
selection, which is Edit's rule (`menus-and-commands.md`, Review 2026-11-08, grouping rule 1).

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q5. An action that cannot apply: greyed or absent?**
`source.editor.segment-verbs-are-the-same-everywhere` says absent; `menus.disabled-says-why` says
disabled with a reason. *Recommendation:* both, by place. The MENU BAR never drops an item: it is
disabled and says why, so the menu is a stable map and Help › Search finds it. A CONTEXT MENU shows
only what applies to what was clicked, except a verb the person would expect there (Paste, Delete, Run
Recipe…), which stays, disabled, with its reason.

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q6. Is a command palette built?** *Recommendation:* not now. On macOS, Help › Search already finds
and runs every menu-bar item by name; a complete menu bar is the palette. Revisit when a command has
no sensible menu home.

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q7. A run that fails minutes after it started: an alert?** The rule (settled) is that a failed or
refused action shows an alert. *Recommendation:* a refusal or failure the person is waiting on (the
click's own answer: Start refused, a delete failed) is an alert on that window. A run that fails later
shows an alert on the window that started it when that window is still open; when it is closed, a
system notification that opens Activity at the failed row. Activity's red row is the record in both
cases, never the only sign.

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q8. A control with three or more states: a cycler or a pop-up?** *Recommendation:* two states is a
toggle whose label or tooltip names the state it is in; three or more is a pop-up menu button that
shows the current value and lists every state. A click-to-cycle control stays only where each state
is labelled on the control itself and the last click returns to the first state.

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q9. The canvas's density group.** *Recommendation:* the same idiom as the Reader's bottom bar: a
left group of show/hide toggles (Links, Sets, Proposals, Labels), a right group of value buttons
(Arrange By ▾, zoom percentage ▾ with Zoom to Fit), and the tools of `canvas-organize.md` in the head.

```
┌─ Items · Canvas ─────────────────────────────────────────────────────────────────┐
│ ⌂ Library › ▤ Box 3                    [↖ Select][⤳ Link][▦ Set][# Order]     ⋯ │  head: the path, the tools
├──────────────────────────────────────────────────────────────────────────────────┤
│        ▢ Letter 12 ──reply to──▶ ▢ Letter 9                                      │
│                    ▢ Receipt                                                     │
│                              (right-click here: the folder's menu)               │
├──────────────────────────────────────────────────────────────────────────────────┤
│ [⤳ Links][▦ Sets][✦ Proposals][A Labels]   │   Arrange By: As Filed ▾   [⤢ Fit] 85% ▾ │
└──────────────────────────────────────────────────────────────────────────────────┘
   a folder opens with every card in view (#7110); "3 cards off-screen ▸" appears when a pan hides any
```

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q10. Previous / Next in Order, at the top of the outline.** The audit found the outline's second
up-and-down pair is not a second Move pair: it steps the SELECTION through the order
(`Views/Components/ReadingOrderPicker.swift:62-67`), and reads as Move Up / Move Down. *Recommendation:*
remove it with the move buttons (settled, #7111): ↑ and ↓ already select the previous and next row. The
alternative keeps the pair with a label ("Select Next") and adds the two to the menu bar, where
neither is today (no "Next in Order" under `App/Menus`).

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q11. Does an unpinned pane show its path?** `panes.chrome.breadcrumb-only-when-pinned` ([OK]) shows
the path on the Mac only when the pane is pinned; the rulings of 2026-11-28 make the path a place to
act on a container. *Recommendation:* show the path in every pane head that shows a container or a
thing inside one (Items, Source, Reader, Segments), pinned or not; the pin keeps its own glyph. This
changes an [OK] line's acceptance, so it is the owner's to rule; until then the path's new behaviours
apply wherever the path is shown.

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q12. Does a path component take a drop?** The Finder's path bar does: a drop on a component moves the
dragged items into that folder. A comment in the code already says "droppable"
(`Views/Shell/PaneHead/PaneHead.swift:43-45`) and nothing does it. *Recommendation:* yes, with the
sidebar's grammar (plain is move, ⌥ is copy, ⌘⌥ is alias) and its highlight; not specced as a behaviour
until ruled.

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which the behaviours below already hold. **Q13. One name for deleting an order.** "Delete This Order…" (the picker) and "Delete Pass" (the
Inspector's Making section) run the same deletion. *Recommendation:* "Delete This Order…" in both, and
the Making section says which pass the order came from in its confirmation.

### For the owner: Source and the editors (2026-12-01)

Look-and-feel choices raised by the reading of the Source view, the segment editor, the Reader and
its line editor, the Segments pane, the Inspector and the pane head (the tables are under "Source and
the editors, control by control"). Each has its options and a pick; the behaviours under J hold the
pick until it is answered.

**Q14. What does a button look like in these panes?** Options: (a) the accessory-bar look the pane head
already has (`.paneBarButtonStyle()`): no shape at rest, a bezel on hover; (b) a raised button always;
(c) a faint shape behind the glyph at rest, stronger on hover. *Pick:* (a) in the bars (head, tool row,
bottom bar, find bar), because they are rows of controls and read as such; (c) for controls that float
over the image (the zoom pill, the magnifier strip, a drawn box's badge), where a hover-only bezel cannot
be seen against a photograph; and (c) for the Inspector's text actions ("Make This Count", "Withdraw",
"Restore"), which today are borderless text beside inert text.

```
bars (a):      [↖ Select] [▭ Region] [⬠ Polygon] [╱ Baseline] [✂︎ Split]      bezel on hover, label always
over image (c): ( − ) 70% ( + ) ( ⤢ ) ( 1 )  │  ( ◎ Loupe ) ( ▬ Magnifier )   a faint capsule at rest
Inspector (c):  Reading by Kraken · step Read            ( Make This Count ) ( Correct This Line… )
```

**Q15. How does an armed tool or an on toggle show?** Options: (a) tint only (today); (b) a selected
bezel, a filled glyph, and the cursor on the page; (c) (b) plus the tool's name in a status line under
the row. *Pick:* (b). A second click or Esc puts the tool down and returns to Select; there is never
"no tool".

**Q16. When are a box's handles drawn?** Options: (a) only in Segments mode with one box selected
(today); (b) whenever a press on an edge would resize, for one box or the frame of several; (c) on hover
only. *Pick:* (b), with a move cursor over the box and a resize cursor over an edge, so the page says
what a press will do before it is pressed.

**Q17. An Inspector action that cannot apply: dimmed or absent?** Q5 answers it for menus. For the
Inspector's buttons, options: (a) the actions for a selection keep their places and a dead one is dimmed
with its reason; (b) a button is absent when it cannot act (today). *Pick:* (a). A section still comes
and goes with its content (no Hands section on a page with no hands), a single button does not.

**Q18. Where does text get edited, if never in the Inspector?** The Inspector today has "Edit…" (an
inline editor on the reading that counts), "Type a Reading…" (an alert with a field), and an Order tab
whose rows rename in place. Options: (a) each becomes an ACTION that opens the one correction sheet
(Correct This Line…), and the Order tab selects and reorders only; (b) the action moves the focus to the
line in the Reader; (c) keep the inline editors. *Pick:* (a): one place to correct a line, reached from
the Reader, the outline, the menu bar and the Inspector alike. This changes two older lines, which are
the owner's to rule: `source.editor.double-click-a-line-edits-it-in-the-inspector` (work order of
2026-11-11) and `source.editor.inspector-form-edits-the-selection-at-once`. *Pick for the form:* setting
an attribute (kind, direction, language, a hand) is an action on the selection and stays; its free-text
row shows the value with "Change…" instead of an empty field.

**Q19. How does typing in the Reader show that it is not yet saved?** Options: (a) a Save / Revert pair
on the line while it differs (the Lines lens has it, shown only after typing); (b) autosave as today in
the Page lens, with a mark on the line ("Edited", "Saving…", "Saved") and Revert beside it; (c) nothing
(today's Page lens). *Pick:* (b) in both lenses: it changes no saving rule of `reader-view.md`, and the
line itself says where it stands. Return (split the line) and ⌫ at the start (join) say what they did,
with Undo.

**Q20. Counters: a visible label, or a tooltip?** "3/12", "1/3", "120px", "3 of 12", "42%". Options:
(a) visible words ("Page 3 of 12", "Rendition: Original", "3 of 12 segments", "42% sure"); (b) a short
visible prefix ("p. 3/12") with the full words in the tooltip; (c) tooltip only. *Pick:* (a) where the
bar has room and (b) in the narrow head; never (c): the density rule of this spec says a label is not
clutter.

**Q21. One menu for a right-click on the page, or one per mode?** Options: (a) one page menu in groups
(the segment verbs when a segment is under the pointer or selected, then Zoom, Loupe and Magnifier,
Rendition ▸, Pass Shown ▸, Previous / Next Page, Reload, Full Screen); (b) the segment menu in Segments
mode and a page menu in the other two; (c) today: segment verbs only. *Pick:* (a), with Q5's rule for
what a context menu lists.

**Q22. Which glyphs change?** Each pair below is one glyph on two verbs today. *Pick:* the head's "show
the zoom controls" takes a controls glyph (`slider.horizontal.3`) and Zoom In keeps the plus magnifier;
Zoom to Fit takes a fit glyph and Full Screen keeps the outward arrows; the magnifier strip's position
menu takes a move glyph and its toggle keeps the half-filled rectangle; Clean Up the Folder takes a
sparkles glyph and the pass keeps the stack; the Split tool takes a knife-like glyph and is named Split,
so scissors means Cut only; Select Brush takes a selection glyph; the baseline tool is named Baseline;
the Inspector's corrections menu is a titled pop-up; the tools toggle takes a tools glyph and "…" means
overflow only. The alternative is to keep the glyphs and add a text label to each control.

**Q23. What does Esc do in the segment editor?** Today it abandons a drawing, puts a tool down, ends add
mode or clears the selection, and leaving Order by Esc COMMITS the order. Options: (a) Esc always cancels
the innermost thing in progress and never commits; Return commits; (b) today. *Pick:* (a), with the hint
by the pointer saying what Esc will do ("Esc: discard this order").

**Q24. How does a pinned pane show, and does Follow Focus stay?** Options for the pin: (a) a pin mark
beside the pane's name in the head, with "Unpin Pane" in the menu; (b) the path appearing (today).
*Pick:* (a); Q11 separately asks whether the path shows unpinned. Follow Focus is always dimmed today
(`linkingIsBuilt` is false) and explains itself inside a submenu that cannot open. *Pick:* remove the
entry until `panes.link.from-the-pane-menu` is built.

**Q25. Where do the pane menu's verbs sit in the menu bar?** Options: (a) one View › Pane ▸ submenu for
the focused pane (Kind ▸, View As ▸, Pin, Full Screen, Show Tools Row, Close); (b) each where its nearest
neighbour is (Close under File, Full Screen under View, Pin under Window). *Pick:* (a); the placement is
`menus-and-commands.md`'s to record once ruled.

### For the owner: the Inspector's layout and a line's words (conventions review 2026-12-10)

From `reviews/2026-12-10-ux-review-first-pass.md`, sections 3 and 4, asked for by the owner on 2026-12-10
(paraphrased: the Inspector's layout and editing a line are weak; judge them against the Mac's
conventions for autosave, Escape, Undo and inspectors). The review was read from the code; its
screenshots are still to take (its Step U0). The three lines under J marked Q26, Q27 or Q28 hold the
pick until it is answered.

**Q26. How is the Inspector laid out for a line?** Today: the four section icons, under Source a second
row of tabs (Content, Info, Outline, Order), and for a line a form, then four titled boxes (Readings,
Details, History, Links and Rights), then an Order list with a scroll of its own, at most 260 points
high. Options: (a) one row of tabs and under it ONE scrolling form of sections, each with a title and a
disclosure triangle, a closed section staying closed, an empty one hidden, shared values and "Multiple
Values" for several lines; (b) today's rows and boxes, with the doubled "Readings" title removed and the
Order list in the column's scroll. *Pick:* (a): it is how a Mac inspector is built (Xcode, Keynote), a
person closes what they do not use, and nothing scrolls inside something that scrolls. It reorders the
sections ruled on 2026-09-27 (`source/build-notes-inspector.md`, ruling 2) and removes none.

```
(a)  │ (▤) (✎) (◇) (▦)                 │      (b)  │ (▤) (✎) (◇) (▦)                 │
     │ Page › Region 2 › Line 4        │           │ [Content│Info│Outline│Order]    │
     │ [picture of the line          ] │           │ Page › Region 2 › Line 4  Add▾ 🗑│
     │ ▾ Readings                 3  ⋯ │           │ ┌ form ───────────────────────┐ │
     │ ▾ Kind and Direction            │           │ ┌ Readings ───────────────────┐ │
     │ ▸ Hands                         │           │ ┌ Details ┐ ┌ History ┐ …       │
     │ ▸ Certainty and Damage          │           │ ┌ Order (its own scroll) ─────┐ │
     │ ▸ Order   ▸ History   ▸ Links…  │           │ [Filter                       ] │
```

**Q27. When are a line's words saved?** Today five editors save by four rules: the Lines row on Return
or its Save button, and a typed line that was not committed is gone when the window closes; the
Inspector's Edit… on Save, its draft dropped when another line is selected; Correct This Line… on Save,
with no Undo; the served page by itself, two seconds after typing stops or on leaving the line. Options:
(a) a line is saved when the person leaves it (Return, Tab, a click elsewhere, the page or the pane
changing, the window closing, quitting) and two seconds after typing stops; Esc puts back what was saved
and leaves the field; ⌘Z, with the focus outside a field, takes back one save; no Save button, Q19's
mark says where the line stands; (b) explicit Save everywhere, with a question before a draft is
dropped; (c) today. *Pick:* (a): it is the served page's rule already and a Mac list's (a renamed file,
a table cell), and nothing typed is ever lost. Return moves to the next line's field; ⌥Return breaks the
line inside the field; Split Line at Caret takes a chord of its own. That last part changes
`affordances.reader.line-edit-is-commands`, which lists Return as Split Line at Caret, and agrees with
`source.lineeditor.on-the-image` ("Return commits and moves to the next line"): the two lines disagree
today and this question settles which stands.

**Q28. One place to correct a line: the row, or the sheet?** Q18's pick makes Correct This Line… the
one correction sheet, reached from the Reader, the outline, the menu bar and the Inspector. Decision 8 of
`reader-view.md`'s readings proposal (2026-12-10, awaiting the owner) recommends removing that sheet in
favour of the row's field. Both cannot be built. Options: (a) the row in the Reader is the one editor;
Correct This Line… selects that row's field (opening a Reader pane on the page if none shows it), and
the sheet and its route are deleted; the row shows the line's picture at the pane's width; (b) the sheet
is the one editor, moved onto the audited action so that it gains ⌘Z, and the row's field becomes
read-only text that opens it. *Pick:* (a): a correction is made where the line is read, twenty lines are
corrected without twenty sheets, and the sheet is the only editor with no Undo. Q18's pick for the
Inspector (it offers the action and holds no editor) stands either way.

## Intent

Fichero is a complex tool for people who use it all day. It favours DENSITY with visible affordances
over a clean look that hides what can be done. Ten rules hold everything below.

1. **Every action has an entry point a person can find.** The menu bar is complete and logical: it
   holds every command. The context menu of a thing holds that thing's commands. A frequent command has
   a keyboard shortcut. A rare one may also sit in a palette, never only there.
2. **What can be clicked looks like it.** What is inert looks inert. What cannot be used right now
   still looks like a control, dimmed, and says why: disabled is not the same as inert, and not the
   same as hidden.
3. **Every state has a label.** A control that steps through states names each one, the first
   included, and comes back to where it started.
4. **Dense, with visible affordances.** Small labelled icons for what is changed often (direction,
   orientation, hand and script, language; show and hide of regions, lines, words and the other segment
   kinds) beat a menu three levels down.
5. **A failed or refused action shows an alert** (settled 2026-11-28). On the window, naming what
   failed and why, with a fix button where one exists ("Grant Access…", "Show in Finder"). Never
   silent; never only a strip, a log or a status line.
6. **The Reader, the segment outline and the canvas share one density idiom** (settled 2026-11-28):
   the same toggle group, the same value buttons, the same place in the bar.
7. **One home per control in a pane.** No control is shown twice in one pane. The segment outline has
   no move buttons (settled 2026-11-28, #7111): drag, the keyboard and the menus.
8. **A tool bar shows only when its content is shown** (settled 2026-11-28). The Markup toolbar appears
   when Source shows a page; in Source's folder views it is removed, not disabled, and Markup stays in
   the menu bar, disabled, with its reason.
9. **Empty space is the container** (settled 2026-11-28, the Finder convention). A right-click on empty
   space in a list or a canvas shows the menu of what is being shown: the folder, the page, the library.
10. **The path is a place to act** (settled 2026-11-28). Each component of a pane head's breadcrumb
    shows its icon and its name, navigates on a click, and on a right-click shows that container's
    menu, the same menu as empty space in a view of it.

## Old work read (2026-11-28; the notes are in git history, `git show <sha>^:<path>`)

`agent-work/` was removed on 2026-11-28. Each note is cited as path@sha, the sha being the commit that
deleted it. What still matters from each:

- `agent-work/status/2026-08-02-drop-path-table.md@aba41bfb0c` — a drop's meaning was inferred by the
  destination from the types it saw; eight drop paths; the Finder grammar on the sidebar (plain move,
  ⌥ copy, ⌘⌥ alias). Left open: no test proves a drop delivers anything.
- `agent-work/status/2026-08-03-drag-payload-and-modifier-inventory.md@aba41bfb0c` — eight drag sources,
  seven targets, one modifier grammar (`sidebarDropOperation`). Left open: a failed drop on a folder
  cell is only logged (now an alert, `LibraryView+CellDrop.swift:346`); no drop at a sidebar insertion
  offset from the library.
- `agent-work/status/2026-08-03-external-drop-surface-table.md@aba41bfb0c` — five external-drop
  surfaces, all through `ExternalFileDropLoader`. Left open: a dropped web link is reported, not
  fetched; delivery is untested for a real Finder drop.
- `agent-work/superpowers/specs/2026-07-13-drag-drop-engine-audit.md@836cfbfcbc` — which drops the
  engine can already serve (entity onto entity, item onto folder). Left open: entity onto a page or
  region, a per-entity file for a drag to the Desktop, what a citation drop means.
- `agent-work/status/2026-08-03-workflow-menu-vs-engine-audit.md@e134485743` — dead controls in the Run
  Workflow menu (a model submenu that changed nothing on 14 of 39 presets). The lesson kept here: a
  control that cannot act is removed or disabled with a reason (`affordances.look.disabled-says-why`).
- `agent-work/reviews/2026-08-09-sidebar-toolbars-review.md@6328192648` — the drop highlight that
  sticks (#4568); a rename that fails silently on an empty or over-long name
  (`affordances.failure.alert-names-what-and-why`); recorded as healthy: ⌥-click expands a subtree
  (a hidden gesture, `affordances.gestures.have-a-visible-twin`).
- `agent-work/superpowers/specs/2026-07-24-context-menu-run-workflow-targets-design.md@7bb7f4de76` and
  `agent-work/plans/2026-07-24-context-menu-run-workflow-targets.md@b6e91e7476` — the clicked-target
  rule (a click inside the selection acts on the selection; outside it, on that row), now
  `workflows.bar.context-menu-runs-the-clicked-target` in `ui/workflows.md`. Kept:
  `affordances.context.empty-space-is-the-container` is its third case (a click on no row).
- `agent-work/design/preview-toolbars-and-regions.md@772a64cbb2` — the owner's rulings of 2026-08-29:
  two floating mini-toolbars, no "…" overflow for zoom or annotation tools, the Annotate and Edit tools
  slide out under the pane head, the region show/hide toggle sits by the breadcrumb, the bottom bar
  goes quiet. The density rule here builds on it: visible tools, no overflow.
- `agent-work/handoff/handoff-2309-toolbar.md@56e03f75b2` — the window toolbar's zones; mostly
  superseded by `panes-workspaces.md`.
- `agent-work/status/2026-08-03-inspector-list-inventory.md@aba41bfb0c` — 2 of 11 inspector lists used
  the shared drag payload; ⇧-arrow, ⌘A, Return and Escape were built nowhere; the bibliography's
  actions were context-menu only.
- `agent-work/reviews/2026-08-09-preview-reader-inspector-review.md@6328192648` — ⌘⌫ went to the
  sidebar with the focus in the library grid: destructive commands route by focus and disable
  themselves (`affordances.commands.menu-bar-follows-the-focus`).

Specs read (at `176e8c0d40`), and what this file takes from each without restating it:

- `menus-and-commands.md@176e8c0d40` — the bar is `Fichero · File · Edit · View · Go · Page · Project ·
  Window · Help` (RULED 2026-10-10: Project is one menu; every context-menu verb is also in the menu
  bar through one shared component); the Review of 2026-11-08: one command table
  (`menus.one-command-table`), context menus mirror it (`menus.context-menus-mirror-the-table`), the
  chord audit accepted in full (`menus.chords-are-standard-mac`), one home per tool
  (`menus.toolbars-one-home-per-tool`), asks are alerts (`menus.asks-are-alerts-not-strips`). The code
  comments `menu-label-drops-frame-modifiers` (`App/Menus/WorkspacesMenuBody.swift:36`,
  `Views/Shell/Toolbar/WorkflowBar+ChainRail.swift:182`) record that AppKit re-hosts a Menu's label and
  drops SwiftUI frame modifiers on its images: a value button of this spec that is a Menu sizes its
  glyph by symbol configuration, never by `.frame`.
- `panes-workspaces.md@176e8c0d40` — `panes.chrome.one-pane-menu`,
  `panes.chrome.breadcrumb-only-when-pinned`, `panes.chrome.breadcrumb-opens-like-the-sidebar`,
  `panes.chrome.bar-buttons-hover-bezel`, `panes.chrome.one-filter-pattern`,
  `panes.bar.one-filter-and-options-component`, `panes.toolbar.breadcrumb-is-a-real-path`.
- `segment-editor.md@176e8c0d40` and `../source/segment-editor-crud.md@176e8c0d40` — the key map;
  `segment-editor.list-drag-reorder`, `segment-editor.layers`;
  `source.editor.order-list-moves-with-command-arrows`, `source.editor.order-list-indents-with-tab`,
  `source.editor.order-list-drag-reorders-and-reparents`, `source.editor.order-list-edits-like-finder`,
  `source.editor.order-list-context-menu-and-menu-commands`,
  `source.editor.segment-verbs-are-the-same-everywhere`,
  `source.editor.segment-row-shows-its-facts-as-icons`, `source.editor.rotate-a-segment-as-one-action`.
- `reader-view.md@176e8c0d40` — `reader.content.options-in-the-bottom-bar`, `reader.order.switchable`,
  `reader.lines.follow-direction`; `layers-on-the-source.md@176e8c0d40` —
  `layers.toggle.one-menu-per-surface`, `layers.toggle.remembered-per-pane`.
- `sidebar-crud.md@176e8c0d40` — `sidebar.top-section.empty-area-menu`, `rename.rejects-empty`,
  `move.cross-library-rejected-not-silently-dropped`, `sidebar.drop-on-content-pane-silent`.
- `library-view-modes.md@176e8c0d40` — `library.canvas.context-menus`,
  `library.chrome.every-mode-menu-matches-the-menu-bar`, `library.drag.move-from-and-to-every-mode`;
  `canvas-organize.md@176e8c0d40` — `canvas-organize.toolbar`.
- `../safety/undo-trash-rollback.md` — `undo.refusal`.

Three places where the older text and the rulings of 2026-11-28 pull apart; none is reworded here,
each is a question above or a note on the new line:

1. The outline's move keys (Q3): `segment-editor.md`'s key map, the command table's ⌘↑ and
   `source.editor.order-list-moves-with-command-arrows`.
2. "A Segment menu" in `segment-editor.md`'s key map against `menus.edit.segments-submenu` (Q4).
3. `sidebar.drop-on-content-pane-silent` asks for a silent no-op on one refused drop; rule 5 says a
   refused action shows an alert. Read together: a drop the app does not OFFER (no highlight, the
   system's "no" cursor) is not an action and stays silent; a drop that was offered (highlighted) and
   then fails or is refused is an alert (`affordances.failure.offered-drop-that-fails-alerts`).

Three more, from the reading of 2026-12-03 ("Source and the editors, control by control"); none is
reworded here:

4. The owner's rule of 2026-12-01 (the Inspector offers actions and never edits shapes or text) against
   `source.editor.double-click-a-line-edits-it-in-the-inspector` (2026-11-11) and
   `source.editor.inspector-form-edits-the-selection-at-once` (Q18).
5. "Dimmed with a reason" against a context menu that lists only what applies (Q5,
   `source.editor.segment-verbs-are-the-same-everywhere`): a verb absent from a context menu is not
   counted as a failure in the tables; the same verb dimmed with no reason in the menu bar or a bar is.
6. The comment at `Views/Shell/PaneHead/PreviewMarkupToolsRow.swift:226` says ⌘J was ruled for Join on
   2026-09-28; the menu binds ⌥⌘J (`App/Menus/FocusedCommands/SegmentMenuCommands.swift:126`), which is
   what `source.editor.segments-submenu-in-edit` records. The tooltip is wrong either way; which chord is
   `menus-and-commands.md`'s to say.

## Audit (read on disk 2026-11-28, at `176e8c0d40`)

Paths are under `fichero/fichero/` unless they start with another top-level folder. A cell says where
the verb is reachable; "—" is absent. **GAP** marks a cell the rules above require.

### The command matrix

Surfaces: **MB** menu bar · **CM** context menu · **KS** keyboard shortcut · **DD** drag and drop ·
**IN** Inspector · **BAR** toolbar or bottom bar · **MCP** · **CLI**. The MCP server and the CLI are
generated from the engine's contract (`fichero-server/tests/contracts/openapi.json`: 1,018 operations,
1,011 with an MCP tool, 1,012 with a CLI command), so a verb the engine has is on both; the MCP and
CLI columns below say "yes" for that and name the verb's own gap otherwise. One caveat holds for every
row: the MCP server registers by default only the tool sets named in `DEFAULT_TOOLSETS`
(`fichero-mcp/src/fichero_mcp/server.py:54`); library, project, note, workflow, entity, statement,
reading-order writes and export need `--toolsets`.

File abbreviations: `FMC` `App/Menus/FileMenuCommands.swift` · `PPM`
`App/Menus/PageAndProjectMenuCommands.swift` · `REC` `App/Menus/ReaderExportCommands.swift` · `IV`,
`OV`, `PV`, `PrV` `App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+{ItemVerbs,OpenVerbs,ProjectVerbs,ProposalVerbs}.swift`
· `SA` `App/Menus/FocusedCommands/FocusedCommandButtons+SidebarActions.swift` · `Rot`
`App/Menus/FocusedCommands/RotateImageCommands.swift` · `LCM`, `BAB`
`Views/Library/LibraryView+{ContextMenu,BottomActionBar}.swift` · `SRP`, `SCM`
`Views/Sidebar/ItemRow/{SidebarItemRow+Presentation,SidebarItemContextMenu}.swift` · `LHR`
`Views/Sidebar/Sections/LibraryHeaderRow.swift` · `NLV` `Views/Library/Notes/NoteListView.swift` ·
`PH` `Views/Shell/PaneHead/PaneHead.swift`.

**Library and project** (one object: the code says Library, the person reads Project). 5 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | File › Set Up New Project… `FMC:49` | — | — | — | — | — | yes |
| open | File › Open…, Open Recent ▸, Connect… `FMC:58-75` | — | ⌘O | — | — | — | yes |
| switch | **GAP** no list of open projects | crumb roots `PH:245` | — | — | — | sidebar head `LHR:178` | yes |
| rename | File › Rename Project… `PV:152` | `LHR:111` | — | — | — | — | yes |
| close | File › Close Project `FMC:124` | `LHR:142` | ⌃⌘W | — | — | — | yes |
| delete | File › Delete Project… `PV:158` | `LHR:148` | — | — | — | — | yes |
| duplicate | File › Save Project As… `FMC:211` | **GAP** | ⇧⌘S | — | — | — | no engine verb (CLI `library clone`) |
| move | — (the Finder's) | — | — | — | — | — | — |
| export | File › Export ▸ `FMC:231-243` | **GAP** | — | — | kept exports | — | yes |
| reveal | File › Show in Finder `PV:156` | `LHR:126` | — | — | — | — | — |
| share | File › Share Project… `PV:154` | `LHR:120` | — | — | yes | — | yes |
| set up, start | Project › Set Up…, Start `PPM:45-46` | **GAP** | ⇧⌘⏎ | — | Set Up… | — | yes |
| import into | File › Import ▸ `FMC:202` | `LHR:133` | ⌘I | file drop `LHR:173` | — | — | yes |

**Folder, smart folder.** 8 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | File › New Folder `SA:17` | rows `SRP:29`, `LCM:70`; **GAP** Items empty space (`LCM:121-128` has Import only) | ⇧⌘N | — | — | "+" `BAB:177` | yes |
| open | File › Open, in New Tab / Window | `LCM:237`, `SRP:14` | Return, ⌥⌘O | — | — | — | yes |
| rename | Edit › Rename `FicheroApp.swift:506` | `LCM:245`, `SCM:40` | Return (sidebar) | — | — | — | yes |
| delete | Edit › Delete `FicheroApp.swift:508` | `LCM:167`, `SCM:53` | ⌘⌫ | onto Trash | — | trash | yes |
| duplicate | File › Duplicate `OV:163`; **GAP** disabled with the sidebar focused (`IV:273-285`) | `LCM:153`, `SCM:44` | — | ⌥-drag | — | — | yes |
| move | **GAP** no Move To… | **GAP** (`SRP:317-334` is compact-only) | — | sidebar, Items, canvas | — | — | yes |
| export | — (refused in words, `IV:171`) | — | — | — | — | — | — |
| import into | File › Import ▸ | Items row `LCM:99`; **GAP** sidebar row | ⌘I | file drop | — | `BAB:178` | yes |
| run recipe | Project › Reading ▸ `PPM:76` | `LCM:283`, `SRP:94` | — | — | — | — | yes |
| share | **GAP** | sidebar row `SRP:44`; **GAP** Items row | — | — | — | — | yes |
| reveal | File › Show Original in Finder `OV:167` | `LCM:255`, `SRP:70` | — | — | — | — | — |
| smart: create | **GAP** Save Search is in the search field only (`Views/Library/Search/SearchFieldOptionsMenu.swift:94`) | — | — | — | — | search field | yes |
| smart: edit the query | **GAP** no verb found | — | — | — | — | — | yes (`folders` routes) |

**Item, document.** 10 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| import | File › Import ▸ `SA:37` | `LCM:99,127` | ⌘I ⌥⌘I ⇧⌘I | file drop | — | "+" | yes |
| open, Quick Look | File › Open, Quick Look `OV:161,169` | `LCM:237,250`; **GAP** Quick Look on a sidebar row | Return, Space | — | — | — | yes |
| rename | Edit › Rename | `LCM:245`, `SCM:40` | Return (sidebar only) | — | — | — | yes |
| delete, put back | Edit › Delete, Put Back, Empty Trash | `LCM:167`, `SCM:53`, Trash rows | ⌘⌫ | onto Trash | — | trash | yes |
| duplicate, alias | File › Duplicate, Make Alias `OV:163-165` | `LCM:153-154`, `SCM:44-48` | **GAP** no ⌘D (`OV:152`) | ⌥-drag, ⌘⌥-drag | — | — | yes |
| move | **GAP** | **GAP** | — | sidebar, Items, canvas, across projects | — | — | yes |
| reorder | **GAP** | **GAP** | — | sidebar rows only | — | — | yes |
| copy, paste | **GAP** the verb does not exist (no `onCopyCommand` / `onPasteCommand` under `Views/Library`, `Views/Sidebar`) | **GAP** | — | — | — | — | — |
| export | File › Export a Copy…, Export ▸ `FMC:218`, `REC:86-100` | `LCM:158`, `SRP:112` | — | drag out | — | — | yes |
| group, ungroup | Edit › Group, Ungroup `FicheroApp.swift:520` | `LCM:309,313`; **GAP** sidebar row | — | — | — | — | yes |
| run a step | **GAP** (the folder form only, `PPM:75-77`) | `LCM:288`, `SRP:98` | — | — | — | — | yes |
| run workflow | Project › Workflows ▸ `PPM:127-129` | `LCM:340`, `SRP:132` | — | — | — | — | yes |
| get info | View › Inspector | **GAP** no Get Info on any row | ⌃⌘I | — | — | — | yes |
| set type, language, date | **GAP** Inspector only | **GAP** | — | — | yes | — | yes |
| transfer: upload an object | — | — | — | — | — | — | no tool, no command (raw bytes, by design) |

**Page.** 6 gaps. A page row is a document, so open, rename, delete, duplicate and export are the
item's.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| open, pop out | File › Open | Preview `Views/Preview/PDFViewer/PDFPageWithToolbar.swift:404`; Reader head `Views/Reader/Page/ReadingPaneView.swift:516` | — | — | — | — | yes |
| rotate (images) | Page › Rotate Left / Right `Rot:29-33` | **GAP** on a row, a card, the Preview | ⌘L ⌘R (to change, the chord audit) | — | yes | image editor | yes |
| rotate a PDF page | **GAP** the verb does not exist (`Rot:5-7`) | — | — | — | — | — | — |
| reorder | **GAP** | **GAP** | — | sidebar rows only | — | — | yes |
| split, move a page | Edit › Proposed Document ▸ (proposals only) `PrV:54` | proposed rows | — | — | — | — | yes |
| export | File › Export ▸ Export Page As ▸ `REC:86-122` | Reader head; **GAP** the Preview's menu | — | drag out | — | — | yes |
| import a page's layout | File › Export ▸ "Import Page From..." `REC:128` (**GAP**: an import inside Export) | Reader head | — | — | — | — | yes |

**Tag.** 5 gaps. There is no tag object: the engine has no tag route, and a tag is a field on a note,
an annotation, a reference and an action. The app tags only "the next highlight"
(`Views/Shell/Toolbar/AnnotationBar.swift:58-60`) and shows tag chips
(`Views/Inspector/Notes/NoteDetailView.swift:110`).

| Verb | App | MCP · CLI |
|---|---|---|
| assign to an existing note or annotation | **GAP** (`Services/AnnotationService+Update.swift:6` takes tags; no control calls it) | through `notes_patch` |
| unassign | **GAP** | through `notes_patch` |
| rename, delete, recolour a tag | **GAP** no verb anywhere | — |
| tag a document or a folder | **GAP** no verb anywhere (`DocumentUpdate` has no tags) | — |
| any tag verb in the menu bar or a context menu | **GAP** | — |

**Note.** 7 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create on a document, page, folder | **GAP** | **GAP** no Add Note on a row | — | — | field, `Views/Inspector/Notes/DocumentNotesTab.swift:45` | — | yes |
| create a free note | **GAP** (`Models/NoteStore.swift:172` `createFree` has no caller under `Views`) | — | — | — | — | — | yes |
| open | **GAP** | Open in Window `NLV:30` | — | — | yes | yes | yes |
| update | — | — | — | — | the editor | — | yes |
| delete | **GAP** Edit › Delete does not reach a focused note list (`IV:316-331`) | `NLV:35` | ⌫ | — | yes | yes | yes |
| re-attach, move | **GAP** (the engine links and unlinks) | — | — | — | — | — | yes |
| duplicate | **GAP** | — | — | — | — | — | — |
| export | **GAP** | — | — | drag out as text | — | — | — |

More abbreviations: `ROL` `Views/Components/ReadingOrderList.swift` · `ROM`
`Views/Components/ReadingOrder/ReadingOrderList+Moving.swift` · `ROP`
`Views/Components/ReadingOrderPicker.swift` · `SMC` `App/Menus/FocusedCommands/SegmentMenuCommands.swift`
· `LV` `App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+LineVerbs.swift` · `SVM`, `SAM`
`Views/Components/{SegmentVerbMenu,SegmentAttributeMenu}.swift` · `ZR`
`Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Regions.swift` · `TBS`
`Views/Shell/PaneHead/PreviewMarkupToolsRow+Shapes.swift` · `IMS`
`Views/Inspector/Source/Sections/InspectorMakingSection.swift` · `WLV`
`Views/Workflow/Library/WorkflowListView+Views.swift` · `WT` `Views/Workflow/WorkflowToolbar.swift` ·
`APT` `Views/Activity/Pane/ActivityPaneView+Table.swift` · `FA`
`App/Menus/FocusedCommands/FocusedCommandButtons+Activity.swift` · `MPV`
`Views/ModelsWindow/ModelsPaneView.swift` · `EM`
`Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Menus.swift` · `ETV`, `CTV`
`Views/Library/ViewModes/Table/{EntitiesTableView,ClaimsTableView}.swift`.

**Region.** 10 gaps. The segment verbs' menu-bar home is Edit › Segments ▸ (`FicheroApp.swift:523`,
`SMC:181-188`); there is no top-level Segment menu.

| Verb | MB (Edit › Segments ▸) | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | Make Region from Lines `SMC:119`, Convert to Region `SMC:117`; **GAP** no Add Region | Preview `ZR:219,229` | ⌘G, ⌥⌘R | — | — | tools `TBS:10-12` | yes |
| reveal | Show in Preview `LV:106` | outline `ROL:208` | double-click | — | — | — | yes |
| rename | **GAP** | **GAP** | Return renames a line only (`Models/OrderRename.swift:10`) | — | — | — | yes (`segments_update`) |
| delete | Delete Segment `SMC:85`, Edit › Delete | Preview `ZR:280`, outline `ROL:211` | ⌫, ⌘⌫ | — | trash | — | yes |
| duplicate | **GAP** the verb does not exist | — | — | — | — | — | — |
| move in the order | Move ▸ `LV:117-127` | **GAP** not in the row's menu (`ROL:205-213`) | ⌥⌘↑↓⇞⇟ (list focused) | row drag `ROM:66-84` | Order list | four buttons under the list `ROL:336-348` (to go, #7111) | yes |
| into, out of a region | **GAP** no Indent / Outdent / Move Into | Move Into ▸, Lift Out `SVM:26-37`; **GAP** the Preview's menu | Tab, ⇧Tab `ROL:112` | drop on a region `ROM:55-62` | — | — | yes |
| join | Join `SMC:87` | `ZR:245`, `SVM:39` | ⌥⌘J | — | — | — | yes |
| split | Ungroup Region only `SMC:122` | `ZR:279`, `SVM:63` | — | — | — | — | yes |
| kind, type | Change Kind, Kind ▸ `SMC:110,140` | `ZR:256`, `SVM:53` | ⌃⌥1–9 | — | form | — | yes |
| direction | Direction ▸ `SAM:42` | same mounts | — | — | — | — | yes |
| orientation | **GAP** no verb (`Models/SegmentEdit.swift:78-88` has no such attribute; #7108) | **GAP** | — | — | — | — | yes (the anchor's `rotation`) |
| hand | Hand ▸ `SMC:133` | `SVM:49`; **GAP** the Preview's menu | — | — | Hands section | — | yes |
| script, language | **GAP** Language… and Script… need `askForCode`, which no mount passes (`SAM:49-53`; `SMC:140`, `SVM:53`, `ZR:256`) | **GAP** | — | — | — | — | yes |
| show, hide | **GAP** no per-kind verb; the What-to-show menu only | — | — | — | — | — | — |

**Line and word.** 6 gaps. Delete, move and re-parent are the region's rows.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | Add Line / Word `SMC:108`, Cut Words, Cut Characters `SMC:126-129` | Preview `ZR:261`; **GAP** Cut Words, Cut Characters, Join Broken Words in no context menu | ⇧⌘W, ⌥⇧⌘L | — | yes | New Line, Line Brush | yes |
| edit the text | Correct This Line… `LV:77` | outline `ROL:207`, Reader lines; **GAP** the Preview's menu | Return | — | reading editor | — | yes |
| edit a word's text | **GAP** refused ("Only a line can be corrected", `LV:57`) | — | — | — | — | — | — |
| join | Join, Join Lines in the Same Row, Join Broken Words `SMC:87-131` | `SVM:39-42`, `ZR:276-278` | ⌥⌘J, ⌥⇧⌘J | — | — | — | yes |
| split | Split Line at Point `SMC:99` | **GAP** in no context menu | ⇧⌘K, K | — | — | Knife | yes |
| duplicate | **GAP** the verb does not exist | — | — | — | — | — | — |

**Segment version (a pass, a layout order, a named order).** 8 gaps.

| Verb | MB | CM | KS | DD | IN | BAR (the list's head) | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | Create Named Order `LV:134` | — | — | — | — | New Order…, New Flow… `ROP:50-51` | yes |
| switch | **GAP** | **GAP** | — | — | — | the picker `ROP:43-48` | yes |
| make working | **GAP** | **GAP** | — | — | Make Working `IMS:43` | — | yes |
| compare | **GAP** nothing found | — | — | — | — | — | yes (list versions) |
| restore | — (Undo) | — | ⌘Z | — | per segment | — | yes |
| rename | **GAP** no verb | — | — | — | — | — | — (no engine verb) |
| delete a pass's order | **GAP** | **GAP** | — | — | Delete Pass `IMS:56` | Delete This Order… `ROP:53-56` | yes |
| delete a named order or a flow | **GAP** no verb (no `reading_order.delete` call in the app) | — | — | — | — | — | — (no engine verb) |
| export | **GAP** | — | — | — | Export ▸ `IMS:92-109` | — | yes |

**Workflow and recipe.** 8 gaps. The Recipes window is not built (`recipes-window.md` is a draft), so
a recipe is not yet an object with verbs.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | Project › Workflows ▸ New Workflow | — | ⌃⇧⌘N | — | — | `WLV:176` | yes |
| open, edit | **GAP** no Edit Workflow | `WLV:195-199` | click | — | — | — | yes |
| rename | Edit › Rename (sidebar rows) | `WLV:201-206` | Return | — | — | — | yes |
| delete | Edit › Delete | `WLV:224-228` | ⌫ | — | — | trash | yes |
| duplicate | **GAP** (File › Duplicate targets documents only, `LCM:505`) | `WLV:189,208`, `SRP:197` | — | — | — | `WT:51` | yes |
| move, reorder | **GAP** no verb in the app (sorted by name, `WLV:48`) | — | — | sidebar rows of one kind | — | — | yes |
| export | **GAP** | `WLV:214-219` | — | — | — | `WT:105,183` | yes |
| import | **GAP** | **GAP** | — | — | — | `Views/Workflow/Library/WorkflowLibraryView.swift:178-186` | yes |
| run | Project › Workflows ▸, Start, Run the Recipe on This Folder… | **GAP** no Run on a workflow's own row (`WLV:187-230`) | ⇧⌘R, ⇧⌘⏎ | — | — | `WT:161-172` | yes |
| a recipe: list, rename, duplicate, delete, share | **GAP** no surface | — | — | — | — | — | assemble and check only |

**Run.** 6 gaps in the app, 2 in MCP (following a run live:
`GET /api/workflow-execution/stream/{thread_id}` and `GET /api/activity/stream` have no MCP tool; the
CLI has `workflow stream` and `activity-stream`).

| Verb | MB (Project › Activity ▸) | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| open, show details | **GAP** | **GAP** (`APT:268-275`) | double-click | — | Open the Page | — | yes |
| stop | `FA:76-85` | `APT:268-275` | **GAP** none ("No chords", `FA:107`) | — | — | Stop All | yes |
| pause, continue, retry, archive | `FA:144-150` | `APT:268-275` | — | — | — | row button | yes |
| delete | `FA:144`, Edit › Delete | `APT:268` | ⌫, ⌘⌫ | — | — | — | yes |
| reveal the output | **GAP** | **GAP** | — | — | `Views/Activity/Detail/ActivityDetailsSections.swift:195-196` | — | yes |
| show the log, the trace | **GAP** | **GAP** | — | — | Copy Log, Show the Trace | — | yes |
| export the log | **GAP** Copy only | — | — | — | — | — | yes (the log route) |
| run again (a finished run) | **GAP** no verb (#6437) | — | — | — | — | — | yes (retry) |
| follow live | — | — | — | — | — | — | **GAP** MCP · CLI yes |

**Model.** 7 gaps.

| Verb | MB | CM | KS | DD | IN | In the pane | MCP · CLI |
|---|---|---|---|---|---|---|---|
| open the Models window | **GAP** no menu command (the opener is in Settings, `Views/Settings/AI/AISettingsView+Tabs.swift:275`) | — | — | — | — | — | — |
| add, download | **GAP** | **GAP** no context menu under `Views/ModelsWindow/` | — | **GAP** no drop of a model file | — | `MPV:53-58`, row button | yes |
| delete | **GAP** | **GAP** | **GAP** no ⌫ | — | — | row button `MPV:187-188` | yes |
| cancel a download | **GAP** not found | — | — | — | — | — | — (no engine verb found) |
| set as default | **GAP** no row verb | — | — | — | — | Use for This Step | yes |
| train | Project › Train a Model… | Models node `Views/Sidebar/Sections/SidebarModelsNode.swift:32-37` | — | — | Make Available | — | yes |
| reveal, export | **GAP** no verb | — | — | — | — | — | — |

**KG entity.** 6 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | **GAP** | **GAP** | — | — | — | New Entity `BAB:136` | yes |
| open | **GAP** | `EM:77` | select | — | — | — | yes |
| rename | **GAP** | `EM:78`, `ETV:256` | — | — | — | — | yes |
| delete | **GAP** | `EM:270`, `ETV:243` | **GAP** no ⌫ in the Entities table | — | — | trash | yes |
| merge, split | **GAP** | `EM:144`, `ETV:238,278` | — | entity onto entity | — | — | yes |
| accept, reject | **GAP** | `EM:118-136` "Approve"; `ETV:221-229` "Bless (verified)" (**GAP**: two words for one verb) | **GAP** | — | — | — | yes |
| export | **GAP** no verb in the app | — | — | — | — | — | yes |

**KG statement.** 6 gaps.

| Verb | MB | CM | KS | DD | IN | BAR | MCP · CLI |
|---|---|---|---|---|---|---|---|
| create | **GAP** | — | — | — | — | New Claim `BAB:137` | yes |
| open the source | **GAP** | `CTV:179`, `Views/Inspector/Knowledge/EntityKindRow+ClaimBlock.swift:403` | select | — | — | — | yes |
| edit | **GAP** | `CTV:186` | — | — | Change Date… | — | yes |
| accept, reject | **GAP** | `Views/Inspector/Knowledge/EntityKindRow+Actions.swift:120-136`; **GAP** the Claims table's menu (`CTV:171-198`) | — | — | Not True only (**GAP**: no Accept, `Views/Inspector/Source/Sections/InspectorStatementsSection.swift:131-141`) | — | yes |
| delete | **GAP** | `CTV:190-197` | **GAP** no ⌫ | — | — | — | yes |
| merge | **GAP** | `EntityKindRow+Actions.swift:94` | — | — | — | — | yes |
| cite, copy a citation | **GAP** no verb | — | — | — | — | — | — |

**Gap count by object type** (app surfaces; the MCP and CLI gaps are the three named above):

| Library / project | Folder | Item | Page | Region | Line / word | Segment version | Tag | Note | Workflow / recipe | Run | Model | KG entity | KG statement | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 8 | 10 | 6 | 10 | 6 | 8 | 5 | 7 | 8 | 6 | 7 | 6 | 6 | 98 |

Verbs that are in a context menu and not in the menu bar (each breaks the ruling of 2026-10-10 that
every context-menu verb is also in the menu bar): folder Share… `SRP:44`; Run Step ▸ on items
`LCM:288`, `SRP:98`; Import Files Here… on a clicked folder `LCM:99`; Duplicate of a saved search, a
workflow, a conversation `SRP:195-209`; a note's Open in Window and Delete `NLV:30,35`; Move Into ▸ and
Lift Out `SVM:26-37`; a workflow's Edit, Duplicate, Export `WLV:189-219`; every entity verb (`EM`,
`ETV`) and every statement verb (`CTV`, `EntityKindRow+Actions.swift`); a remote host's Disconnect
`Views/Sidebar/Sections/SidebarView+ViewComponents.swift:103`; a paired machine's Forget
`Views/Sidebar/Sharing/HostGoneRowView.swift:17`.

### Controls that act and do not look clickable

No shared affordance style exists. The app's one custom `ButtonStyle` is the private
`SidebarPairButtonStyle` (`Views/Shell/ContentView/ContentView+SidebarButtons.swift:64`), whose comment
says the default borderless style has no hover at all. `.paneBarButtonStyle()` is the nearest shared
modifier; `.readerIconTarget()` (`Views/Reader/ReaderToolbar.swift:5`) and `.inspectorListRowTarget()`
set a hit area and draw nothing. There are 231 `.buttonStyle(.plain)` uses in 123 files and 135
`.borderless`; `onHover` appears in 13 files. By a scan of the 231: about 139 carry a visual cue (a
tint, a chevron, a background), 5 a hover state, about 67 a tooltip and nothing else, about 25 nothing.
`scripts/check_accessibility.py` asks an icon-only button for an accessibility label and
`scripts/check_tooltips.py` asks an icon-only button inside a `.toolbar` or a `*Toolbar.swift` for a
tooltip; neither looks at a pane head, a pill, a popover, an inspector row, a hover state or a toggle's
states. Paths in the lists below are under `fichero/fichero/Views/`.

Status text, captions and prose that act:

- `Library/HiddenPagesLine.swift:66-73`, `Library/BlankProposalsLine.swift:45-52`,
  `Library/ShowThroughOnlyLine.swift:48-55` — a secondary-coloured count line ("N hidden pages") that
  opens a list; no chevron, no tooltip.
- `Sidebar/Trash/SidebarTrashNode.swift:57-62` — the caption "N more in the Trash" opens the Trash
  pane on a tap gesture.
- `Shell/Toolbar/ActivityStatusToolbarItem.swift:88-101` — a spinner and a count that open the Activity
  popover.
- `Activity/ActivityPopoverRunView.swift:112-123` — an error line that opens the details; its tooltip
  is the error text.
- `Activity/Detail/ActivityPageGridView.swift:17-21` — 10 pt status dots that open a page.
- `Shell/Toolbar/WorkflowBar+ChainRail.swift:202-207` — a model's name as plain text that opens the
  model picker; no chevron, no tooltip. `:251-256` — a chain chip that opens on a tap.
- `Inspector/Knowledge/EntityDigestView.swift:335-345` — an entity's name as a bold heading that runs a
  search (`Library/ViewModes/Graph/Ontology/Entity/EntityDetailView.swift:243-249` does the same job
  with the accent colour and an underline).
- `Inspector/Knowledge/EntityKindRow+ClaimBlock.swift:343-366`,
  `Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCardView+Navigation.swift:140-149`,
  `Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCard+Details.swift:284-294` — an excerpt or a
  quotation that opens its source.
- `Inspector/Source/Info/DocumentInspectorInfoTab+Bibliography.swift:120-131` — "Copy all BibTeX" as a
  secondary caption.
- `Chat/Inspector/ChatInspector+Header.swift:13-18,39-44` — "Select All" and "Clear" as bare caption
  text.
- `Segments/SegmentsGatheredList.swift:30-37` — a row's title and detail open the page; tooltip only.
- `Reader/Disagreement/ReaderDisagreementView.swift:182,230` — a word, and a tinted rectangle on the
  image, open the variants popover on a tap gesture; not buttons.
- `Preview/ImageViewer/AnnotationMarkRendering.swift:254,261` — a note's text and glyph on the image
  open the editor; the tooltip is the note, not the action.

Rows and cards with no disclosure cue: `Library/Bookmarks/BookmarksView.swift:43-48`,
`Sidebar/Sharing/PairedMachineRowView.swift:17-34`,
`Inspector/Source/DocumentInspectorContentV2.swift:305`,
`Inspector/Source/Info/DocumentInspectorInfoTab.swift:405`,
`Inspector/Source/DocumentInspectorMetadataTab.swift:54-65`,
`Inspector/Notes/DocumentInterpretationsSection.swift:76-84`,
`Workflow/Library/WorkflowPickerSheet.swift:100-106`, `Preview/EditorView.swift:92-98` (a bare folder
glyph: Reveal in Finder).

Clickable and inert drawn alike: `Inspector/Notes/NoteDetailView.swift:280-286` (the same `linkLabel`
is a button in one branch and inert in the other).

A path component: `Shell/PaneHead/PaneHead.swift:403-417` — a crumb is a plain menu button with its
indicator hidden; a click goes there and a press-and-hold lists its children, said only in a tooltip.

### Unlabelled toggles and cyclers

- `Chat/Research/ResearchTasksPane+Views.swift:181-195` — a task's status glyph cycles pending → in
  progress → completed → pending (`ResearchTasksPane+Actions.swift:77-84`); blocked and cancelled can
  be left by a click and never reached by one; no tooltip says the next state.
- `Models/AnnotationCheckCycle.swift:9-14`, used at
  `Preview/ImageViewer/Regions/RegionInteractionLayer.swift:667` — a check mark cycles none → ✓ → ✓✓ →
  ✓✓✓ → cleared; nothing at the call sites says what the next click does or that the fourth clears.
- `Preview/ImageViewer/PreviewZoomMapCluster.swift:116-130` (loupe `:68`, magnifier bar `:77`) — one
  tooltip for both states; the magnifier bar's glyph is the same on and off, so the tint is the only
  difference.
- `Reader/ReaderToolbar+Controls.swift:209-221` (Magnifier Panel: same glyph, same tooltip, tint only)
  and `:229-243` (the loupe: "Toggle loupe").
- `Reader/ReaderToolbarCluster.swift:43-58` — the cluster's expand and collapse share one glyph.
- `Chat/Research/ResearchTasksPane+Tabs.swift:47-57` — a checklist box with no tooltip and no
  accessibility value.
- `Inspector/Knowledge/EntityKindRow+ClaimBlock.swift:234-240` — a star whose on-state tooltip says the
  state and not what a click does.

Done as the rule asks, to copy: the loupe lock (`Reader/ReaderToolbar+Controls.swift:246-255`), Edit
(`:278-300`), Pin (`:333-340`), the magnifier lock (`Preview/ImageViewer/MagnifierPanel.swift:167-176`).

### Hidden gestures

With no menu item, context-menu item or visible control that does the same:

- `Sidebar/ItemRow/SidebarItemRow.swift:258,288` — ⌥-click on a disclosure chevron expands or collapses
  the whole subtree; no "Expand All" or "Collapse All" exists anywhere in the app.
- `Preview/ImageViewer/ZoomableImagePreviewMac.swift:528-575` — ⌥-arrow grows and ⌃⌥-arrow shrinks the
  selected boxes' edges; plain arrows nudge a selected point.
- `Preview/PDFViewer/PDFPageView+Reshape.swift:147` — ⌥-click removes a shape's point (Delete on a
  pressed point does too); no "Remove Point" item.
- `Preview/ImageViewer/TrackingImageView.swift:171` — ⌥-click parks the loupe; named only in the pill's
  tooltip.
- `Library/ViewModes/Canvas/3D/CanvasSpaceView+Gestures.swift:14,131,145` — ⇧⌥-drag is the marquee and
  ⌥-drag moves a card in depth.
- `Shell/Toolbar/WorkflowBar+ChainRail.swift:251` — a double-click on a finished chain chip opens the
  step; the chip's menu (`:244-246`) has only Choose Model….
- `Workflow/Canvas/WorkflowCanvasView+NodesLayer.swift:55` — a double-click on a node opens its
  editor; a node has no context menu (an edge has one, `+EdgesLayer.swift:45`).
- `Shell/PaneHead/PaneHead.swift:417` — press-and-hold on a crumb lists its children.
- `Inspector/Knowledge/EntityKindRow+ClaimBlock.swift:285-296` — hover opens a statement's provenance;
  no click and no menu does.

Shown only on hover, with a menu twin: the sidebar row's open-in-a-new-tab button
(`Sidebar/ItemRow/SidebarItemRow+Label.swift:168-176`; File › Open in New Tab); an Activity row's Play,
Pause and Stop (`Activity/Pane/ActivityPaneView+Table.swift:239-246`; also shown on the selected row).

Icon-only buttons with no tooltip, outside what `check_tooltips.py` reads:
`Reader/Disagreement/ReaderDisagreementView.swift:270-272`,
`Reader/Page/Immersive/ImmersiveReaderView+Controls.swift:77,92`, `Segments/CorrectThisLine.swift:156,159`
(zoom; ⌘− and ⌘= are shown nowhere), `Preview/ImageViewer/MagnifierPanel.swift:429-438`,
`Library/LibraryView+BottomActionBar.swift:179-187` (a "+" whose meaning changes with the content
kind), `Library/ViewModes/Dataset/Calendar/DatasetCalendarView.swift:91,103`,
`Workflow/Nodes/NodePopover.swift:213-221` (also no accessibility label),
`Workflow/Execution/WorkflowOutputLog+ErrorCell.swift:41-48`, `Settings/Snapshots/SnapshotsView.swift:145-153`.

Hidden where the rule says disabled-with-a-reason: `Preview/EditorView.swift:91` (Reveal in Finder, gone
for a remote engine); `Preview/ImageViewer/PreviewZoomMapCluster.swift:68,77` (the loupe and magnifier
toggles vanish, while the Reader's bar disables the same two with a reason,
`Reader/ReaderToolbar+Controls.swift:219-220,241-242`); `Reader/ReaderToolbar+Controls.swift:329` (Pin);
`Chat/Inspector/ChatInspector+Header.swift:12`. Disabled with no reason:
`Settings/Snapshots/SnapshotsView.swift:143,154`,
`Reader/Page/Immersive/ImmersiveReaderView+Controls.swift:82,97`,
`Library/ViewModes/Dataset/Calendar/DatasetCalendarView.swift:97,109`,
`Preview/ImageViewer/MagnifierPanel.swift:205,223`. `Library/LibraryView+BottomActionBar.swift:170-173`
records hide-or-grey as undecided (#4856); Q5 settles it.

### Drag and drop, pane by pane

The rules and the rulings for drag and drop (the grammar between projects, the Dock sheet, the silent targets) are
`ui/drag-and-drop.md` (#8203); this table stays here as the inventory of what each pane gives and takes.

One grammar for library items: plain is move, ⌥ is copy, ⌘⌥ is alias
(`Sidebar/ItemRow/SidebarDropOperation.swift:74-81`), with the cursor's badge following the key
(`Sidebar/ItemRow/LibraryItemDropDelegate.swift:120-129`). Three payloads: `LibraryItemDrag`
(`Models/Document.swift:10-97`), `SidebarDragID` (`Views/Sidebar/ItemRow/SidebarDragID.swift:25-134`),
`SegmentDrag` (`Models/SegmentMover.swift:81-105`).

| Pane | Drag from | Drop on, and what it does | Not possible today |
|---|---|---|---|
| Sidebar rows | rows (`Sidebar/Sections/SidebarView+UnifiedRows.swift:235`); not the Inbox | containers: move, copy, alias; across projects a transfer; Finder files import; between rows insert and reorder (`Sidebar/ItemRow/SidebarItemRow+Drop.swift:250-258`) | spring-loaded folders; a drop on a saved search |
| Sidebar project head | — | files import, items move to the root (`Sidebar/Sections/SidebarSectionHeader.swift:101-108`) | reordering projects |
| Sidebar Trash | — | items go to the Trash (`Sidebar/Trash/SidebarTrashRow.swift:39-45`) | dragging out of the Trash to put back |
| Items: List, Icons, Columns | rows and tiles (`Library/ViewModes/List/LibraryView+ListView.swift:87`, `Icon/LibraryView+IconMode.swift:211`, `Columns/LibraryView+ColumnsView.swift:191`) | a folder cell: move, copy, alias, or import into it (`Library/ViewModes/LibraryView+CellDrop.swift:88-130`) | reordering by hand |
| Items: Table | the whole row (`Table/LibraryView+TableView.swift:73-99`) | a folder's NAME cell only (`Table/LibraryView+TableColumns.swift:229`) | the whole row as a target; a drop between rows |
| Items: Canvas | no system drag (cards move by the canvas's own gesture) | a card on a container moves in; ⌥ links (`Canvas/Engine/CanvasDropOutcome.swift:50-72`) | a card out to the sidebar, the Finder or a chat; a sidebar or Finder item dropped at a place on the board |
| Items: empty space | — | import or move into the folder shown (`Library/ViewModes/LibraryView+PaneDrop.swift:76-128`) | — |
| Source: page, thumbnails | none | none of its own (the window's file drop imports) | a page thumbnail out; reordering pages; a page into another document; the image out to the Finder |
| Reader | the table export button; selected text | none | an entity or a note onto text |
| Segment editor: the page | no system drag; selected lines onto a region re-parent, ⌘ moves the shapes (`Models/SegmentMover.swift:37-44`) | — | a region out as a crop or as text |
| Segment editor: the outline | each row (`ROM:99`) | a region row: into it; any other row: before it (`ROM:100-104`) | out to the page on empty space; after the last row; a row of another level (refused with no word, `ROM:67-70`); reordering the regions themselves is unverified |
| Inspector: Source, Document | none | none | — |
| Inspector: Artifacts, Annotations; Notes list | rows as items or text | none | reordering notes; a document or text dropped to make a note |
| Inspector: Entities, Citations | entity rows, citations, BibTeX | entity onto entity; a citation onto the pane (`Inspector/Knowledge/Citations/CitationsInspectorPane.swift:99`, no highlight, a silent false at `:104`) | the sidebar's KG rows, the Reader's Knowledge modes and the Graph take and give nothing |
| Chat | none | a document joins the chat's scope (`Chat/ChatView.swift:144`); every other payload is accepted and dropped silently (`Chat/ChatView+Extensions.swift:152-168`) | Finder files |
| Workflow bar | step chips | reorder (`Shell/Toolbar/WorkflowBar+ChainRail.swift:276-281`) | a document onto the bar as the run's input |
| Workflow canvas | tools, actions | a tool makes a node (`Workflow/Canvas/WorkflowCanvasView.swift:177`); a document onto a Files node (`Workflow/Nodes/NodeConfigs/FilesNodeConfig.swift:93`); neither lights up | the recipe list: no reorder, no drag out |
| Activity | none | none | a run's output or log dragged out |
| Models window | none | none | a model file dropped to install it |
| Pane head: the path | crumbs drag their item (`PH:358-360`); the Reader's leaf drags Markdown | **none** (the comment at `PH:43-45` says "droppable"; nothing does it) | a drop on a path component to move into that folder; tab reorder |
| Dock icon | — | `.library` bundles only (`Info.plist:5-19`) | a PDF or an image dropped to import |

### Failures that do not reach an alert

The presenter that matches the rule exists: `FailureAlertPrompt` (`Models/FailureAlertPrompt.swift:6`:
a title, one message of why and what to do, fix buttons, a dismiss) shown by `.failureAlert($prompt)`
(`Views/Shell/Alert/FailureAlert.swift:6,27`). It is mounted for sharing and pairing
(`FicheroApp.swift:408`) and the credit pause only. Four other families present errors:
`ErrorService.shared.reportError` (`fichero/fichero-core/Sources/FicheroCore/EngineClient/ErrorService.swift:33`, shown at
`Views/Shell/ContentView/ContentView.swift:929`; four call sites; its Retry button only clears the
alert); `ExportPresentation.showError` (`App/Menus/ExportPresentation.swift:50`, an `NSAlert`, 13
calls) with `RunRefusalAlert.show`; `CloudRefusalAlert`; and about 25 `.alert(` modifiers each bound
to its own optional string. By a brace-matched scan of the `catch` blocks in functions named for an
action (about 282): about 72 reach an alert, 12 rethrow, 4 are empty, about 69 only log, about 77
write a state that is not an alert, about 48 hand a message to their caller; about 35 action calls are
`try?`.

Where a failure goes instead of an alert: `windowState.segmentNotice`, a strip on the page that
dismisses itself (`Views/Preview/ImageViewer/Regions/RegionInteractionLayer+Knife.swift:95`, about 17
writers); the caption lines `note`, `createNote` and `store.lastRefusal` under the Order list; inline
text (`actionMessage`, `claimActionMessage`, `statusMessage`, `actionError`, `loadError`, `errorText`);
`documentStore.error` (`Models/DocumentStore.swift:104`), which no view reads; `DragDropLog.refused`, a
log.

**The known case, #7109: deleting a layout order.** Delete This Order… (`ROP:55`) confirms (`ROP:79-86`)
and calls `deletePass` (`ROP:113-123`), which runs `PassDeletion.run`
(`Models/WorkingPassChoice.swift:41`) and the audited `segment.pass_delete`. Three branches fail and
none shows an alert: `ROP:114` returns with no word when a service is missing; `ROP:119-121` writes
"The order could not be deleted: …" to `note`, a secondary caption under the picker (`ROP:72-74`) that
the next step overwrites and a short list clips; `ROP:117` discards a failed re-read with `try?`, so a
deleted order stays listed. The Inspector's Delete Pass (`IMS:139-149`) has the same silent return and
writes an inline string.

By action (paths under `fichero/fichero/`):

- **Delete.** Log only: Delete Project `Views/Sidebar/Sections/LibraryHeaderRow.swift:159`; workflows
  `Views/Workflow/Library/WorkflowListView+Actions.swift:80`; chains
  `Views/Workflow/Library/WorkflowChainListView.swift:133,148`; a run thread
  `Views/Workflow/Execution/WorkflowExecutionView.swift:127`; a provider, an MCP server
  `Views/Settings/AI/AIProviders/ProvidersView.swift:146`, `Views/Settings/MCP/MCPServersView.swift:108`.
  Empty `catch`: notes `Views/Library/Notes/NoteListView.swift:150`; statements
  `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Claims.swift:218`. `try?`: entities
  `Views/Library/ViewModes/Table/EntitiesLibraryContent.swift:382`; an action
  `Views/Library/Actions/ActionDetailView.swift:105`. Inline text: an artifact
  `Views/Inspector/Artifacts/ArtifactsInspectorPane.swift:309`; entities
  `Views/Inspector/Knowledge/EntityDigestView.swift:219`.
- **Rename.** `try?`: an entity `EntitiesLibraryContent.swift:350`; reverts with no word
  `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView.swift:282`; inline `EM:46`; a caption
  `ROL:282`.
- **Move, duplicate, reorder, group.** Log only: Duplicate `LCM:182`; Move to Folder
  `Views/Sidebar/ItemRow/SidebarItemRow+Helpers.swift:362`. `try?`: a canvas move into a container
  `Views/Library/ViewModes/Canvas/Engine/Opening/CanvasBoard.swift:70`; reordering saved searches and
  workflows `Views/Sidebar/Sections/SidebarView+UnifiedRows.swift:170,182`. Written to
  `documentStore.error`, which nothing shows: Group as Stack and Ungroup `LCM:437,450`; Exclude
  `LCM:467`.
- **Create.** Log only: New Folder from the bottom bar `BAB:239`; a chat, a workflow, a chain
  `Views/Sidebar/Components/SidebarCreationHandlers.swift:37,125,174`; a note
  `Views/Inspector/Notes/DocumentNotesTab.swift:78`. `try?`: New Folder from the context menu `LCM:80`;
  an action `Views/Library/Actions/ActionLibraryView.swift:232`; ten research-plan writes
  `Models/ResearchStore.swift:112-216`. A caption: New Order, New Flow `ROP:144`.
- **Attributes.** Empty `catch`: a node's class `Views/Components/NodeClassPicker.swift:177`. Log only:
  direction `Views/Components/SourceDirectionMenu.swift:35`. `try?`: hands
  `Views/Components/Menus/HandMenu.swift:65,82`,
  `Views/Inspector/Source/Sections/InspectorHandsSection.swift:95,107`; the Inspector's audited actions
  `Views/Inspector/Source/Sections/InspectorEditorialSection.swift:87`, `InspectorLinksSection.swift:98`,
  `InspectorNoReadingSection.swift:45`.
- **Segment edits.** Log only: Delete Segments
  `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+SegmentEdits.swift:291`; move and
  delete a region `ZR:323,354`; a region from a marquee
  `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreview+RegionPromotion.swift:84,141`. The
  strip: every `runSegmentEdit` (split, knife, re-parent, create) `…+SegmentEdits.swift:368`. A
  caption: make a region, join rows `SVM:102,156`; a move in the order
  `Models/ReadingOrderStore.swift:161,189,198` shown at `ROL:115`; a reorder `ROM:78`. `try?`: Set
  Segment, choose a reading `Views/Inspector/Source/SegmentInspectorView.swift:242,304`; choose an order
  `ROP:103`.
- **Run, stop, retry.** Log only: a batch run `Views/Library/DocumentPickerSheet.swift:183`; resume
  `Views/Workflow/Execution/WorkflowExecutionView.swift:115`; pause and resume a schedule or a trigger
  `Views/Library/Automation/ScheduleDetailView.swift:228`. `try?`: Stop
  `Views/Workflow/Editor/WorkflowEditor+Actions.swift:164`,
  `Views/Library/LibraryView+BatchWorkflow.swift:166`. Inline text: Activity's pause, resume, retry
  `Views/Activity/Detail/ActivityDetailsView.swift:211-261`; a discarded Stop result
  `Views/Activity/Pane/ActivityPaneView+Actions.swift:197`.
- **Models.** A row state: a failed download `Models/ModelDownloads.swift:95-107`. Inline: provision,
  remove, delete `Models/LocalInferenceStore.swift:94,110,152,189`.
- **Knowledge graph.** Inline text: accept, reject, merge, reclassify, delete
  `Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Actions.swift:128,151,180,213`,
  `Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection+Actions.swift:143,184,212,281`.
  `try?`: set curation `EntitiesLibraryContent.swift:355`.
- **Drag and drop.** `DragDropLog.refused` only: an entity onto a workspace, an artifact promoted
  `Views/Sidebar/ItemRow/SidebarItemRow+Drop.swift:135,182`,
  `Views/Library/ViewModes/LibraryView+CellDrop.swift:172,211`. File and document drops reach "Drop
  Failed".
- **Save, import, export.** Log only: Save Project `App/LibraryWindow+Actions.swift:244`; export and
  import a workflow `Models/WorkflowExporter.swift:43`, `WorkflowListView+Actions.swift:105`; save a
  search `Views/Shell/ContentView/ContentView+SearchResults.swift:330`. `try?` then return: download a
  copy `Views/Preview/EditorView.swift:329,336`.

### Right-click on empty space, list by list

The rule (settled 2026-11-28): empty space is the container being shown. Today:

| Surface | Empty-space menu today | Against the rule |
|---|---|---|
| Sidebar | New Folder, Import Files…, Edit Document Types…, Show in Finder (`Views/Sidebar/Sections/SidebarView+ViewComponents.swift:169`, items at `SidebarView+LibraryHeaderHelpers.swift:77-89`) | no Paste, Run Recipe…, Sort ▸, Get Info |
| Items: an empty folder, an empty project, the Icons grid's gutter | Import Files… only (`LCM:121-129`; mounted at `Views/Library/LibraryView+EmptyFolder.swift:48`, `LibraryView+FilterAndBatch.swift:446-450`, `ViewModes/Icon/LibraryView+IconMode.swift:292`) | **GAP** seven of the eight items |
| Items: List, Columns | none; the row menu only (`ViewModes/List/LibraryView+ListView.swift:108`, `ViewModes/Columns/LibraryView+ColumnsView.swift:203`) | **GAP** |
| Items: Table | none: the menu builds nothing with no row clicked (`ViewModes/Table/LibraryView+TableView.swift:27`) | **GAP** |
| Items: Canvas (2D, 3D) | New Note, Arrange By ▸, Zoom to Fit, Actual Size (`ViewModes/Canvas/CanvasContextMenu.swift:59`; `2D/CanvasSceneView.swift:329`, `3D/CanvasSpaceView.swift:274`) | the board's verbs, not the folder's: **GAP** New Folder, Import…, Paste, Run Recipe…, View As ▸, Get Info |
| Items: the older SwiftUI canvas | one disabled item, "Select a card for its actions" (`Views/Library/LibraryView+CanvasModes.swift:75`) | **GAP** |
| Source: an image page | Add Region… (and, with marquees drawn, New Region from Selection…, Clear Selections) (`ZR:199,218-285`); with a loupe parked the right-click removes the loupe and shows no menu (`Views/Preview/ImageViewer/TrackingImageView.swift:252-260`) | **GAP** the page's own verbs (Rotate, Export, Run Recipe…, Show ▸, Get Info) |
| Source: a PDF page | none (no `menu(for:)` and no `PDFView` subclass under `Views/Preview/PDFViewer`) | **GAP** |
| Segment outline, Segments list | the ROW menu, drawn with no row: Join Lines in the Same Row and Run Step ▸ always, Delete disabled (`ROL:101,206-213`; `SVM:40-41`) | **GAP** a row's menu where the page's belongs |
| Reader text | the system text menu only (per-line menus at `Views/Reader/Page/Lines/ReaderLinesView.swift:166`) | **GAP** |
| Workflow list; workflow canvas | none (row menus `WLV:27,90`; node and edge menus only) | **GAP** New Workflow, Import…, Paste; New Node ▸ on the canvas |
| Activity table | the seven run verbs, all disabled (`APT:105,268-275`) | **GAP** a row's menu, disabled, where the list's belongs (Stop All, Clear Finished, Show ▸) |
| Notes list | none (`NLV:28`) | **GAP** New Note |
| Entities table, Claims table | empty menus (`ETV:187,215`; `CTV:142,176`) | **GAP** New Entity, New Claim |
| Models window | none (no `contextMenu` under `Views/ModelsWindow`) | **GAP** Add a Model… |
| Trash (folder view) | Put Back, Empty Trash… (`App/Menus/FocusedCommands/FocusedCommandButtons+Trash.swift`, `trashFolderChrome`) | the container's verb (Empty Trash…) is there, with the row verb Put Back |

2 of 16 surfaces show a container's menu (the sidebar, the Trash); 14 do not.

### The path in the pane head

Read at `PH` and `Views/Shell/PaneHead/PaneCrumb.swift`:

- **Shown** on the Mac only when the pane is pinned (`PH:113-119`, `panes.chrome.breadcrumb-only-when-pinned`).
  An unpinned pane has no path to act on.
- **Icons: built.** Every component draws its icon, tinted, before its name (`PH:374-381`); the icons are
  the kind's (`PaneCrumb.swift:23-30`: folder, workspace, group, page, PDF, text; the library at `:50-55`;
  a segment at `:93-98`). Not checked against the sidebar's icon for the same node by any test.
- **Narrow: built, in six steps** (`PH:214-227`): the full path; the folders above as icons only; first
  icon › … › the last component; the last component alone; its name cut at 140 pt; its icon alone. The
  icon-only form drops the hold menu and the drag (`PH:284-295`). The comment at `PH:17-19` says the
  path is cut from the leading edge; the code does the steps above.
- **Click** navigates through the sidebar's reveal (`PaneCrumb.swift:72-75`).
- **Right-click: ONE menu for the whole path** (`PH:230-238`), listing the other open projects and every
  component (`PH:244-260`): a way to navigate, not the clicked folder's menu. **GAP.**
- **Press-and-hold** lists a component's children (`PH:391-417`); said only in its tooltip.
- **Drag** out: built (`PH:355-363`). **Drop** on a component: none (no `onDrop` or `dropDestination`
  under `Views/Shell/PaneHead`). **GAP.**

### One control drawn twice in a pane

- **The segment outline.** The four move buttons are drawn once, under the list (`ROL:336-341`). The pair
  at the top is Previous / Next in Order (`ROP:62-67`, `chevron.up` / `chevron.down`): they move the
  SELECTION, not the row, and read as a second Move Up / Move Down. So the pane shows two up-and-down
  pairs, one that moves and one that selects, with nothing but a tooltip to tell them apart. The list is
  mounted in the Segments pane (`Views/Segments/SegmentsPaneView.swift:129`), the Inspector's Order tab
  (`Views/Inspector/Source/SourceSectionView.swift:79`) and the Inspector's segment view
  (`Views/Inspector/Source/SegmentInspectorView.swift:181`). Settled: the move buttons go (#7111). The
  select pair is Q10.
- **Orders.** In the Inspector at page level, Delete This Order… (`ROP:53`) and Delete Pass (`IMS:56`)
  are both shown (`SegmentInspectorView.swift:170,181`) and both run `PassDeletion`: one verb, two
  names, one pane.
- **Sidebar.** None: the one "+" is in the bottom bar
  (`Views/Sidebar/Sections/SidebarBottomToolbar.swift:74`); section heads carry no button.
- **Workflows.** `WT`: Import and Export are icons (`:98,105`) and again items of the "…" menu
  (`:180,183`); Run Workflow is a button (`:161`) and an item of the same menu (`:202`); Duplicate to
  Edit (`:52`) and Run on Documents (`:138`) share one glyph (`doc.on.doc`) for two verbs. New Workflow
  is in the toolbar and in the empty state (`Views/Workflow/Library/WorkflowLibraryView.swift:155`,
  `WLV:176`), which the rule allows: an empty state may repeat the one verb that fills it.
- **Workflow bar.** Remove Context is the token's ✕ and a menu item
  (`Views/Shell/Toolbar/WorkflowBar+Context.swift:54,104`); a control and its own menu twin, allowed.
- **Pane head.** The view-mode picker (`PH:198`) is repeated as View As ▸ in the pane menu
  (`PH:202,469`): a control and its menu twin, allowed.

### Tool bars shown where they cannot act

The rule (settled 2026-11-28): a tool bar for a content kind shows only when that content is shown.

| Tools | Mounted by | With nothing to act on |
|---|---|---|
| Markup bar | the window-wide flag `showAnnotationBar` (`Views/Shell/ContentView/Layout/ContentView+WorkflowBar.swift:23`); its toggle is in the window toolbar with no condition (`Views/Shell/ContentView/ContentView+Toolbar.swift:409-413,442-456`) | **shown and inert** in Source's folder views: the Read tools post notifications that only the image page, the PDF page and the Reader listen to (`Views/Shell/Toolbar/AnnotationBar.swift:45`). **GAP** |
| Preview head: page arrows | always (`Views/Shell/PaneHead/PreviewHeadControls.swift:45`) | enabled on a folder; they fall back to a sibling swipe (`:56-57`). **GAP** |
| Preview head: the loupe and magnifier toggle | always (`PreviewHeadControls.swift:108,171-190`) | shown and inert on a folder (the cluster itself is mounted only on a page). **GAP** |
| Preview head: the modes a page publishes | `canEditSegments` is set by a page (`Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift:594`, `Views/Preview/PDFViewer/PDFPageWithToolbar+HeadChrome.swift:31`) and cleared only on a multi-selection (`ContentView+PreviewPaneHead.swift:44`) | a folder shown after a page keeps the page's modes (read from the code, not seen in the app). **GAP** |
| Segment tools on a PDF page | `.pdfPage = [.reshape]` (`Views/Shell/PaneHead/PreviewPaneChrome.swift:65`) | the Shape button shows (`PreviewMarkupToolsRow.swift:97`) though a PDF page draws no shape yet. **GAP** |
| Segment tools: Delete, Join | on a page in edit | disabled until a selection, with a tooltip that does not say why (`PreviewMarkupToolsRow.swift:211-233`). **GAP** |
| "Show Folder As" | always | disabled with no reason when the selection is not a folder (`Views/Preview/PreviewFolderViewMenuSection.swift:33`). **GAP** |
| Reader bar | only on a page | Magnifier, Loupe, Edit, Annotate disabled WITH a reason (`Views/Reader/ReaderToolbar+Controls.swift:218-320`); What to Show disabled with no reason (`ReaderToolbar.swift:298-300`); the Filter menu holds one row, "No filters yet" (`:308-310`). **GAP** the last two |
| Items bottom bar | always (`Views/Library/LibraryView+Insets.swift:156`) | the overflow menu lists Sort and Row Attributes for Entities and Claims, where they do nothing (`BAB:80-81`); Sort shows on the Canvas (`Views/Library/LibraryView+MiniToolbar.swift:130`); the trash is disabled with one fixed tooltip (`BAB:205-206`). **GAP** |
| Workflow bar | `showWorkflowBar` | with nothing selected the tools are removed and the bar says "Nothing selected"; Run is disabled with a reason (`Views/Shell/Toolbar/WorkflowBar+ChainRow.swift:158-160`). As the rule asks |
| Segments filter bar | only on a page (`Views/Segments/SegmentsPaneView.swift:81`) | removed otherwise; Clear Filter disabled with no reason (`Views/Segments/SegmentsFilterBar.swift:62`) |
| Activity bar | unless graphs-only (`Views/Activity/Pane/ActivityPaneView.swift:208`) | still shown over Graph and Visual, which have no rows to filter (`:190-204`); the More menu's Archive items are never disabled (`ActivityPaneView+Chrome.swift:232-240`). **GAP** |

### The canvas

Paths under `fichero/fichero/Views/Library/ViewModes/Canvas/` unless longer.

- **Bar.** Arrange and Colour By show in Canvas mode only (`Views/Library/LibraryView+MiniToolbar.swift:51-53`,
  `CanvasArrangePicker.swift:65-72`, `CanvasColourPicker.swift:97`). Picking the CURRENT arrangement in the
  bar does nothing, while the same item in the board's context menu lays the board out again
  (`2D/CanvasSceneView.swift:676-680`): one item, two behaviours.
- **Menus.** A card: Zoom to Card, Make Bigger, Make Smaller, Normal Size, then the document's menu
  (`CanvasContextMenu.swift:98-100`). The board: New Note, Arrange By ▸, Zoom to Fit, Actual Size
  (`:58-60`). The 3D board adds a floating stack: Add, Push, Pull, Delete (`3D/CanvasSpaceView.swift:309-342`).
- **Menu bar.** View holds Zoom to Fit (⌘9), Jump Back (⌘[), Jump Forward (⌘])
  (`App/Menus/CanvasMenuCommands.swift:33-49`). No other canvas verb is in the menu bar: not New Note,
  Arrange By, Make Bigger or Smaller, Normal Size, Zoom to Card, Actual Size. Two comments still name ⌘=
  for Zoom to Fit (`CanvasContextMenu.swift:17`, `2D/CanvasOrtho2DRenderer.swift:212`).
- **Zoom.** No zoom control and no percentage on the canvas (no `scalePercent` under the folder).
- **Show and hide.** No toggle for links, sets, labels or proposals exists (`git grep -iE
  'show(Links|Sets|Labels|Proposals)'` under the folder returns nothing).
- **Hidden gestures** (`2D/CanvasSceneView.swift`, `2D/CanvasSceneView+Gestures.swift`): resize by a corner
  handle (`:257`); double-click zooms to a card (`+Gestures.swift:68-74`); a drag on the board is a
  marquee and Space-drag pans (`:273`, `CanvasModifierTracker.swift:32`); pinch, two-finger scroll and
  ⌘-scroll zoom (`:275-311`); ⌥ while dragging makes a link (`:597`); arrows move the selection
  (`CanvasKeyboardNav.swift:24`). Space-drag, ⌥-drag and ⌘-scroll have no visible twin.
- **Opening (#7110).** On a folder the view takes the remembered camera and asks for one fit
  (`2D/CanvasSceneView.swift:366-373`). The first layout that has any card restores the remembered camera
  when `CanvasCameraFit.shows` accepts it, else fits (`2D/CanvasOrtho2DRenderer.swift:213-225`). `shows`
  accepts a camera when SOME card overlaps the view and covers a tenth of it (`Engine/Cards/CanvasCameraFit.swift:45-55`),
  and nothing fits again unasked (`CanvasOrtho2DRenderer.swift:209-212`): cards that arrive or move after
  that first pass (page shapes still loading, `:253-254`; loading that gives up, `:717-740`) can all sit
  outside the view. 3D is the same (`3D/CanvasSpaceView.swift:293`, `3D/CanvasScene3DRenderer.swift:162`).
  Nothing says cards are off-screen. Read from the code; not reproduced in the app.

### The command list

There is no one command list today. `menus.one-command-table` is [GAP] (#6435); no type named for a
command table exists under `App/Menus` or `Models`. The nearest are the verb tables each rendered by
both the menu bar and context menus: `ItemVerbs` with `ItemVerbsTarget`
(`App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+ItemVerbs.swift:15,73`; 13 verbs),
`LineVerbsTarget`, `ActivityPaneVerbs`. The checks that exist: `scripts/check_action_surface_matrix.py`
(a ratchet over named actions on four surfaces: menu, context menu, toolbar, shortcut, with a baseline
of known gaps), `fichero/Tests/Unit/general/Views/Library/LibraryMenuParityTests.swift` (a parity table
for the Items menus), `MenuVerbsOneCodePathGuardTests`, `ItemVerbsMenuTests`,
`MenuShortcutUniquenessTests`, `scripts/check_tooltips.py`, `scripts/check_accessibility.py`. None
asks that every command is in the menu bar, and none knows the object types of the matrix above.

### Source and the editors, control by control (owner 2026-12-01)

Read on disk 2026-12-03, at `4019bf8a2b`; nothing here was seen in the running app. The owner's
direction of 2026-12-01 is "for source and editors we want affordances". Six surfaces were read file by
file: the Source view, the segment editor, the Reader with its line editor, the Segments pane with its
bar, the Inspector's actions, and the pane head with its title menu. About 410 controls, gestures and
keys were listed (Source 72, segment editor 93, Reader 104, Segments 67, Inspector 53, pane head 22;
the Source's bottom bar is counted on the Source and again, in part, on the Reader). Each was held
against six rules, R1 to R6, which are the Intent's rules 1 to 3 cut finer:

- **R1 shape.** What acts on a click is drawn as a control (a bezel, a hover bezel, a recessed well, a
  faint shape behind text, a handle and a cursor on the image); what is inert is not.
- **R2 dimmed, with a reason.** A control that cannot act now stays where it is, dimmed, and says why
  and what would enable it. This is not the same as never-clickable, which is not drawn as a control.
- **R3 an entry point.** Every action has a menu-bar item and a context-menu item, and a chord when it is
  frequent; no gesture, modifier or bare key is the only way.
- **R4 a label.** Values that can be confused carry a label: two counts, a count with no noun, which
  rendition, which pass, which reading.
- **R5 states.** A toggle or a tool shows its state by glyph or text, not by tint alone, and a control
  that steps through states returns to its start.
- **R6 predictable.** One glyph means one verb; one control, key or gesture does one thing; what a thing
  will do can be read before it is pressed.

Three limits of this reading:

1. A verb that is ABSENT from a context menu because it cannot apply is not counted against R2: Q5's
   recommendation and `source.editor.segment-verbs-are-the-same-everywhere` both say a context menu
   lists what applies. R2 is counted in bars, pane heads, the Inspector and the menu bar.
2. 24 text buttons in the Segments pane and the Inspector use `.buttonStyle(.borderless)` (for example
   `ITS:79`, `ITS:88`, `SGL:42`). Whether macOS draws them with any shape was not seen, so they are not
   counted against R1; Q14 covers them.
3. A control another section of this audit already lists is listed here again when it is on one of the
   six surfaces, so each table is the whole list for its surface. Line numbers are today's.

Rows by rule (a row is one cause and may cite several lines):

| Surface | Read | R1 | R2 | R3 | R4 | R5 | R6 | Rows |
|---|---|---|---|---|---|---|---|---|
| Source view | 72 | 9 | 10 | 16 | 6 | 3 | 13 | 57 |
| Segment editor | 93 | 7 | 4 | 12 | 7 | 4 | 12 | 46 |
| Reader and line editor | 104 | 6 | 6 | 12 | 5 | 1 | 6 | 36 |
| Segments pane and bar | 67 | 3 | 4 | 13 | 2 | 1 | 6 | 29 |
| Inspector's actions | 53 | 5 | 6 | 9 | 3 | 0 | 6 | 29 |
| Pane head and title menu | 22 | 2 | 4 | 9 | 1 | 5 | 6 | 27 |
| All | 411 | 32 | 34 | 71 | 24 | 14 | 49 | 224 |

File abbreviations for the tables below (`ROL`, `ROM`, `ROP`, `SMC`, `LV`, `SVM`, `SAM`, `ZR`, `TBS`,
`IMS` and `PH` are as defined above):

`ALC` = `Views/Reader/Page/Lenses/ReaderArtifactLensContent.swift` ·
`AMR` = `Views/Preview/ImageViewer/AnnotationMarkRendering.swift` ·
`CTL` = `Views/Segments/CorrectThisLine.swift` ·
`DCV` = `Views/Preview/DocumentCanvas.swift` ·
`DOV` = `Views/Preview/ImageViewer/Regions/DocumentOverlayView.swift` ·
`DWC` = `App/Menus/FocusedCommands/DoubtfulWordCommands.swift` ·
`ESP` = `Views/Preview/EntrySourcePreview.swift` ·
`EDV` = `Views/Preview/EditorView.swift` ·
`FLM` = `Views/Segments/FlaggedLineMark.swift` ·
`IBS` = `Views/Inspector/Source/Bulk/InspectorBulkSection.swift` ·
`IDV` = `Views/Inspector/Source/InspectorDrawVerbsView.swift` ·
`IES` = `Views/Inspector/Source/Sections/InspectorEditorialSection.swift` ·
`IFV` = `Views/Inspector/Source/InspectorFormView.swift` ·
`IHS` = `Views/Inspector/Source/Sections/InspectorHandsSection.swift` ·
`ILS` = `Views/Inspector/Source/Sections/InspectorLinksSection.swift` ·
`INR` = `Views/Inspector/Source/Sections/InspectorNoReadingSection.swift` ·
`IPM` = `App/Menus/ImagePreviewMenuCommands.swift` ·
`IRE` = `Views/Inspector/Source/InspectorReadingEditor.swift` ·
`IRS` = `Views/Inspector/Source/Sections/InspectorRightsSection.swift` ·
`ISE` = `Views/Inspector/Source/InspectorStatementEditors.swift` ·
`ISG` = `Views/Inspector/Source/Sections/InspectorSignsSection.swift` ·
`ISM` = `Views/Inspector/Source/Sections/InspectorSegmentMakingSection.swift` ·
`ISS` = `Views/Inspector/Source/Sections/InspectorStatementsSection.swift` ·
`ITS` = `Views/Inspector/Source/Sections/InspectorTextSection.swift` ·
`MGP` = `Views/Preview/ImageViewer/MagnifierPanel.swift` ·
`MTR` = `Views/Shell/PaneHead/PreviewMarkupToolsRow.swift` ·
`NMM` = `Views/Preview/ImageViewer/NavigatorMiniMap.swift` ·
`ORN` = `Views/Components/ReadingOrder/OrderRowNameLabel.swift` ·
`PCM` = `Views/Shell/PaneHead/PaneChromeMenu.swift` ·
`PCP` = `Views/Reader/Page/PageContentPane.swift` ·
`PDS` = `Views/Preview/PDFViewer/PDFPageView+SegmentPopover.swift` ·
`PDT` = `Views/Preview/PDFViewer/PDFPageWithToolbar.swift` ·
`PDV` = `Views/Preview/PDFViewer/PDFPageView.swift` ·
`PFB` = `Views/Shell/PaneHead/PaneFocusButton.swift` ·
`PFF` = `Views/Components/PaneFilterField.swift` ·
`PHC` = `Views/Shell/PaneHead/PreviewHeadControls.swift` ·
`PKM` = `Views/Components/Menus/PassPickerMenu.swift` ·
`PKS` = `Views/Shell/PaneHead/PaneKindSelector.swift` ·
`PPC` = `Views/Shell/PaneHead/PreviewPaneChrome.swift` ·
`RAB` = `Views/Reader/Page/ReviewAcceptAllButton.swift` ·
`RCM` = `Views/Preview/ImageViewer/Regions/RegionInteractionLayer+CutMarks.swift` ·
`RDS` = `Views/Preview/ImageViewer/Regions/RegionInteractionLayer+DrawShape.swift` ·
`RDV` = `Views/Reader/Disagreement/ReaderDisagreementView.swift` ·
`RFB` = `Views/Reader/Page/ReaderFindBar.swift` ·
`RIL` = `Views/Preview/ImageViewer/Regions/RegionInteractionLayer.swift` ·
`RIR` = `Views/Preview/ImageViewer/Regions/RegionInteractionLayer+Reshape.swift` ·
`RLA` = `Views/Preview/ImageViewer/Regions/RegionInteractionLayer+Lasso.swift` ·
`RLS` = `App/Menus/ReaderLensSection.swift` ·
`RLV` = `Views/Reader/Page/Lines/ReaderLinesView.swift` ·
`RMN` = `Views/Components/ReadingOrder/ReadingOrderMenu.swift` ·
`RPR` = `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreview+RegionPromotion.swift` ·
`RPV` = `Views/Reader/Page/ReadingPaneView.swift` ·
`RTB` = `Views/Reader/ReaderToolbar.swift` ·
`RTC` = `Views/Reader/ReaderToolbar+Controls.swift` ·
`RTE` = `Views/Reader/Knowledge/ReaderTextEdit.swift` ·
`RTK` = `Views/Reader/ReaderToolbarCluster.swift` ·
`RTO` = `Views/Reader/ReaderToolbar+Overflow.swift` ·
`RVS` = `Views/Reader/Page/Lines/ReaderLineVersions.swift` ·
`SDR` = `Views/Preview/ImageViewer/Regions/ShapeDrawing.swift` ·
`SFB` = `Views/Segments/SegmentsFilterBar.swift` ·
`SGL` = `Views/Segments/SegmentsGatheredList.swift` ·
`SIC` = `SourcePaneImageControls` (removed by #6436) ·
`SIV` = `Views/Inspector/Source/SegmentInspectorView.swift` ·
`SOR` = `Views/Components/ReadingOrder/SegmentOutlineRow.swift` ·
`SOV` = `Views/Inspector/Source/SourceOutlineView.swift` ·
`SPG` = `Views/Segments/SegmentsPictureGrid.swift` ·
`SPR` = `Views/Segments/SegmentsPageRow.swift` ·
`SPV` = `Views/Segments/SegmentsPaneView.swift` ·
`SRF` = `Views/Segments/SegmentRowFactsView.swift` ·
`SSE` = `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+SegmentSelectionEdits.swift` ·
`SSV` = `Views/Inspector/Source/SourceSectionView.swift` ·
`TIV` = `Views/Preview/ImageViewer/TrackingImageView.swift` ·
`TLB` = `Views/Reader/Page/Tries/TryLabelButton.swift` ·
`VMP` = `App/Menus/ViewMenuPaneSections.swift` ·
`WPC` = `Views/Reader/Knowledge/DocumentKGWebPaneCoordinatorMacOS.swift` ·
`ZIO` = `Views/Preview/ImageViewer/ZoomableImagePreviewMac+Overlays.swift` ·
`ZIP` = `Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift` ·
`ZMC` = `Views/Preview/ImageViewer/PreviewZoomMapCluster.swift` ·
`ZNS` = `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreview+NewSegment.swift` ·
`ZSE` = `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+SegmentEdits.swift`.

#### The Source view

The page image and the PDF page, the head's paging and lens controls, the zoom pill and its map, the
loupe, the magnifier strip, and the bottom bar (`ReaderToolbar`, mounted at `ZIO:160` and `PDT:582`).
The page has one context menu (`ZR:202`) and it holds segment verbs only.

| Where | Rule | What fails | Fix |
|---|---|---|---|
| `EDV:98`, `EDV:107`, `EDV:116` | R1 | Reveal in Finder, Open and Download a Copy are bare glyphs with a tooltip | the bar-button look |
| `ZMC:112` | R1 | the zoom pill's four buttons (out, in, fit, actual size) are plain grey glyphs over the image | a faint shape at rest (Q14) |
| `ZMC:127` | R1 | the pill's loupe and magnifier toggles are plain glyphs | the same, with an on look (Q15) |
| `MGP:171`, `MGP:203`, `MGP:222` | R1 | the magnifier strip's lock, minus and plus are plain glyphs | a faint shape at rest |
| `MGP:113` | R1 | Strip Position is an icon whose menu indicator is hidden (`MGP:114`) | show the pop-up chevron |
| `RTC:26`, `RTC:60`, `RTC:79`, `RTC:108`, `RTC:144`, `RTC:161`, `RTC:175`, `RTC:189`, `RTC:198`, `RTC:216`, `RTC:239`, `RTC:252`, `RTC:286`, `RTC:318`, `RTC:338`, `RTO:64`, `RTK:55` | R1 | seventeen bottom-bar buttons are `.buttonStyle(.plain)`; `.readerIconTarget()` sets a hit area and draws nothing | `.paneBarButtonStyle()` |
| `TIV:183` | R1 | the loupe's rim resizes it on a drag; it is drawn as a plain ring | a handle on the rim and a resize cursor |
| `NMM:84` | R1 | the navigator map pans on a click or a drag; unzoomed it is a plain thumbnail | always draw the view rectangle; a hand cursor |
| `AMR:254` | R1 | a margin note's text opens its editor on a tap and is drawn as caption text | a button with a hover shape |
| `EDV:91` | R2 | Reveal and Open are removed on a remote engine | keep, dimmed: "The original is not on this Mac" |
| `EDV:319` | R2 | with no file path the two buttons stay enabled and do nothing | dim with the reason |
| `PHC:27`, `PHC:119` | R2 | Up to Parent and Full Screen are removed when they cannot act, so the arrows shift | keep in place, dimmed, with the reason |
| `PHC:63`, `PHC:83` | R2 | Previous and Next dim with their enabled tooltip; with no page list (`?? false`) they stay enabled | "First page" / "Last page"; dim when there is nothing to step to |
| `PHC:108` | R2 | the zoom-controls toggle is enabled on a folder or a text preview that mounts no zoom pill | removed with the page's tools (`affordances.toolbar.shown-only-with-its-content`) |
| `ZMC:53`, `ZMC:59` | R2 | Zoom Out and Zoom In never dim at the limit; the menu items do (`IPM:83`, `IPM:89`) | pass the two limits; dim with "Already at the smallest size" |
| `ZMC:80` | R2 | the magnifier toggle is removed on a PDF page | keep, dimmed: "Not on PDF pages" |
| `MGP:206`, `MGP:225` | R2 | the strip's minus and plus dim with a tooltip that still says to click | "Already at the minimum" / "maximum" |
| `RTC:61`, `RTC:80`, `RTC:102`, `RTC:138`, `RTB:258` | R2 | the bar's page arrows dim with a fixed tooltip, its rendition arrows are removed, its find field dims with a fixed tooltip | a reason per state; keep the arrows in place |
| `DCV:201` | R2 | the stand-in bar shown while the page loads is dimmed with no reason | "Loading…" as the reason (the spec's Loading state) |
| `ZR:202` | R3 | the page's context menu has no Zoom, Loupe, Magnifier, Rendition, Pass, Previous / Next Page, Enhance, Reload or Full Screen | one page menu in groups (Q21) |
| `PHC:57`, `PHC:77`, `ZIP:556` | R3 | Previous / Next Page is the head's arrows and ← → only; no menu-bar item (`git grep -nE '"(Next\|Previous) (Page\|Item)' -- fichero/fichero/App` finds none) | Go › Previous Page, Next Page |
| `PHC:174`, `ZIP:581`, `ZIP:501` | R3 | a rendition is chosen from the head's menu, by ↑ ↓ or by a swipe; `git grep -ni rendition -- fichero/fichero/App/Menus` finds nothing | View › Rendition ▸ with Next and Previous |
| `PHC:111` | R3 | which pass is shown is chosen in the head only | Page › Pass Shown ▸ |
| `PHC:160`, `ZMC:95` | R3 | ⌥⌘E (show the zoom controls) lives on the button only; the navigator map's show / hide has no command | View › Zoom ▸ items carrying the chord |
| `SIC:31`, `SIC:36` | R3 | Enhance and Clean Up the Folder exist only as buttons over the image | Page menu items and the page menu |
| `DCV:239`, `DCV:257` | R3 | Retry (reload the page image) has no command | View › Reload Page |
| `EDV:108`, `EDV:117` | R3 | Open with Default App and Download a Copy: no menu-bar item found (`git grep -niE 'default app\|"Download' -- fichero/fichero/App/Menus` finds none) | File menu items |
| `TIV:171`, `TIV:184`, `TIV:191` | R3 | the loupe is parked by ⌥-click, resized by its rim and moved by a drag; no command for any | "Move Loupe Here" in the page menu; Loupe Larger / Smaller |
| `MGP:103`, `MGP:279` | R3 | the strip's position is in the strip's own menu only; its thickness changes by a drag only | View › Zoom ▸ Magnifier Position; Taller / Shorter |
| `AMR:254`, `AMR:261` | R3 | a note is opened for editing by a tap only | Edit Note in the mark's menu and the menu bar |
| `RTO:16`, `RTB:245` | R3 | the PDF page layout and the what-to-show switches are in the bar's menus only | View items and the page menu |
| `RTB:254` | R3 | no command or chord puts the cursor in the Source's find field (Find in Page, `VMP:304`, drives a text view's find panel) | ⌘F focuses the focused pane's field |
| `ESP:80` | R3 | an entry's region → page → spread ladder is a vertical swipe or ↑ ↓ only | a head control and Go menu items |
| `PDV:27` | R3 | a PDF page zooms by a pinch; the menu bar's Zoom items read `imageZoomActions`, which only the image page publishes (`ZIP:322`) | the PDF page publishes its zoom actions |
| `PDS:63` | R3 | a PDF segment's popover opens by a double-click only | Edit Line… in the menus |
| `PHC:69`, `RTC:66` | R4 | "3/12" has no label, tooltip or accessibility label; it is pages on a PDF and siblings in a folder, and sits by the rendition's "1/3" (`RTC:130`) | "Page 3 of 12" / "Item 3 of 12" |
| `PHC:184` | R4 | the rendition's name ("Original") stands bare beside the pass's title | "Rendition: Original" |
| `MGP:187` | R4 | "120px" is the strip's height, or its width when the strip is at the side | name the axis |
| `NMM:54`, `AMR:263` | R4 | the map has no tooltip and no accessibility label; a note mark has no accessibility label and an empty tooltip when the note is empty | add both |
| `ESP:25` | R4 | which rung is shown (region, page, spread) is never said | name the rung in the head |
| `RTC:264` | R4 | the loupe's slider has no label | "Loupe magnification" |
| `PHC:156` | R5 | the zoom-controls toggle shows its state by tint; its tooltip is "Show or Hide" | a filled glyph when on; a tooltip per state |
| `ZMC:75`, `ZMC:84` | R5 | the loupe's tooltip names neither state; the magnifier's glyph is the same on and off | a glyph and a tooltip per state |
| `RTC:217`, `RTC:242`, `RTO:65`, `RTK:49` | R5 | the bar's magnifier and text-boxes toggles are tint only, the loupe says "Toggle loupe", a cluster's open and closed glyph is one | the same |
| `PHC:153`, `ZMC:59` | R6 | `plus.magnifyingglass` is "show the zoom controls" in the head and Zoom In in the pill | a controls glyph in the head |
| `ZMC:62` | R6 | the Zoom to Fit glyph is the pane menu's Full Screen glyph (`PCM:258`) | a fit glyph |
| `ZMC:83`, `MGP:110` | R6 | one glyph is the magnifier's on / off toggle and the strip's position menu | two glyphs |
| `SIC:36`, `PKM:40` | R6 | `square.stack.3d.up` is Clean Up the Folder and the pass menu, in one pane | keep it for the pass |
| `RTB:303`, `RTB:315` | R6 | a magnifying glass opens the zoom group (it means search elsewhere); `ellipsis.circle` opens a group here and the overflow menu at `RTO:109` | labelled chevrons |
| `ZIP:555`, `ZIP:580` | R6 | an arrow key pans, steps the page, flips the rendition, nudges a point or steps the selection, by state nothing shows | page and rendition steps get their own chords (the R3 rows) |
| `ZIO:261` | R6 | a double-click zooms, or places a point when a shape tool is armed | the armed tool shows (Q15) |
| `TIV:117` | R6 | the crosshair on the loupe's rim means resize; on the page it means draw | a resize cursor |
| `TIV:252` | R6 | with a loupe parked, a right-click removes the loupe and opens no menu | a right-click always opens the page menu; Remove Loupe is in it |
| `ZMC:76` | R6 | the loupe's tooltip says "⌥ summons it"; the code says a bare modifier never turns a tool on (`ZIP:172`) | a tooltip that matches |
| `MGP:84` | R6 | the strip's plus reaches 32×; the menu's Magnifier Zoom In stops at the limit in `IPM:9` | one limit |
| `DCV:377` | R6 | Retry opens a folder-access panel when access is what is missing | "Grant Access…" in that case |
| `PDT:73` | R6 | a PDF page has its own pin in the bar (`RTC:333`) beside the pane menu's Pin Pane (`PCM:265`), with another effect | one pin |

#### The segment editor

The tool row in the pane head (`MTR`, `TBS`), Edit › Segments ▸ (`SMC`), the page's context menu
(`ZR`) and the gestures and keys on the image (`RIL` and its extensions, `ZIP:525-581`).

| Where | Rule | What fails | Fix |
|---|---|---|---|
| `MTR:354`, `TBS:38`, `TBS:73`, `TBS:91`, `TBS:109`, `TBS:127`, `TBS:144`, `TBS:168`, `TBS:187` | R1 | every tool is a borderless grey glyph; `.paneBarButtonStyle()` is used in neither file | the bar-button look, with a text label (`source.editor.labelled-shape-tools`) |
| `DOV:359` | R1 | handles are drawn only in edit with ONE box selected; the edges of several are grabbable too (`RIR:89`), and no file under `Regions/` sets a cursor | handles whenever a press would resize; move and resize cursors (Q16) |
| `RCM:88` | R1 | a cut mark is a 12-point tick with no handle, hover or cursor; it drags (`RCM:62`) and takes a click (`RCM:65`) | a grab handle with a hover look |
| `RIL:296` | R1 | a drawn box's pencil badge is a plain button | a hover shape |
| `RDS:84`, `RDS:67` | R1 | an inert capsule says "Click here…" away from the point to click; a baseline being drawn gets no hint at all | "Click the first point, double-click or Return to finish, Esc to cancel" for both |
| `RLA:14`, `RLA:37` | R1 | the lasso is ⌃-drag and "a new segment" is ⌥-drag on empty page: no tool, no cursor, no tooltip | a Lasso tool; the ⌥-drag named in the Region tool |
| `ZIO:387` | R1 | Knife, Marker, Order and the two brushes leave the arrow cursor, so the page does not show a tool is armed | a cursor per tool |
| `MTR:217`, `MTR:233` | R2 | Delete and Join dim with the tooltip they have when enabled | "Select a segment to delete it"; "Select two or more to join" |
| `TBS:186` | R2 | Simplify is never dimmed; with nothing selected its slider moves and does nothing | dim: "Select segments to simplify" |
| `SMC:103`, `SMC:117`, `SMC:124`, `SMC:127`, `SMC:139`, `SMC:147`, `SMC:152`, `SMC:159`, `SMC:165`, `SMC:168`, `SMC:173`, `SMC:176` | R2 | twelve Edit › Segments items dim with no reason, where Redraw Outline has one (`SMC:132`) | a reason line under each |
| `SMC:161` | R2 | Ungroup Region is enabled for any selection, with or without a region in it | dim unless a region is selected |
| `MTR:357`, `TBS:12`, `TBS:14` | R3 | the tools' chords live on the toolbar buttons; no tool (Select, Region, Polygon, Line, New Line, Knife, Marker, Order, the brushes, Makes) is in the menu bar or a context menu, and Polygon and Line have no chord | Edit › Segments ▸ Tool ▸, mirrored in the page menu |
| `ZIP:543` | R3 | bare K, M, B, O, P and the brackets are key handlers only | the Tool ▸ items show them |
| `RIR:54`, `SDR:68`, `ZIP:554` | R3 | a point is removed by ⌥-click, added by pressing a side's midpoint, nudged by arrows; none is a command | Add Point Here, Remove Point, Nudge ▸ |
| `ZIP:550` | R3 | ⌥-arrow grows an edge and ⌃⌥-arrow shrinks it; in no menu and no tooltip | Grow Edge ▸, Shrink Edge ▸ |
| `RIL:420`, `RIL:633` | R3 | a segment moves by a drag only; lines dropped on another region are reassigned, and the page menu has no Move Into ▸ (`SVM:28` is the outline's) | Move ▸ and Move Into ▸ in both menus |
| `RCM:62`, `RCM:65` | R3 | moving and removing a cut have no command | Remove Cut in both menus |
| `RIL:507`, `RIL:402` | R3 | a double-click on a box opens its text popover, or a child, or zooms; on a drawn box it opens the naming popover | Edit Text…, Open, Zoom to Segment as items |
| `ZIP:579` | R3 | ↑ and ↓ step the selection through the order with no item | Select Next / Previous Segment |
| `ZIP:539`, `ZIP:540` | R3 | Esc abandons and Return finishes a drawing, with no visible button or item | Finish and Cancel in the on-image hint and the menu |
| `ZR:222`, `ZR:234`, `ZR:240`, `ZR:254` | R3 | Add Region…, New Region from Selection…, Clear Selections and New Region from Words are in the context menu only | Edit › Segments ▸ |
| `SMC:102`, `SMC:104`, `SMC:108`, `SMC:115`, `SMC:119`, `SMC:137`, `SMC:141`, `SMC:162`, `SMC:164`, `SMC:166`, `SMC:169`, `SMC:175`, `SMC:177` | R3 | Select All, Select Same Kind, Next Doubtful Line, Duplicate, Copy / Cut / Paste, Split Line at Point, Simplify, Rotate 90°, Add Baseline, Cut Words, Cut Characters, Join Broken Words and Hand ▸ are in the menu bar and not in the page's context menu | one menu body for both |
| `SMC:96` | R3 | Edit Shape has no chord and no context item | a chord; the page menu |
| `MTR:209`, `MTR:224` | R4 | with nothing selected the buttons read "Delete 0" and "Join 0" | a count only from two up |
| `MTR:227` | R4 | Join's tooltip says ⌘J; the binding is ⌥⌘J (`SMC:126`) | the tooltip shows the menu's chord |
| `SMC:96` | R4 | the menu says "Edit Shape" for the mode the head calls Segments | one name |
| `ZR:291`, `ZR:248` | R4 | the same things are "Regions" in the page menu, "Segments" in the menu bar and uncounted in the outline's "Join" (`SVM:41`) | the menu bar's titles everywhere |
| `ZR:240` | R4 | "Clear Selections" clears drawn boxes, not the selection | "Discard Drawn Boxes" |
| `ZIP:88` | R4 | a brush's size changes by the brackets with no readout | the size beside the armed brush; the brush circle under the pointer |
| `TBS:56` | R4 | the Makes pop-up shows a bare "Line" beside tools named Line and New Line | "Makes: Line" |
| `MTR:355`, `TBS:39`, `TBS:74`, `TBS:92`, `TBS:110`, `TBS:128`, `TBS:145`, `TBS:169` | R5 | the armed tool is shown by tint alone; no tooltip says it is armed or how to put it down | a selected look and the words (Q15) |
| `MTR:346`, `TBS:33`, `TBS:158` | R5 | putting Select or a shape tool down leaves NO tool, where Knife and the rest return to Select | every tool returns to Select |
| `RPR:299` | R5 | Esc with a shape tool armed and no point placed ends drawing and leaves the button lit | Esc returns to Select |
| `ZR:222` | R5 | Add Region… turns drawing on without the tool row or the cursor showing it | it arms the Region tool |
| `RPR:301`, `ZR:208` | R6 | Esc abandons a drawing, puts a tool down, ends add mode or clears the selection; leaving Order by Esc COMMITS the order, where Esc in a polygon abandons | Esc never commits (Q23) |
| `RPR:151` | R6 | ⌫ removes a drawn box, a cut, a point or the selection, by an order nothing shows | Edit › Delete's title names its target |
| `TBS:30` | R6 | New Line is lit whenever any shape tool is armed and Makes is Line, with Region, Polygon or Line lit too | one tool lit |
| `TBS:14` | R6 | "Line" draws a baseline, beside "New Line" which draws a line's outline; its glyph is the Read mode's Line annotation (`PPC:129`) | "Baseline", its own glyph |
| `TBS:10`, `MTR:103` | R6 | "Region" makes a line or a word when Makes says so; "Shape" makes a segment in one mode and a throw-away box in another | the button says what it will make |
| `TBS:71`, `TBS:125` | R6 | scissors is the Knife beside Cut Segments, Cut Words and Cut Characters; the two brushes (`TBS:142`) are near-alike glyphs for selecting and for making | a knife glyph named Split; a selection glyph |
| `ZSE:212`, `ZNS:9` | R6 | a closed Marker stroke and an ⌥-drag make "the kind drawn last", shown nowhere | the Makes level |
| `SSE:211` | R6 | Split Line at Point cuts where the pointer last was; nothing marks the place | the right-click point, or a marker on the line |
| `SMC:153`, `SMC:148` | R6 | Convert to Line / Region, Change Kind ▸ and Kind ▸ (`SAM:37`) are three names for changing a segment's kind | one Change Kind ▸ |
| `ZR:287`, `ZR:248` | R6 | the page menu holds Join twice, under two names | one Join |
| `SMC:128` | R6 | Join Lines in the Same Row acts on the selection, or on the whole page when nothing is selected | the title names the scope |
| `RIL:431`, `RLA:75`, `RLA:62` | R6 | ⌘ switches a band from lines to regions; ⇧ on the first Order click changes where the run goes; a text popover opens by itself after a box and not after a polygon | a visible Lines / Regions switch; the popover for every drawn shape or none |

#### The Reader and the line editor

The Reader's head, its find bar, the Lines lens (a line's words edited in place), the Page lens (typing
in the transcript), the Content pane, the Disagreement lens and Correct This Line…. The web transcript
has no context menu: `git grep -niE 'contextmenu|willOpenMenu|rightMouse' -- 'fichero/fichero/Views/Reader/Knowledge/DocumentKGWebPane*'`
finds nothing.

| Where | Rule | What fails | Fix |
|---|---|---|---|
| `RLV:262` | R1 | a line's picture reveals the line on a click; it is a plain image with a tooltip | a hover outline and a pointing cursor |
| `RLV:334` | R1 | a line's editable words are a plain text field: static text until clicked | a field outline on hover and focus |
| `RFB:28`, `RFB:38` | R1 | the find bar's previous and next are bare glyphs | `.paneBarButtonStyle()` |
| `RFB:44` | R1 | the Metadata button is drawn live; its menu holds only "Nothing to choose yet" | removed until it has a choice (`affordances.toolbar.no-empty-menu`) |
| `RDV:182`, `RDV:230`, `RDV:272` | R1 | a doubtful word and its box on the image open the variants on a tap, with no hover or cursor; the info button is a bare glyph with no tooltip | buttons with a hover look; a tooltip |
| `ALC:28`, `CTL:164` | R1 | the table's CSV chip is a bare glyph; Correct This Line's two zoom buttons are borderless with no tooltip | the bar-button look; tooltips |
| `RFB:29`, `RFB:39` | R2 | previous and next dim with their enabled tooltip | "No matches" |
| `CTL:172` | R2 | Save stays enabled when the words are empty or unchanged, and then records nothing (`CTL:77`) | dim: "Change the words to save" |
| `RLV:288` | R2 | Revert and Save appear only after typing, so nothing shows the line can be saved | in place, dimmed, from the start |
| `RLV:265` | R2 | in the popover the picture button is dimmed with an empty tooltip | a plain image there |
| `PCP:164` | R2 | Edit / Done dims while saving with no tooltip | "Saving…" |
| `RLS:30`, `DWC:22`, `DWC:25`, `IPM:83` | R2 | Reader Lens, Next / Previous Doubtful Word and the Reader's zoom items dim with no reason line | a reason line, as the line verbs have (`LV:149`) |
| `RLV:291`, `RLV:292` | R3 | Save and Revert of a line have no menu item and no chord; Return saves only a horizontal line (`RLV:336`), and nothing cancels by Esc | Save Reading ⌘S and Revert in Edit › Segments ▸; Esc reverts |
| `RTE:8` | R3 | typing in the Page lens commits on a pause, a blur or ⌘S; no menu item says so and the transcript has no context menu | the same Save Reading item; a transcript menu |
| `RTE:18`, `RTE:22` | R3 | Return inside a line splits it and Backspace at its start joins it to the line before: keys only | Split Line at Caret, Join with Previous Line |
| `WPC:445`, `LV:117` | R3 | ⌥⌘ arrows move the caret's line; Move ▸ shows no chord and is disabled for the Reader | the Reader publishes its move; the items show the chords |
| `RLV:245`, `RLV:200` | R3 | revealing a line in Source is a click on its picture; the Reader's target sets no reveal, so Show in Preview (`LV:106`) is disabled there and the row's menu has no such item | the Reader publishes reveal |
| `RVS:80` | R3 | ⌥-click on one line's triangle opens every line's versions | View › Show All Line Versions |
| `RFB:23`, `RFB:33`, `RFB:45` | R3 | no Find, Find Next or Find Previous item reaches the Reader's field (⌥⌘F, `VMP:306`, drives a text view's find panel) | Edit › Find ▸ routed to the focused pane |
| `PKM:25`, `RAB:20`, `TLB:20`, `ALC:21`, `ALC:163` | R3 | the pass shown, Accept All, Tries, Save as CSV and Compare With are in the head only | Page menu items |
| `PCP:159`, `PCP:116` | R3 | the Content pane's Edit / Done, and Highlight, Note, Star and Bookmark, have no menu-bar or context item | an Annotate group; a text menu |
| `RDV:184` | R3 | a word's variants open by a click only; ⌃⌘G selects the word and opens nothing | Show Variants, and Space on the selected word |
| `LV:77`, `LV:96` | R3 | Correct This Line… and Delete Lines have no chord | a chord each (`affordances.commands.frequent-has-a-chord`) |
| `TFM:13` | R3 | Font, Other Readings and the two text readouts are in pane menus only; Show Word Confidence and Show Withdrawn Readings (`VMP:181`) in the menu bar only | each in both |
| `PCP:147` | R4 | the caption "Content" does not say which reading or pass the text is, or that it was edited by hand | name the source |
| `CTL:165` | R4 | the sheet's prefilled words carry no label of whose reading they are | the reading's label above the field |
| `RVS:88` | R4 | a line's version count is in the tooltip only | the number beside the triangle |
| `RDV:175` | R4 | a word's agreement is tint alone; the percentage is in the accessibility label only | a tooltip and a legend |
| `RPV:554` | R4 | the Reader's zoom level is shown nowhere | the percentage in the bar |
| `TFM:14` | R5 | "Automatic" has no check mark when it is the font in use, so the menu names no state | check it |
| `RLV:102` | R6 | a click on a line's picture reveals, toggles or extends, by a modifier nothing shows | the tooltip says so; menu twins |
| `PFF:15` | R6 | the Reader's Find field wears the filter glyph and a "Clear filter" tooltip; it finds and does not filter | a magnifying glass; "Clear find" |
| `PCP:88` | R6 | the Content pane's edit saves on blur and has Done and no Cancel | Cancel beside Done |
| `RTE:8`, `RTE:18` | R6 | typing in the Page lens is an edit with no visible commit or cancel, and Return splits the line and its box | a state mark on the edited line (Q19); the split is said, with Undo |
| `RPV:558` | R6 | in the Reader, Zoom to Fit and Actual Size do the same thing | Zoom to Fit dimmed there, with its reason |
| `CTL:77` | R6 | Save closes the sheet and records nothing when the words are unchanged | the R2 row above |

#### The Segments pane and its bar

The head (`SPV`), the order picker (`ROP`, `RMN`), the outline (`ROL`, `ROM`), the Strip and Grid
lenses (`SPG`), the gathered lists (`SGL`) and the filter bar (`SFB`, `PFF`).

| Where | Rule | What fails | Fix |
|---|---|---|---|
| `SPR:32` | R1 | the page row selects the page (clears the selection) and reads as a static header | a first row of the list, or a hover shape |
| `SGL:37` | R1 | a gathered row opens its page on a click; a plain button with a tooltip | the row-that-opens look (a trailing chevron) |
| `ORN:33` | R1 | a second, slow click on a row's name begins a rename; plain text, and its tooltip is empty for a read row (`ROM:154`) | Rename in the row's menu; a tooltip on every row |
| `ROP:42`, `ROP:45` | R2 | Previous and Next in Order are never dimmed with nothing selected; the reason comes only after a dead click (`ROP:131`) | dim: "Select a segment first" (or removed, Q10) |
| `ROM:32` | R2 | with a filter on, Tab stops moving a row into the one above and moves the focus, with no word | say it in the refusal |
| `SOR:48` | R2 | while a filter is on a row's disclosure triangle cannot close and looks live | dim it: "Open while a filter is on" |
| `ROL:220` | R2 | the row menu's Delete dims with no reason | the reason line `LV:155` has |
| `ROP:38`, `RMN:30`, `RMN:31`, `RMN:33`, `RMN:46` | R3 | choosing an order, New Order…, New Flow…, Continue a Flow Here and Delete This Order… are in the picker (and the pane menu) only | Edit › Segments ▸ Order ▸ |
| `ROP:42`, `ROP:45` | R3 | Previous / Next in Order have no menu item and no chord | with the fix of Q10 |
| `ROL:114`, `ROL:118`, `LV:117` | R3 | the move keys work; Move ▸ shows no chord and the row's menu has no Move ▸ | chords on the items; Move ▸ in the row's menu |
| `ROL:122`, `SVM:28`, `SVM:38` | R3 | Tab and ⇧Tab move a row in and out of a region; Move Into ▸ and Lift Out are in the row's menu and not in the menu bar | Edit › Segments ▸ |
| `SVM:59` | R3 | Convert to Word is in the row's menu; the menu bar's Change Kind ▸ has Region and Line (`SMC:148`) | add Word |
| `ROL:120` | R3 | a region is renamed by Return or the slow click only; the only Rename items in the menu bar are for items and projects | Rename Segment |
| `SGL:30`, `SGL:42`, `SGL:43` | R3 | opening a gathered row, Accept and Reject of a proposed match have no item and no key | a row menu; Edit › Segments ▸ |
| `SPV:307` | R3 | "N Proposed Matches" is a head button only | Edit › Segments ▸ Review Proposed Matches |
| `SPV:232`, `SPV:293` | R3 | leaving a gathered set and going up a level are the head's ↑ only | Go › Enclosing Segment; the pane menu |
| `SPV:261`, `SFB:26` | R3 | Show in Rows ▸ and Other Readings ▸ are in the Metadata button only | View items; the head's menu |
| `SFB:30`, `SFB:63` | R3 | no command or chord reaches the filter field; Clear Filter is in the field's menu only | ⌘F to the focused pane's field; View › Clear Filter |
| `SPG:87`, `SPG:89` | R3 | in Strip and Grid a picture is selected by the mouse only, and its menu lacks Show in Preview, Correct This Line… and Delete, which the list's has (`ROL:215`) | arrow keys; the same menu |
| `SPR:12` | R3 | selecting the page has no command | Edit › Segments ▸ Select Page |
| `SFB:20` | R4 | "3 of 12" has no noun | "3 of 12 segments" |
| `SRF:62` | R4 | a bare "42%" beside a warning triangle; "confident" is in the tooltip only | "42% sure", or an accessibility label |
| `PFF:44` | R5 | the filter glyph is the same with facets on and off | the filled glyph while any facet is on |
| `ROL:258` | R6 | ⌥, ⌘ and ⌥⌘ with an arrow all move a row; ⌘↑ reads as "to the top" elsewhere | one set (Q3) |
| `ROL:301` | R6 | the list's primary action renames (from the keyboard) or reveals (from a double-click), by the kind of event | Return renames; a double-click reveals |
| `SPG:86`, `ROL:303` | R6 | a double-click opens a segment's children in Strip and Grid and shows it in Preview in the list | one meaning in the pane |
| `SFB:33`, `PFF:63` | R6 | Esc clears the words and the facets; the field's ✕ clears the words only | both clear the same |
| `ROP:43`, `ROP:46` | R6 | Previous / Next in Order are bare chevrons beside the rows' disclosure chevrons, with no tooltip; Next can open another page (`ROP:146`) | Q10 |
| `PFF:102` | R6 | the Metadata button is `switch.2` with its menu indicator hidden (`PFF:106`); it does not read as "what rows show" or as a menu | a pop-up chevron, as the filter glyph has (`PFF:45`) |

#### The Inspector's actions

The owner, 2026-12-01: the Inspector may offer ACTIONS on the selection; it never edits shapes or text
directly. Read against that first, then against R1 to R6. Under `Views/Inspector/Source/` one view has a
context menu, the bibliography row (`git grep -n contextMenu -- fichero/fichero/Views/Inspector/Source`
finds `Info/DocumentInspectorInfoTab+BibliographyRow.swift:26` and nothing else); no segment, reading,
statement or pass row has one.

Text edited in the Inspector today:

- `IRE:98` (a text editor on a reading's words; `IRE:85` for vertical scripts), mounted at `SIV:338`
  and opened by "Edit…" (`ITS:94`).
- `INR:31`: the words of a new reading, typed in an alert opened by "Type a Reading…" (`INR:22`).
- `SIV:181` and `SSV:107` mount the Order list, whose rows edit a line's words or a segment's name in
  place (`ROM:142`), begun by Return (`ROL:120`) or a slow click (`ORN:33`).
- `ISE:72`: a text editor holding the line's words to select a span in; typing is reverted (`ISE:76`).

Shapes: no stepper, slider or coordinate field exists there (`git grep -nE 'Stepper\(|Slider\(' -- fichero/fichero/Views/Inspector/Source`
finds nothing). A shape changes only through a verb: Restore (`ISM:58`), Add Line / Add Word
(`IDV:19`, which arms the draw tool on the page) and Change Kind (`IDV:25`). The attribute form
(`IFV:39`, `IFV:44`, `IFV:52`) sets attributes, not shape or text.

| Where | Rule | What fails | Fix |
|---|---|---|---|
| `ITS:68` | R1 | an inert circle / check mark, accent-tinted, is drawn like a radio button beside the real Make This Count | make the circle the control, or a text badge "Counts" |
| `ISS:120` | R1 | a statement row opens the claim or the entity on a click; a plain button | the row-that-opens look |
| `ISS:149` | R1 | the corrections menu is a borderless icon with its indicator hidden | a titled "Correct ▾" pop-up |
| `ISE:72` | R1 | a text editor that reverts every keystroke looks editable | selectable, non-editable text |
| `SSV:47` | R1 | the Metadata button is drawn live; its menu holds only "Nothing to choose yet" | removed until it has a choice |
| `SIV:393`, `IDV:18`, `IDV:24`, `ITS:93`, `ISM:57`, `IMS:50`, `IMS:57`, `IMS:94` | R2 | Add, Add Line / Add Word, Change Kind, Edit…, Restore, Show Original, Delete Pass and Export come and go with what is selected, so the pane's layout shifts and nothing says why one is missing | in place, dimmed, with the reason (Q17) |
| `SIV:376` | R2 | the trash's tooltip is fixed while it can be dimmed (`SIV:375`), and says "lines" for any kind | a reason per state; the right noun |
| `ISE:17`, `ISE:81` | R2 | the two Save buttons dim with no reason | "Type a date as 1650 or 1650-03"; "Select the words first" |
| `ISS:152` | R2 | the corrections menu shows one tooltip enabled and dimmed (`ISS:151`) | the reason when dimmed |
| `ILS:78` | R2 | when Link is dimmed for want of link types the tooltip still explains how to link | a reason for that case |
| `SSV:53` | R2 | the filter dims with no tooltip; its reason is inside the dimmed menu | the reason on the field |
| `ITS:79`, `ITS:88` | R3 | View Run and Make This Count are Inspector buttons only | a reading's menu; Edit › Segments ▸ Reading ▸ |
| `IBS:35`, `IHS:71`, `IHS:41`, `IHS:47` | R3 | the list of hands, Everything in This Hand and Withdraw; the menu bar has Attribute to Last Hand and Remove Hand only (`SMC:178`) | Edit › Segments ▸ Hand ▸ lists the hands |
| `IBS:50`, `IES:60`, `IES:42` | R3 | Certainty, Mark and its Withdraw have no menu item | Edit › Segments ▸ Mark ▸ |
| `IBS:62`, `IRS:73`, `IRS:43` | R3 | Rights (Set, Withdraw) has no menu item | Edit › Segments ▸ Rights ▸ |
| `ILS:64`, `ILS:32`, `ILS:46` | R3 | Link, Copy Reference and a link's Withdraw have no menu item | Edit › Segments ▸ Link ▸; Edit › Copy Reference |
| `ISS:132` | R3 | a statement's corrections (Change Date…, Not True, Not This Person…, Fix the Words…) are in the icon's menu only | the row's context menu and the menu bar |
| `IMS:45`, `IMS:51`, `IMS:58`, `ISM:58`, `ISG:39`, `FLM:41` | R3 | Make Working, Show Original, Delete Pass, Restore, Every Instance and Confirm Reading are Inspector buttons only | the order's and the row's menus; Edit › Segments ▸ |
| `SIV:201`, `SIV:384`, `SIV:394` | R3 | ↑ and ↓ step the page's selection with the Inspector focused; the path's levels and Add have no command | Select Next / Previous Segment; Inspect Enclosing Segment |
| `SSV:80`, `SOV:142` | R3 | the Inspector's four views and "go to this outline row" have no menu item | View › Inspector ▸; Show in Reader |
| `ITS:77` | R4 | a reading's caption joins reader, step, author and date with dots and no labels, so which is the model and which the person is a guess | "read by …", "step …", "by …" |
| `IBS:18` | R4 | "N lines, at once" counts every selected segment as a line | the counts by kind (`SIV:415`) |
| `SOV:178` | R4 | a bare number ends an outline row | its noun |
| `IFV:44` | R6 | a text attribute's current value is drawn as a grey placeholder in an empty field, so it reads as no value; it commits on Return and the field clears | the value as text, with Change… |
| `SIV:396` | R6 | Add's items end in "…" and only reveal an empty section | "Show Hands", "Show Certainty" |
| `ILS:64` | R6 | Link needs two segments selected; its section is drawn only when one is (`SIV:134`) | Link in the many-selected block |
| `ISS:146` | R6 | `ellipsis.circle` is the corrections menu here and the pane head's overflow (`PH:534`) | a pencil, or the titled pop-up |
| `SOV:157` | R6 | selecting an outline row moves the Reader for some rows and does nothing for others that look the same | mark the rows that go somewhere |
| `SIV:202` | R6 | arrow keys in a scrolling Inspector change the page's selection, and stop while a reading is edited (`SIV:87`) | through the named menu items |

#### The pane head and its title menu

The pane menu button (`PCM:77`: icon, name, its own chevron, `.paneBarMenuStyle()` at `PCM:92`; the
same list on a right-click of the head, `PH:144`) is drawn as the rules ask. What follows is the rest.

| Where | Rule | What fails | Fix |
|---|---|---|---|
| `PH:464` | R1 | a path component with children is a plain menu with its indicator hidden (`PH:465`) | a chevron on components that have children |
| `PH:536` | R1 | the narrow head's overflow is a plain icon with its indicator hidden (`PH:537`) | `.paneBarMenuStyle()` |
| `PCM:190` | R2 | an entry a pane lacks (Pin Pane on Segments, Close Pane on the only pane, Split on a workflow) dims with no reason | a reason line per entry |
| `PCM:226` | R2 | Follow Focus is always dimmed (`PCM:166`); its explanation is inside the submenu that cannot open | removed until built |
| `PH:298`, `PH:308` | R2 | two path-menu entries dim with no reason | "This is the selection, not a place to open" |
| `PH:233` | R2 | ↑ is removed when there is nowhere to go up to | in place, dimmed: "Already at the top" |
| `PCM:204` | R3 | Pane ▸ (change this pane's kind) has no menu-bar item; View's pane items (`VMP:41`) show and hide panes, another verb | View › Pane ▸ for the focused pane (Q25) |
| `PKS:126` | R3 | View As ▸ for the Segments views (List, Strip, Grid) has no menu-bar item | View › as List / Strip / Grid |
| `PCM:362` | R3 | Pane Options ▸ Font has no menu-bar item | View › Transcription Font ▸ |
| `PCM:265` | R3 | Pin Pane has no menu-bar item and no chord | View › Pane ▸ Pin |
| `PCM:270` | R3 | Close Pane has no menu-bar item and no chord, and the head draws no ✕ | View › Pane ▸ Close, with a chord |
| `PCM:254` | R3 | the pane's Full Screen has no item under `App/Menus` | View › Pane ▸ Full Screen |
| `PH:518` | R3 | showing and hiding the tools row has no menu item | View › Show Tools Row; a pane-menu entry |
| `PH:467` | R3 | a component's children are a press-and-hold only | Go To ▸ in its menu (`affordances.path.hold-menu-has-a-twin`) |
| `PH:407`, `PH:410` | R3 | dragging the leaf's icon or a component is a gesture with no twin | Copy Item / Copy as Markdown in the path's menu |
| `PH:521` | R4 | inside the overflow menu the tools toggle is an icon with no title | a titled item |
| `PCM:265` | R5 | pinned shows as `pin` against `pin.fill` inside a closed menu, with no tooltip | "Pin Pane" / "Unpin Pane" |
| `PH:127` | R5 | on the head, pinned shows only as the path appearing | a pin mark beside the pane's name (Q24) |
| `PFB:21` | R5 | Focus on Pane wears one glyph and colour in and out of Focus | a second glyph in Focus |
| `PH:526` | R5 | the tools toggle shows open by tint alone | a filled glyph when open |
| `PCM:258` | R5 | Full Screen's title and glyph stay the same once full screen is on | "Exit Full Screen" |
| `PCM:244` | R6 | Focus is `rectangle.inset.filled` in the pane menu and `viewfinder` on the head's button and in the menu bar (`VMP:76`) | `viewfinder` |
| `PCM:249` | R6 | one Full Screen entry opens the page reader on a Source page and makes the window full screen elsewhere | titled by what it will do |
| `PH:242` | R6 | Up is `arrow.turn.left.up` here and another glyph on Go Up (`VMP:204`) | one glyph |
| `PH:72`, `PH:534` | R6 | "…" toggles the tools row; `ellipsis.circle` opens the overflow | a tools glyph in every pane |
| `PCM:327` | R6 | the current kind's row trades its icon for a check mark; the view rows keep icon and tick | keep the icon |
| `PH:436` | R6 | components with and without children look the same and behave differently | the R1 row above |

## What the person sees

- **Where it opens.** Nothing here is a new window or pane. The rules show in every pane head, bottom
  bar, list, canvas and context menu, and in the menu bar: a right-click on empty space or on a path
  component opens the container's menu; the density icons sit in the Reader's, the outline's and the
  canvas's bottom bar; an alert opens on the window whose action failed.
- **Empty.** An empty list or an empty canvas still answers a right-click with its container's menu,
  and an empty state shows the one button that fills it. A density toggle for a kind the page does not
  hold is dimmed and says "This page has no words". A value button with nothing selected shows the
  page's value.
- **Loading.** While a page or a board is loading, its bar's controls are in place, dimmed, each saying
  "Loading…" as its reason; nothing appears or moves in the bar when the content arrives. The canvas
  fits its cards once they have arrived.
- **Error.** A failed or refused action is an alert on the window: what failed, on what, why, and a fix
  button where one exists. A control that cannot act says why in its tooltip. A drop that was offered
  and then fails is an alert; a drop that is not offered lights nothing.
- **Acceptance.** In the test project, on the Mac: (1) every row of the command matrix marked built is
  found in the menu bar by Help › Search and in the object's context menu; (2) a right-click on empty
  space in Items, in each of its five views, shows New Folder, New Item / Import…, Paste, Run Recipe…,
  Sort ▸, View As ▸, Show Metadata, Get Info, and the same menu comes from that folder's path
  component; (3) the segment outline shows no move button, and a row moves by drag, by ⌘↑ / ⌘↓ and by
  Edit › Segments ▸ Move ▸; (4) with Source showing a folder the Markup toolbar is gone and View ›
  Markup Toolbar is disabled with its reason; (5) deleting a layout order while the engine refuses
  shows an alert that names the order and the reason; (6) a folder opened on the canvas shows its
  cards; (7) every toggle in the Reader's, the outline's and the canvas's bar names its state in its
  tooltip.
- **Acceptance, Source and the editors (owner 2026-12-01).** In the test project, on the Mac, with a
  page open in Source: (1) every button of the head, the tool row, the zoom pill and the bottom bar has a
  visible shape at rest or on hover, and none is plain text or a bare glyph; (2) a right-click on the page
  opens one menu with Zoom, Rendition ▸, Pass Shown ▸ and Previous / Next Page, and each is found by
  Help › Search; (3) with the Region tool armed its button is drawn selected, the cursor is a crosshair,
  and Esc returns to Select; (4) Edit › Segments ▸ Tool ▸ lists every tool of the row with its key;
  (5) a line edited in the Reader shows "Edited" with Revert, and Save Reading is in Edit › Segments ▸;
  (6) the Inspector shows no text editor for a line: "Correct This Line…" opens the sheet; (7) a pinned
  pane shows a pin beside its name and View › Pane ▸ holds Pin, Close and Full Screen; (8) no control in
  these panes is dimmed without a tooltip that says why.

## Behaviors

Each line is new; none rewords another spec's acceptance. "file: A<n>" is the issue still to file. A
line whose design is a question above holds that question's recommendation.

### A. Every action has an entry point

- `affordances.commands.every-command-in-the-menu-bar` — **[PARTIAL]** (#6435, #7111; owner 2026-11-28; the ruling of 2026-10-10) app. Every command the app can run on an object is an item of the menu bar, under the menu `menus-and-commands.md` assigns it, enabled when it applies to the focused selection and otherwise disabled with its reason. A command that exists only in a context menu, a bar, the Inspector or a gesture is a defect. *Built:* the item, proposal, line, segment and run verbs. *Not built:* the context-only verbs listed under the gap count, the 98 cells of the matrix, every canvas verb but Zoom to Fit. *Tests:* `CommandMatrixTests` (to write: the matrix file's MB column is never empty for a verb the app has), `check_command_matrix`, a guard script (`affordances.guard.matrix-does-not-regress`).
- `affordances.commands.context-menu-holds-the-objects-commands` — **[PARTIAL]** (#6435, #7111; owner 2026-11-28) app. Wherever an object is shown (a sidebar row, an Items row, tile or card, a path component, a page, an outline row, a Reader line, a table row), a right-click on it offers that object's commands: the same set on every surface that shows it. What to do with a command that does not apply is Q5. *Not built:* the CM cells marked in the matrix (Move To…, Get Info, Quick Look and Group on a sidebar row; rotate on a row, a card and the Preview; the Models window; an entity's and a statement's Accept in the tables). *Tests:* `CommandMatrixTests` (to write: for each object type, the CM cell lists every surface that shows the type).
- `affordances.commands.frequent-has-a-chord` — **[PARTIAL]** (#6435, #7111; owner 2026-11-28) app. A command a person runs many times in a sitting has a keyboard shortcut, shown beside its menu item; the set is `menus.chords-are-standard-mac`'s. From the matrix, without one today: Duplicate (⌘D), Stop a run, Accept and Reject of an entity or a statement, Delete in the Entities, Claims and Models tables. *Tests:* `MenuShortcutUniquenessTests` (existing), `CommandMatrixTests` (to write: the KS cell of each command the matrix marks frequent is not empty).
- `affordances.commands.menu-bar-follows-the-focus` — **[PARTIAL]** (#7111; owner 2026-11-28) app. Edit › Delete, Rename and File › Duplicate act on the focused list's selection whatever the list is: Items, the sidebar, notes, workflows, entities, statements, models, runs. Where the focused list cannot take the verb the item is disabled and says why; it never acts on another pane's selection. *Built:* Items, the sidebar, runs. *Not built:* a focused note list (`IV:316-331`), the Entities and Claims tables, the Models window, a workflow's Duplicate (`LCM:505`), a folder's Duplicate with the sidebar focused (`IV:273-285`). *Tests:* `FocusedVerbRoutingTests` (to write: the target of each verb as a pure function of the focused list).
- `affordances.commands.one-word-per-verb` — **[GAP]** (#7111; owner 2026-11-28) app. One verb has one name in every menu, button and tooltip. Today: "Approve" and "Bless (verified)" for accepting an entity (`EM:118-136`, `ETV:221-229`); "Delete This Order…" and "Delete Pass" for one deletion (`ROP:53`, `IMS:56`); "Import Page From..." filed under Export (`REC:128`). *Tests:* `VerbNamesTests` (to write: a table of verb to title; each title string appears for one verb only).
- `affordances.commands.matrix-is-kept` — **[GAP]** (#7111; owner 2026-11-28) repo. The command matrix of this spec is a checked-in data file (`command-matrix.json`, beside this spec: object type, verb, and per surface the file that mounts it, or the word "absent" with its issue), and the tables above are generated from it. A new verb, a new object type or a moved mount changes the file in the same commit. *Tests:* `check_command_matrix`, a guard script (to write).

### B. What can be clicked looks like it

- `affordances.look.clickable-looks-clickable` — **[GAP]** (#5435, #7111; owner 2026-11-28) app. Anything that acts on a click is drawn as a control: a button's bezel or hover bezel (`panes.chrome.bar-buttons-hover-bezel`), a link's colour, a disclosure chevron on a row that opens something, a pop-up's chevron on a value that opens a menu. Text in the secondary colour with no other cue is never a control. A tooltip is not a cue: it is read only after the pointer has found the control. *Not built:* the lists under "Controls that act and do not look clickable". *Tests:* `check_plain_button_affordance`, a guard script (`affordances.guard.plain-button-has-an-affordance`).
- `affordances.look.one-affordance-style` — **[GAP]** (#5435, #7111; owner 2026-11-28) app. There are three shared looks and no fourth: the bar button (`PaneBarButtonStyle`), the inline link (accent colour, underlined on hover) and the row that opens (a trailing chevron, a hover background). A `.buttonStyle(.plain)` is followed by one of the three, or by a comment naming why the control needs none (it sits inside a control that already has one). *Built:* none of the three as a shared style; `.paneBarButtonStyle()` is the start of the first. *Tests:* `AffordanceStyleTests` (to write: rest, hover, pressed and disabled of each look as a pure table).
- `affordances.look.inert-is-not-drawn-as-a-control` — **[GAP]** (#7111; owner 2026-11-28) app. Text or a glyph that does nothing on a click is not drawn in a control's look: no accent colour, no chevron, no hover. One view never draws the same label as a button in one state and as inert text in another (`Views/Inspector/Notes/NoteDetailView.swift:280-286`). *Tests:* `AffordanceStyleTests` (to write: the note's link label is a link only when it has a target).
- `affordances.look.disabled-says-why` — **[PARTIAL]** (#4856, #7111; owner 2026-11-28; extends `menus.disabled-says-why` from menus to every control) app. A control that cannot be used now stays where it is, dimmed, and its tooltip gives the reason and what would enable it ("Select a line to join"). It is not hidden and not left enabled to do nothing. The one exception is a whole tool bar whose content is not shown (`affordances.toolbar.shown-only-with-its-content`). *Built:* the Reader bar's Magnifier, Loupe, Edit, Annotate; the Workflow bar's Run. *Not built:* the lists "Hidden where the rule says disabled-with-a-reason" and "Disabled with no reason"; the segment tools' Delete and Join (the pane head). *Tests:* `DisabledReasonTests` (each listed control's reason as a pure function of its state; never empty while disabled). *Built:* What to Show, Clear Filter, the Items trash and Show Folder As give a reason.
- `affordances.look.icon-only-has-a-tooltip-everywhere` — **[PARTIAL]** (#1954, #7111; owner 2026-11-28) app. An icon-only control has a tooltip and an accessibility label in every surface, not only in a toolbar: a pane head, a bar, a pill, a popover, an Inspector row, a sheet. *Built:* toolbars (`scripts/check_tooltips.py`). *Not built:* the nine sites under "Icon-only buttons with no tooltip". *Tests:* `scripts/check_tooltips.py` widened to every file under `Views/` with a shrink-only baseline (to write).

### C. Every state has a label

- `affordances.states.every-state-is-labelled` — **[GAP]** (#7111; owner 2026-11-28) app. A toggle or a control with states shows which state it is in by its glyph or its text, never by tint alone, and its tooltip and accessibility value name that state and what a click does. The first state has a label like the rest. *Not built:* the seven sites under "Unlabelled toggles and cyclers". *Tests:* `check_toggle_state_labels`, a guard script (`affordances.guard.every-state-has-a-label`), `StateLabelTests` (to write: for each control in the list, a distinct glyph or title and a distinct tooltip per state).
- `affordances.states.cycle-returns-to-start` — **[GAP]** (#7111; owner 2026-11-28) app. A control that steps through states on a click reaches every state it can show and returns to its first state after the last; no state can be shown that a click cannot reach, and none is a dead end. Today a research task's status can be blocked or cancelled and no click reaches either (`Views/Chat/Research/ResearchTasksPane+Actions.swift:77-84`). *Tests:* `CyclerTests` (to write: for each cycler, the click table visits every case of its enum once and returns to the first).
- `affordances.states.three-or-more-is-a-pop-up` — **[GAP]** (#7111; owner 2026-11-28; Q8) app. A control with three or more states is a pop-up menu button that shows the current value and lists every state; click-to-cycle stays only where every state is labelled on the control and the cycle returns to its start. The annotation check mark (`Models/AnnotationCheckCycle.swift:9-14`) and the research task status become pop-ups. *Tests:* `CyclerTests` (to write: no cycler has three or more cases without the per-state label).

### D. No gesture without a twin

- `affordances.gestures.have-a-visible-twin` — **[GAP]** (#7111; owner 2026-11-28) app. Every gesture with a modifier, every double-click, every press-and-hold and every hover that does something has a visible twin: a menu-bar item, a context-menu item or a control that does the same and, where the gesture is a chord or a modifier, shows it. The gesture stays as the fast path. *Not built:* the nine under "Hidden gestures" (Expand All and Collapse All for the ⌥-click on a chevron; Grow and Shrink Edges; Remove Point; Park the Loupe; the canvas's marquee, link-drag and pan; Open Step on a chain chip; a node's context menu; a component's children; a statement's provenance). *Tests:* `GestureTwinTests` (to write: a table of gesture to menu title; each title is mounted), `scripts/check_touch_reachable_actions.py` (existing: a double-click has another route).

### E. Density, one idiom in three panes

- `affordances.density.one-component` — **[GAP]** (#4856, #7111; owner 2026-11-28, settled: the Reader and the canvas get the same density and affordances) app. One component (`DensityBar`) draws the toggle group and the value buttons for the Reader (`reader.density.*`), the segment outline (`segment-editor.density.*`) and the canvas (`affordances.density.canvas-bar`). A toggle is a small glyph button, filled when on and outlined when off; a value button shows its value and opens a menu; both follow `panes.chrome.bar-buttons-hover-bezel`. A value button that is a `Menu` sizes its glyph by symbol configuration, never by `.frame` (the code comments `menu-label-drops-frame-modifiers`). *Tests:* `DensityBarInventoryTests` (to write).
- `affordances.density.canvas-bar` — **[GAP]** (#7110, #7111; owner 2026-11-28; Q9) app. The canvas's bottom bar has, on the left, show/hide toggles for **Links**, **Sets**, **Proposals** and **Labels** (the things `canvas-organize.md` draws on a board), and on the right **Arrange By** as a value button, **Zoom to Fit** and the zoom percentage as a value button whose menu holds Zoom In, Zoom Out, Actual Size and the fixed steps. The tools of `canvas-organize.toolbar` are in the head. Picking the current arrangement lays the board out again from the bar as it does from the board's menu. *Built:* Arrange By and Colour By as pickers. *Tests:* `CanvasDensityBarTests` (to write: the inventory; each toggle's states; the percentage follows the camera; re-picking the current arrangement lays out again).
- `affordances.canvas.opens-with-every-card-in-view` — **[BROKEN]** (#7110; owner 2026-11-28) app. A folder opened on the canvas shows its cards: the remembered camera is kept only when it shows at least one card WHOLE and the board's cards are laid out; otherwise the canvas fits all cards. When cards finish arriving after the first layout and none is in view, it fits once more. It never opens on empty space while the folder has cards. *Broken:* a folder opened with every icon off-screen (#7110); `CanvasCameraFit.shows` accepts any overlap covering a tenth of the view, and the fit runs once (`2D/CanvasOrtho2DRenderer.swift:209-225`). *Tests:* `CanvasCameraFitTests` (to write or extend: `shows` over cards wholly outside, partly inside, and arriving late; the opening camera as a pure function of the remembered camera and the cards' frames).
- `affordances.canvas.says-what-is-off-screen` — **[GAP]** (#7110; owner 2026-11-28) app. While any card of the board is outside the view, the bar shows "N cards off-screen" as a button that fits them; with every card in view it shows nothing. *Tests:* `CanvasCameraFitTests` (to write: the count as a pure function of the camera and the frames).
- `affordances.canvas.verbs-in-the-menu-bar` — **[GAP]** (#7111; owner 2026-11-28) app. The canvas's verbs are in the menu bar: New Note (File › New), Arrange By ▸, Zoom In, Zoom Out, Actual Size, Zoom to Card (View), Make Bigger, Make Smaller, Normal Size (Edit, on the selected cards), each disabled with its reason off the canvas. *Built:* Zoom to Fit, Jump Back, Jump Forward. *Tests:* `CanvasMenuCommandsTests` (to write: every `CanvasMenuItem` case is mounted in the menu bar).

### F. A failed or refused action shows an alert (settled 2026-11-28)

- `affordances.failure.alert-names-what-and-why` — **[PARTIAL]** (#7109; owner 2026-11-28, settled) app. When an action a person started (delete, rename, move, duplicate, create, import, export, run, stop, retry, an attribute change, a drop) fails or the engine refuses it, an alert on that window says what failed, on what, and why, in the engine's words where it gave any, with a fix button where a fix exists ("Grant Access…", "Show in Finder", "Try Again" only when it retries) and a dismiss. Never silent; never only a strip that dismisses itself, a caption, an inline string, a status line or a log. The strip, the caption and Activity's row may ALSO carry it. *Built:* `FailureAlertPrompt` and `.failureAlert` for sharing, pairing and the credit pause; "Drop Failed"; the export and run-refusal alerts. *Not built:* every path under "Failures that do not reach an alert". *Tests:* `FailureAlertCoverageTests` (to write: each action's failure branch sets a `FailureAlertPrompt` naming the action and the object), `check_action_failure_reaches_alert`, a guard script (`affordances.guard.failure-reaches-an-alert`).
- `affordances.failure.one-presenter` — **[GAP]** (#7109; owner 2026-11-28) app. One presenter shows every action failure: `FailureAlertPrompt` through `.failureAlert`, mounted once per window, reachable from every view and store by the window's state. `ErrorService.reportError`, `ExportPresentation.showError`, `RunRefusalAlert`, `CloudRefusalAlert` and the per-view `.alert(` strings route to it. A Retry button retries or is not shown (`ErrorService`'s only clears the alert). `documentStore.error`, which no view reads, goes. *Tests:* `FailureAlertCoverageTests` (to write: one `.failureAlert` per window scene; no second presenter type mounted).
- `affordances.failure.delete-order-alerts` — **[OK]** (#7109; owner 2026-11-28) app. Deleting a layout order that fails shows the alert: "The order could not be deleted", the engine's reason, and the order's name; a missing service is a failure too, not a silent return; after a delete the list is re-read and a failed re-read is reported, so a deleted order is never left listed. The same for the Inspector's Delete Pass. *Broken:* `ROP:114` returns with no word, `ROP:119-121` writes a caption under the picker, `ROP:117` discards the re-read's failure; `IMS:139-149` the same. *Tests:* `fichero/Tests/Unit/general/Models/ReadingOrder/DeleteOrderFailureTests.swift` (each of the three branches sets the prompt; the list after a failed re-read). *Built:* 2026-11-28, `OrderDeletion.run`; the three branches and the Inspector's Delete Pass return the alert.
- `affordances.failure.offered-drop-that-fails-alerts` — **[PARTIAL]** (#4568, #7109; owner 2026-11-28) app. A drop the app OFFERED (the target lit, the cursor showed move, copy or link) and then could not carry out is an alert naming what was dropped, where, and why. A drop the app does not offer shows the system's "no" cursor, lights nothing and says nothing (`sidebar.drop-on-content-pane-silent` is this case). No target accepts a payload and then drops it without a word. *Built:* file and document drops reach "Drop Failed". *Not built:* an entity onto a workspace and an artifact promoted (log only, `Views/Sidebar/ItemRow/SidebarItemRow+Drop.swift:135,182`, `Views/Library/ViewModes/LibraryView+CellDrop.swift:172,211`); the chat accepts every payload and keeps documents only (`Views/Chat/ChatView+Extensions.swift:152-168`); a citation drop returns false with no highlight (`Views/Inspector/Knowledge/Citations/CitationsInspectorPane.swift:99-104`); a refused outline drop of another level (`ROM:67-70`). *Tests:* `OfferedDropTests` (to write: for each target, the payloads it validates equal the payloads it performs; a failed perform sets the prompt).
- `affordances.failure.late-run-failure-is-told` — **[GAP]** (#6437, #7109; owner 2026-11-28; Q7) app. A run that fails after it started is told to the person: an alert on the window that started it while that window is open, otherwise a system notification that opens Activity at the failed row. Activity's red row is the record, never the only sign. *Tests:* `RunFailureNoticeTests` (to write: the notice's route as a pure function of whether the starting window is open).
- `affordances.failure.no-silent-catch` — **[OK]** (#7109; owner 2026-11-28) repo. No `catch` block in a view is empty or holds a comment only. *Built:* `scripts/check_no_silent_catch_in_views.py`, whose per-file allowance is empty: the six (a node's class, a note's delete, a statement's delete, an entity digest's search, the Items outline's rollup, a workflow diagram) each set a `FailureAlertPrompt` shown by `.failureAlert`. *Tests:* `fichero-server/tests/unit/scripts/test_check_no_silent_catch_in_views_7109.py`.

### G. One home per control; a tool bar only with its content

- `affordances.one-home.no-control-twice-in-a-pane` — **[GAP]** (#7111; owner 2026-11-28) app. A pane draws a control once. Two exceptions, and no other: a control and its own twin inside a menu (the pane menu's View As ▸ beside the head's picker), and an empty state's one button for the verb that fills it. A second button for the same verb at the other end of a list, and two names for one verb in one pane, are defects: the Inspector's Delete This Order… beside Delete Pass; the workflow toolbar's Import, Export and Run beside the same three in its "…" menu when both are visible. Two different verbs never share a glyph in one bar (`doc.on.doc` for Duplicate to Edit and Run on Documents, `WT:52,138`). *Tests:* `OneHomePerControlTests` (to write: per pane, the titles of its mounted buttons are unique outside menus; per bar, a glyph names one verb).
- `affordances.one-home.select-is-not-drawn-as-move` — **[GAP]** (#7111; owner 2026-11-28; Q10) app. The order picker's Previous and Next in Order (`ROP:62-67`) step the SELECTION through the order. With the move buttons gone they are the outline's only up-and-down pair; they are removed with them, since ↑ and ↓ already select (`source.editor.order-list-selection-shows-everywhere`), or, if kept, they carry a label and a glyph that cannot be read as moving a row. *Tests:* `OrderListHasNoMoveButtonsTests` (to write, shared with `segment-editor.outline.no-move-buttons`).
- `affordances.toolbar.shown-only-with-its-content` — **[PARTIAL]** (#7111; owner 2026-11-28, settled) app. A tool bar, a tool group in a pane head and a head's tool toggle exist only while their pane shows the content they act on; otherwise they are REMOVED, not disabled, and the bar's other groups close up. Their commands stay in the menu bar, disabled, with the reason. What the pane shows decides, never a window-wide flag: a page's tools go when the pane turns to a folder, and what a page published to the head (`canEditSegments`, the modes) is cleared when the pane stops showing that page. *Built:* the Markup bar (see `affordances.toolbar.markup-only-on-a-page`). *Not built:* the Preview head's page arrows, loupe, magnifier, published modes and Shape button (the pane head, `PaneHead/**`, is not in this step); the other rows marked GAP under "Tool bars shown where they cannot act". *Tests:* `ToolbarFollowsContentTests` (the Markup bar as a function of whether Source shows a page).
- `affordances.toolbar.markup-only-on-a-page` — **[PARTIAL]** (#7111; owner 2026-11-28, settled) app. The Markup toolbar appears only when Source shows a page. In Source's folder views (Canvas, List, Icons, Table) the bar and its toggle are removed, and View › Markup Toolbar stays in the menu bar, disabled, saying "Markup needs a page: open one in Source". The person's choice to show it is kept and returns with the next page. *Built:* the bar and its toggle are drawn only while Source shows a page (`ToolbarFollowsContent`; `showAnnotationBar` is kept as the choice). *Not built:* the View › Markup Toolbar menu item and its disabled reason. *Tests:* `ToolbarFollowsContentTests` (Markup's presence per content kind; the choice survives a folder).
- `affordances.toolbar.no-empty-menu` — **[PARTIAL]** (#4856, #7111; owner 2026-11-28) app. A menu button whose menu has nothing to offer is not shown: the Reader's Filter with its one row "No filters yet", the Items overflow's Sort and Row Attributes on Entities and Claims, the Activity bar's filter over Graph and over Recipes' Visual. The filter stays over the Visual timeline of the other tabs, because the timeline draws the filtered rows and a filter in effect must show and clear. *Tests:* `ToolbarFollowsContentTests` (the Items overflow and the Activity filter per content kind). *Built:* the Reader's Filter was already removed (#7101); the Items overflow's Sort and Row Attributes are drawn over documents only; the Activity filter is drawn only where the centre shows filtered rows (the Table, the Visual timeline), and its bar keeps the notice.

### H. Empty space is the container; the path is a place to act (settled 2026-11-28)

- `affordances.context.empty-space-is-the-container` — **[GAP]** (#7111; owner 2026-11-28, settled: the Finder convention) app. A right-click on empty space in a list or a canvas shows the context menu of the CONTAINER being shown, never nothing, never a row's menu with its items disabled, and never a stand-in: Items → the current folder; Source's canvas → the page; the segment outline → the page, or the region opened as its root (`segment-editor.outline.empty-space-is-the-page`); the sidebar → the project; the workflow list → the workflows of the project; the Activity table → the run list; Notes, Entities, Claims → that list; the Models window → the models; the Trash → the Trash. A click inside the selection acts on the selection and a click on an unselected row on that row (the clicked-target rule); empty space is the third case. *Built:* the sidebar and the Trash. *Not built:* 14 of 16 surfaces ("Right-click on empty space, list by list"). *Tests:* `EmptySpaceMenuTests` (to write: for each surface, the menu for "no row clicked" is the container's table and is not empty; the outline's and the Activity table's are not the row's).
- `affordances.context.items-empty-space-menu` — **[GAP]** (#7111; owner 2026-11-28, settled) app. In the Items pane, in every view (List, Icons, Columns, Table, Canvas), empty space shows the current folder's menu, in this order: **New Folder**, **New Item / Import…**, **Paste**, **Run Recipe…**, **Sort ▸**, **View As ▸**, **Show Metadata**, **Get Info**. On the Canvas the board's own verbs (New Note, Arrange By ▸, Zoom to Fit, Actual Size) follow under a divider. Paste is disabled with its reason while the clipboard holds nothing the folder takes. A smart folder's empty space omits New Folder and Import and offers Edit Search…. *Built:* Import Files… in an empty folder and the Icons grid's gutter. *Tests:* `EmptySpaceMenuTests` (to write: the eight titles in order for each of the five views; the canvas's additions; the smart folder's variant).
- `affordances.path.component-has-the-containers-menu` — **[GAP]** (#5633, #7111; owner 2026-11-28, settled) app. A right-click on a component of a pane head's path shows THAT container's context menu: the same menu as empty space in a view of it and as its sidebar row (a folder's, a project's, a document's, a page's). A click still navigates (`panes.chrome.breadcrumb-opens-like-the-sidebar`). The list of other open projects moves to the first component's own menu, under Switch Project ▸. *Built:* one menu for the whole path that lists places to go (`PH:230-260`). *Tests:* `PathComponentMenuTests` (to write: the menu of component i equals the container menu of node i; the click's action is unchanged).
- `affordances.path.component-shows-icon-and-name` — **[PARTIAL]** (#5633, #7111; owner 2026-11-28, settled) app. Each path component shows its icon before its name: the SAME icon the sidebar shows for that node (project, folder, smart folder, document, page), so each level says what it is and reads as clickable. *Built:* an icon per kind (`PH:374-381`, `PaneCrumb.swift:23-30`). *Not built:* a smart folder's own icon; a test that the icon is the sidebar's for the same node. *Tests:* `PathComponentIconTests` (to write: for every node kind, the crumb's symbol equals the sidebar row's).
- `affordances.path.narrow-collapses-middle-to-icons` — **[PARTIAL]** (#5633, #7111; owner 2026-11-28, settled) app. When the head is too narrow for the full path the MIDDLE components collapse to their icons first, the first and the last keeping their names; then the steps the code already takes. A component shown as an icon alone keeps its click, its right-click menu, its tooltip (its name) and its drag. *Built:* six steps (`PH:214-227`), of which the second turns every folder above the last into an icon, the first included, and the icon-only form drops the hold menu and the drag (`PH:284-295`). *Tests:* `PathCollapseTests` (to write: the form chosen as a pure function of the width and the names; an icon-only component keeps its four behaviours).
- `affordances.path.hold-menu-has-a-twin` — **[GAP]** (#7111; owner 2026-11-28) app. A component's children, today a press-and-hold said only in a tooltip (`PH:391-417`), are also the last item group of its context menu (Go To ▸), so the gesture has a twin (`affordances.gestures.have-a-visible-twin`). *Tests:* `PathComponentMenuTests` (to write).

### I. Drag and drop says what it will do

- `affordances.drag.offered-drop-lights-and-delivers` — **[PARTIAL]** (#4568, #7111; owner 2026-11-28) app. Every drop target lights while a payload it takes is over it and shows the operation in the cursor (move, copy, alias, link); it lights for nothing it will not carry out. *Not built:* a tool or a document over the workflow canvas (`Views/Workflow/Canvas/WorkflowCanvasView.swift:177`, `Views/Workflow/Nodes/NodeConfigs/FilesNodeConfig.swift:93`), a citation over its pane; the highlight that sticks (#4568). *Tests:* `OfferedDropTests` (to write).
- `affordances.drag.table-row-is-the-target` — **[GAP]** (#7111; owner 2026-11-28) app. In the Items Table a folder's whole ROW takes a drop, as its row does in List; today only its Name cell does (`Views/Library/ViewModes/Table/LibraryView+TableColumns.swift:229`). *Tests:* `LibraryDropTargetTests` (to write: the drop frame per view mode).
- `affordances.drag.every-drag-has-a-command` — **[GAP]** (#7111; owner 2026-11-28) app. Nothing can be done only by dragging: Move To… (items, folders, pages), Move Into ▸ and Lift Out (segments, already in the row's menu) and Link To… (canvas cards) are commands with the same effect as the drag, in the menu bar and the context menu. *Not built:* Move To… and a page's reorder (the matrix's move and reorder rows). *Tests:* `CommandMatrixTests` (to write: a verb whose DD cell is filled has a filled MB cell).

### J. Source and the editors (owner 2026-12-01)

One line per surface and rule, from the tables under "Source and the editors, control by control";
R1 to R6 are defined there. A rule with no failing control on a surface has no line. A line whose look
is a question under "For the owner: Source and the editors" holds that question's pick. "file: A<n>"
is the issue still to file.

**The Source view**

- `affordances.source.controls-are-drawn-as-controls` — **[GAP]** (#5435, #7111; owner 2026-12-01; file: A42; Q14) app. Every button of the Source view is drawn as a control: the head's and the bottom bar's buttons wear the bar-button look (`panes.chrome.bar-buttons-hover-bezel`), and the controls that float over the image (the zoom pill, the magnifier strip's lock, minus and plus) show a faint shape at rest, since a hover-only bezel over a photograph cannot be seen until the pointer is on it. A pop-up shows its chevron. What is dragged shows a handle and a cursor: the loupe's rim, the navigator map's view rectangle. A margin note that opens its editor is a button. *Not built:* the nine R1 rows of the Source table. *Tests:* `SourceControlShapeUITests` (to write: each listed control is a button or a pop-up element with a frame of at least 24 points; the loupe rim and the map set a cursor), `AffordanceStyleTests` (to write).
- `affordances.source.unavailable-stays-dimmed-with-a-reason` — **[PARTIAL]** (#4856, #7111; owner 2026-12-01; file: A43) app. A Source control that cannot act now stays in its place, dimmed, and its tooltip says why and what would enable it: Previous Page on the first page ("First page"), Zoom Out at the smallest size, Up to Parent with no parent, Reveal in Finder with the original on another machine, the magnifier on a PDF page. None is removed so that its neighbours shift, and none stays enabled to do nothing. While the page loads, the bar's controls are in place and say "Loading…". The exception stays `affordances.toolbar.shown-only-with-its-content`: a page's tools are removed when the pane shows a folder. *Built:* the bottom bar's Magnifier, Loupe, Edit and Annotate give a reason. *Not built:* the ten R2 rows of the Source table. *Tests:* `SourceDisabledReasonTests` (to write: for each listed control, its reason as a pure function of the page's state, never empty while it is dimmed; the head's controls keep their order whatever is available).
- `affordances.source.page-menu-and-commands` — **[PARTIAL]** (#6435, #7111; owner 2026-12-01; file: A44; Q21) app. A right-click on the page always opens ONE page menu, in groups: the segment verbs when a segment is under the pointer or selected, then Zoom (In, Out, to Fit, Actual Size), Loupe and Magnifier with Move Loupe Here and Remove Loupe, Rendition ▸, Pass Shown ▸, Previous Page and Next Page, Reload Page, Full Screen. A parked loupe never takes the right-click. Each of these is also a menu-bar item where `menus-and-commands.md` files it, with a chord when it is frequent: Previous / Next Page, Rendition ▸ with Next and Previous, Pass Shown ▸, Show Zoom Controls (⌥⌘E), Show Navigator Map, Magnifier Position ▸, Reload Page, Enhance, Clean Up the Folder, Edit Note, Open with Default App, Download a Copy. ⌘F puts the cursor in the focused pane's find field. A PDF page publishes its zoom actions, so the menu's Zoom items work on it. *Built:* Zoom, Loupe, Magnifier and Focus items in the menu bar (`App/Menus/ImagePreviewMenuCommands.swift`); the head's rendition and pass menus. *Not built:* the sixteen R3 rows of the Source table. *Tests:* `SourcePageMenuTests` (to write: the page menu's titles in order, for a click on a segment and on bare page, with and without a parked loupe), `SourceEntryPointsUITests` (to write: each command is found by Help › Search and in the page's right-click menu).
- `affordances.source.values-carry-labels` — **[PARTIAL]** (#7111; owner 2026-12-01; file: A45; Q20) app. A number or a name in the Source's chrome says what it counts: "Page 3 of 12" on a PDF and "Item 3 of 12" among siblings, never a bare "3/12"; "Rendition: Original" beside the pass's title; the magnifier strip's size names its axis; the loupe's slider, the navigator map and a note mark have a tooltip and an accessibility label; an entry's view names its rung (region, page, spread). *Built:* the zoom percentage and the strip's magnification read as values. *Not built:* the six R4 rows of the Source table. *Tests:* `SourceLabelsTests` (to write: each label as a pure function of the page list, the rendition list and the strip's axis), `SourceEntryPointsUITests` (to write: the labels are on screen).
- `affordances.source.toggles-name-their-state` — **[PARTIAL]** (#7111; owner 2026-12-01; file: A45; Q15) app. Each Source toggle (the zoom controls, the loupe, the magnifier, text boxes, a bar group's open and closed) shows its state by its glyph, filled when on, never by tint alone, and its tooltip names the state and what a click does ("The loupe is on. Click to hide it"). This is `affordances.states.every-state-is-labelled` on this surface. *Built:* the loupe's lock, Edit and Pin name their state. *Not built:* the three R5 rows of the Source table. *Tests:* `SourceToggleStateTests` (to write: for each toggle a distinct glyph and a distinct tooltip per state).
- `affordances.source.one-glyph-one-key-one-job` — **[GAP]** (#7111; owner 2026-12-01; file: A46; Q22) app. On the Source view one glyph names one verb (Zoom In is not also "show the zoom controls"; Zoom to Fit is not the Full Screen glyph; the magnifier's toggle is not its position menu; the pass's glyph is not Clean Up the Folder), and one key or gesture does one thing: ← and → pan a zoomed page and do nothing else, page and rendition steps have their own chords; a right-click opens the page menu whatever the loupe is doing; Retry is titled Grant Access… when access is what is missing; a pane has one pin; the strip's plus and the menu's Magnifier Zoom In stop at the same limit; a tooltip never names a key the code does not take. *Not built:* the thirteen R6 rows of the Source table. *Tests:* `SourceGlyphTableTests` (to write: a table of glyph to verb for the pane; each glyph appears for one verb), `SourceKeyRoutingTests` (to write: what an arrow key and a right-click do, as a pure function of zoom, tool and loupe).

**The segment editor**

- `affordances.editor.tools-and-handles-are-drawn` — **[GAP]** (#5435, #6413, #7111; owner 2026-12-01; file: A47; Q14, Q16) app. Every tool of the segment row is a bar button with its label (`source.editor.labelled-shape-tools`). On the image, whatever a press would move or resize shows it before the press: handles on the selection's frame whenever an edge can be grabbed, for one box or several; a move cursor over a selected box, a resize cursor over an edge, a cursor of its own for each armed tool (Knife, Marker, Order, the brushes); a grab handle on a cut mark; a hover look on a drawn box's badge. While a shape is being drawn, a hint by the first point says how to finish and how to cancel, for a baseline as for a polygon. *Not built:* the seven R1 rows of the editor table. *Tests:* `SegmentToolRowUITests` (to write: each tool is a button with a label and a frame), `SegmentHandleCursorTests` (to write: the handles drawn and the cursor chosen as a pure function of the mode, the selection and the armed tool).
- `affordances.editor.unavailable-verb-says-why` — **[PARTIAL]** (#4856, #6413, #7111; owner 2026-12-01; file: A49) app. A segment verb that cannot act is dimmed with its reason, in the tool row and in Edit › Segments ▸: Delete ("Select a segment to delete it"), Join ("Select two or more segments"), Simplify, Paste, Split Line at Point, Add Line, Change Kind, Make Region from Lines, Add Baseline, Cut Words, the cut levels, Join Broken Words, Select All and Duplicate each say what they need. Ungroup Region is dimmed unless a region is selected. *Built:* Redraw Outline from Baseline and the line verbs give a reason line. *Not built:* the four R2 rows of the editor table. *Tests:* `SegmentMenuReasonTests` (to write: each item's reason as a pure function of the selection; never empty while the item is dimmed).
- `affordances.editor.every-tool-and-gesture-is-a-command` — **[PARTIAL]** (#6413, #6435, #7111; owner 2026-12-01; file: A48) app. Nothing in the segment editor is reached only by a tool button, a modifier or a bare key. Edit › Segments ▸ Tool ▸ lists every tool with its chord and its bare key (Select, Region, Polygon, Baseline, New Line, Split, Marker, Order, Select Brush, Line Brush, Lasso), and the page menu holds the same list. A point has Add Point Here, Remove Point and Nudge ▸; an edge has Grow Edge ▸ and Shrink Edge ▸; a segment has Move ▸ and Move Into ▸; a cut has Remove Cut; a box has Edit Text…, Open and Zoom to Segment; the selection has Select Next and Previous Segment; a drawing has Finish and Cancel. The page menu and Edit › Segments ▸ render ONE menu body, so neither has a verb the other lacks (`source.editor.segment-verbs-are-the-same-everywhere`). *Built:* thirty verbs in Edit › Segments ▸ (`App/Menus/FocusedCommands/SegmentMenuCommands.swift`). *Not built:* the twelve R3 rows of the editor table. *Tests:* `SegmentToolCommandsTests` (to write: every tool and every listed gesture maps to a mounted menu title; the page menu's titles equal the submenu's for the same selection), `SegmentEditorEntryPointsUITests` (to write: each is found by Help › Search and in the page's right-click menu).
- `affordances.editor.labels-match` — **[PARTIAL]** (#6413, #7111; owner 2026-12-01; file: A49) app. A count is shown only when it says something ("Delete", "Delete 3", never "Delete 0"); a tooltip shows the chord the menu binds (Join is ⌥⌘J); one thing has one name in the tool row, the menu bar and the page menu (segments are not "regions" in one and "segments" in another; the mode is not "Edit Shape" in the menu and Segments in the head; drawn boxes are not "selections"); the Makes pop-up reads "Makes: Line"; an armed brush shows its size. *Built:* Join and Delete are titled by what is selected in the menu bar and the outline. *Not built:* the seven R4 rows of the editor table. *Tests:* `SegmentVerbTitlesTests` (to write: a table of verb to title per surface, equal across surfaces; a tooltip's chord equals the menu item's).
- `affordances.editor.armed-tool-shows-and-returns-to-select` — **[GAP]** (#6413, #7111; owner 2026-12-01; file: A47; Q15) app. The armed tool is shown by a selected look on its button and by the cursor on the page, not by tint alone, and its tooltip says it is armed and that a second click or Esc puts it down. Putting any tool down returns to Select: there is never "no tool". A context-menu item that starts drawing arms the Region tool, so the row shows it. This is `segment-editor.one-active-tool` made visible. *Not built:* the four R5 rows of the editor table. *Tests:* `SegmentToolCycleTests` (to write: from every tool, a second click and Esc both give Select; exactly one tool is lit for every state).
- `affordances.editor.one-key-one-outcome` — **[GAP]** (#6413, #7111; owner 2026-12-01; file: A50; Q22, Q23) app. In the segment editor Esc cancels what is in progress and never commits: it abandons a drawing, discards an unfinished Order run, or puts the tool down, in that order, and the hint by the pointer says which. Edit › Delete's title names what ⌫ will remove (Remove Point, Remove Cut, Delete 3 Segments). A button makes what its label says: Region makes a region, Baseline a baseline, and what a Marker stroke or an ⌥-drag makes is the Makes level, shown on the row. Split Line at Point cuts at a marked point. One verb has one item: one Change Kind ▸, one Join. A glyph names one verb (the Split tool is not scissors beside three Cut items). *Not built:* the twelve R6 rows of the editor table. *Tests:* `SegmentEscapeAndDeleteTests` (to write: what Esc and ⌫ do as a pure function of the editor's state; Esc never calls the order's commit), `SegmentVerbTitlesTests` (to write: no title appears twice in one menu).

**The Reader and the line editor**

- `affordances.reader.controls-are-drawn-as-controls` — **[GAP]** (#5435, #7111; owner 2026-12-01; file: A52; Q14) app. In the Reader a line's picture that reveals the line has a hover outline and a pointing cursor; a line's editable words show a field's outline on hover and on focus; the find bar's arrows and the table's save chip are bar buttons; a doubtful word and its box on the image are buttons with a hover look; Correct This Line's zoom buttons have a shape and a tooltip. A button whose menu has nothing to choose is not drawn (`affordances.toolbar.no-empty-menu`). *Not built:* the six R1 rows of the Reader table. *Tests:* `ReaderControlShapeUITests` (to write: each listed control is a button or a text field element with a frame; hovering a line's words shows the outline).
- `affordances.reader.unavailable-stays-dimmed-with-a-reason` — **[PARTIAL]** (#4856, #7111; owner 2026-12-01; file: A52) app. A Reader control that cannot act says why: the find arrows with no match ("No matches"), Save with unchanged words ("Change the words to save"), Edit / Done while saving, and in the menu bar Reader Lens ▸, Next and Previous Doubtful Word and Zoom each carry a reason line. A line's Save and Revert are in place from the start, dimmed until the words change. Save never closes a sheet having recorded nothing. *Built:* the line verbs and Highlight give a reason. *Not built:* the six R2 rows of the Reader table. *Tests:* `ReaderDisabledReasonTests` (to write: each listed control's reason as a pure function of the find state, the edit state and the lens).
- `affordances.reader.line-edit-is-commands` — **[PARTIAL]** (#6435, #6476, #7111; owner 2026-12-01; file: A51) app. Everything the line editor does by a key is also an item of Edit › Segments ▸ and of the line's context menu, in the Lines lens and in the Page lens: Save Reading (⌘S), Revert (Esc), Split Line at Caret (Return), Join with Previous Line (⌫ at the start), Move ▸ with its chords, Show in Preview, Correct This Line… and Delete Lines with a chord each. The transcript of the Page lens has a context menu with these. Find, Find Next and Find Previous reach the focused pane's field. Pass Shown ▸, Accept All Readings, Show Tries, Save Table as CSV, Compare With ▸, Show Variants, Show All Line Versions, the Annotate verbs, Transcription Font ▸, Other Readings ▸ and the text readouts are in the menu bar and in the pane's menu both. *Built:* Correct This Line…, Delete Lines, Move ▸, Show in Preview, Open and Create Named Order in Edit › Segments ▸; Reader Lens ▸ and the doubtful-word steps in Page. *Not built:* the twelve R3 rows of the Reader table. *Tests:* `ReaderLineEditCommandsTests` (to write: the Reader publishes save, revert, split, join, move and reveal in its line-verbs target; each key maps to a mounted title), `ReaderEntryPointsUITests` (to write: each is found by Help › Search and in a line's right-click menu, in both lenses).
- `affordances.reader.says-which-reading` — **[PARTIAL]** (#7111; owner 2026-12-01; file: A53; Q20) app. Text the Reader shows or offers for editing says whose it is: the Content pane's caption and Correct This Line's field name the reading (the reader, the pass, "edited by hand"); a line with several versions shows their count beside its triangle; a doubtful word's agreement is in its tooltip and a legend, not in its tint alone; the Reader's zoom percentage is in its bar. *Built:* a line's caption in the Lines lens (who and at what level) and the pass's title in the head. *Not built:* the five R4 rows of the Reader table. *Tests:* `ReaderLabelsTests` (to write: each label as a pure function of the reading shown).
- `affordances.reader.menus-check-the-state-in-use` — **[GAP]** (#7111; owner 2026-12-01; file: A53) app. A Reader menu that sets a state marks the state in use, the default included: Font ▸ checks "Automatic" when no family is chosen (from 2026-12-13 the Font pop-up is Set Up's, the recipe's and the Inspector's, not a pane's: `source.fonts.set-in-set-up-recipe-and-inspector` in `source/languages-scripts-signs.md` carries the check). *Not built:* the one R5 row of the Reader table. *Tests:* `ReaderMenuStateTests` (to write: exactly one item of the menu is checked for every state of the store).
- `affordances.reader.edit-shows-commit-and-cancel` — **[GAP]** (#6476, #7111; owner 2026-12-01; file: A53; Q19) app. While a line's words differ from what is saved, the line shows it: a mark on the line ("Edited", then "Saving…", then "Saved") with Revert beside it, in the Page lens as in the Lines lens. The Content pane's edit has Cancel beside Done. A Return that splits a line, and a ⌫ that joins two, say so in the same place, with Undo. A click on a line's picture does one thing, and what a modifier adds is in its tooltip and in the menu. The find field wears a magnifying glass, not the filter's glyph. Zoom to Fit is dimmed where it would do what Actual Size does. *Not built:* the six R6 rows of the Reader table. *Tests:* `ReaderEditStateTests` (to write: the mark as a pure function of the editor's state; Cancel restores the text; a split and a join each post the notice).
- `affordances.reader.a-typed-line-is-never-lost` — **[GAP]** (#6476, #7111; UX review 2026-12-10; file: U2 of `reviews/2026-12-10-ux-review-first-pass.md`; Q27) app. Words a person typed into a line and did not yet save are never dropped without a word. Leaving the line saves it if it changed: Return, Tab, a click elsewhere, another line selected, the pane showing another page or another kind, the window closing, the app quitting. A save that fails keeps the typed words in the field and shows the failure alert (`affordances.failure.alert-names-what-and-why`); the window does not close over a failed save without asking. Acceptance: type in line 4 of the Lines lens and close the window, reopen it, and line 4 shows the typed words as the person's reading; the same after selecting line 5 and after switching the pane to another page. *Not built:* the Lines row keeps a draft only while its view lives and saves on Return or Save (`Views/Reader/Page/Lines/ReaderLinesView.swift:296-303,353-362`, `Models/ReaderLines.swift:115-199`); the Inspector's Edit… drops its draft when the selection changes (`Views/Inspector/Source/SegmentInspectorView.swift:186-191`) and goes with `affordances.inspector.offers-actions-never-edits`. *Tests:* `ReaderLineLeaveSavesTests` (to write: the editor's commit as a pure function of each leaving event; a failed commit keeps the draft and sets the failure prompt).
- `affordances.reader.one-saving-rule-for-a-line` — **[GAP]** (#6476, #6435, #7111; UX review 2026-12-10; file: U3 of `reviews/2026-12-10-ux-review-first-pass.md`; Q27, Q28) app. A line's words are edited by one rule wherever they are typed, the Lines row and the served page alike: Return saves the line if it changed and puts the caret in the next line's field, Tab the same and ⇧Tab the previous line's; ⌥Return breaks the line inside the field; Esc puts back what was saved and leaves the field; two seconds after typing stops the line saves by itself; with the focus outside a field ⌘Z takes back one save, one line per ⌘Z. There is no Save button; the mark of `affordances.reader.edit-shows-commit-and-cancel` says where the line stands. One editor remains: Correct This Line… selects the line's field in the Reader, and its sheet and route are deleted (Q28's pick). Acceptance: with the caret in line 4, type, press Return, type, press Return: lines 4 and 5 each hold a person's reading and the caret is in line 6; Esc in a changed line shows the saved words again; ⌘Z twice restores both lines. *Built (2026-12-10, `source.editor.reading-edit-autosaves`):* no Save or Revert button in the Lines row, the popover or the Inspector; typing autosaves and Esc puts back the saved words. *Not built:* in the Lines row Return saves and stays and Tab does nothing; Correct This Line… has no ⌘Z (`Views/Segments/CorrectThisLine.swift:9-10`). *Tests:* `ReaderLineKeysTests` (to write: each key's outcome as a pure function of the field's state; the next and previous line from the order followed), `ReaderEntryPointsUITests` (to write: Return in a line moves the focus to the next line's field).

**The Segments pane and its bar**

- `affordances.segments.rows-are-drawn-as-controls` — **[GAP]** (#5435, #7111; owner 2026-12-01; file: A55; Q14) app. In the Segments pane a row that opens something on a click is drawn as the row that opens (a trailing chevron, a hover background): a gathered row, the page row. A row's name is renamed from its menu and by Return; the slow second click stays as the fast path and every row's tooltip says so. *Not built:* the three R1 rows of the Segments table. *Tests:* `SegmentsControlShapeUITests` (to write: a gathered row and the page row are buttons with a chevron; Rename is in a row's menu).
- `affordances.segments.unavailable-stays-dimmed-with-a-reason` — **[PARTIAL]** (#4856, #7111; owner 2026-12-01; file: A55) app. In the Segments pane nothing answers a press with silence: a control that needs a selection is dimmed until there is one and says so; a row's Delete says why it is dimmed; while a filter is on, the disclosure triangles are dimmed ("Open while a filter is on") and a refused Tab says "Clear the filter to move rows". *Built:* Clear Filter gives a reason. *Not built:* the four R2 rows of the Segments table. *Tests:* `SegmentsDisabledReasonTests` (to write: each reason as a pure function of the selection and the filter).
- `affordances.segments.keys-and-drags-are-commands` — **[PARTIAL]** (#6435, #6476, #7111; owner 2026-12-01; file: A54) app. Every key and drag of the Segments pane has an item in Edit › Segments ▸ and in the row's menu: Order ▸ (the orders, New Order…, New Flow…, Continue a Flow Here ▸, Delete This Order…), Move ▸ showing its chords, Move Into ▸ and Lift Out (Tab and ⇧Tab), Rename Segment (Return), Change Kind ▸ with Word, Select Page, Enclosing Segment, Review Proposed Matches, Accept Match and Reject Match. Show in Rows ▸, Other Readings ▸ and Clear Filter are in View; ⌘F reaches the pane's filter. The Strip and Grid lenses take the arrow keys and show the list's menu, Show in Preview, Correct This Line… and Delete included. This is `source.editor.order-list-context-menu-and-menu-commands` extended to the whole pane. *Built:* the row's menu and Edit › Segments ▸ share the line verbs and the segment verbs. *Not built:* the thirteen R3 rows of the Segments table. *Tests:* `SegmentsCommandsTests` (to write: each key handler of the outline maps to a mounted title that shows the key; the picture's menu equals the row's), `SegmentsEntryPointsUITests` (to write).
- `affordances.segments.counts-carry-a-noun` — **[GAP]** (#7111; owner 2026-12-01; file: A55; Q20) app. A count in the Segments pane names what it counts: "3 of 12 segments" in the filter bar; a row's confidence reads "42% sure", in text or in its accessibility label. *Not built:* the two R4 rows of the Segments table. *Tests:* `SegmentsLabelsTests` (to write: the count line and the confidence label as pure functions).
- `affordances.segments.filter-shows-when-it-is-on` — **[GAP]** (#7111; owner 2026-12-01; file: A55) app. The filter's glyph is filled while any facet is on and its tooltip names the facets in effect, so a filtered list is never mistaken for the whole page. *Not built:* the one R5 row of the Segments table. *Tests:* `SegmentsFilterStateTests` (to write: the glyph and the tooltip as a pure function of the filter).
- `affordances.segments.one-gesture-one-meaning` — **[GAP]** (#6476, #7111; owner 2026-12-01; file: A55; Q3, Q10) app. In the Segments pane a gesture means one thing in every lens: Return renames and a double-click shows in Preview, in the list, the Strip and the Grid; Esc and the field's ✕ clear the same thing; one modifier set moves a row (Q3); a chevron in the pane is a disclosure and nothing else (Q10); a button that opens a menu shows a pop-up chevron. *Not built:* the six R6 rows of the Segments table. *Tests:* `SegmentsGestureMeaningTests` (to write: the action of Return, of a double-click and of Esc as a pure function of the lens, equal across lenses).

**The Inspector's actions**

- `affordances.inspector.offers-actions-never-edits` — **[GAP]** (#6476, #7111; owner 2026-12-01: the Inspector may offer actions on the selection, never edits shapes or text directly; file: A56; Q18) app. The Inspector holds no editor for a segment's shape or for a line's or a reading's words. Where it edits text today it offers the action instead: "Correct This Line…" opens the one correction sheet for a reading and for a line with no reading; its Order tab selects and reorders rows and does not rename in place (Return and the row's menu run the action). It holds no coordinate field, stepper or slider for a shape, which is so today. Setting an attribute from the form (kind, direction, language, a hand, a mark) is an action on the selection and stays. *Not built:* the four text editors listed under "The Inspector's actions". *Tests:* `InspectorHoldsNoEditorTests` (to write: no view under the Inspector's Source folder mounts a text editor bound to a reading's or a segment's words, a source guard; "Correct This Line…" from the Inspector opens the sheet).
- `affordances.inspector.actions-are-drawn-as-controls` — **[GAP]** (#5435, #7111; owner 2026-12-01; file: A58; Q14) app. An Inspector action is a button with a shape, and what is inert there is not drawn as one: the mark beside the reading that counts is a text badge or is itself the control; a statement row that opens is the row that opens; the corrections menu is a titled pop-up; text shown only to be selected is not an editable field; a button with nothing to choose is not drawn. *Not built:* the five R1 rows of the Inspector table, and the look of its text buttons (Q14). *Tests:* `InspectorControlShapeUITests` (to write: each action is a button or pop-up element with a frame; the counting mark is not a button unless it acts).
- `affordances.inspector.actions-stay-dimmed-with-a-reason` — **[PARTIAL]** (#4856, #7111; owner 2026-12-01; file: A58; Q17) app. The actions the Inspector offers for a selection keep their places: one that cannot act for this selection is dimmed and says why ("Only the reading that counts can be corrected", "The original file is not kept for this pass", "Select the words first"), and a section appears and disappears only with its content, never a single button. *Built:* Mark is dimmed with its reason. *Not built:* the six R2 rows of the Inspector table. *Tests:* `InspectorActionReasonTests` (to write: the actions offered for a selection are the same list whatever can act; each dimmed one has a reason).
- `affordances.inspector.actions-are-commands` — **[GAP]** (#6435, #7111; owner 2026-12-01; file: A57) app. Every action the Inspector offers is also an item of the menu bar and of the context menu of the thing it acts on, so the Inspector is never the only door: Hand ▸ (the hands, Everything in This Hand, Withdraw), Mark ▸, Rights ▸, Link ▸ and Copy Reference under Edit › Segments ▸; View Run, Make This Count and Confirm Reading on a reading; Make Working, Show Original and Delete This Order… on an order; Restore on a version; a statement's corrections on its row. Each Inspector row answers a right-click with its own actions. The Inspector's views are in View › Inspector ▸. *Not built:* the nine R3 rows of the Inspector table. *Tests:* `InspectorActionsAreCommandsTests` (to write: a table of Inspector action to menu title; each title is mounted in a menu-bar body and in a context menu).
- `affordances.inspector.values-carry-labels` — **[GAP]** (#7111; owner 2026-12-01; file: A58; Q20) app. A reading's caption labels its parts ("read by", "step", "by", the date), so a model is not mistaken for a person; "at once" counts the selection by kind; a number at the end of an outline row has its noun. *Not built:* the three R4 rows of the Inspector table. *Tests:* `InspectorLabelsTests` (to write: the caption and the counts as pure functions).
- `affordances.inspector.one-control-one-outcome` — **[GAP]** (#7111; owner 2026-12-01; file: A58) app. In the Inspector a value is shown as text with Change… beside it, never as a placeholder in an empty field; an item that ends in "…" opens something to answer; Link is offered where two segments are selected; the corrections menu does not wear the pane head's overflow glyph; an outline row that goes somewhere is marked; the arrow keys change the page's selection only through the named menu items. *Not built:* the six R6 rows of the Inspector table. *Tests:* `InspectorOutcomeTests` (to write: the form row's shown value; Link's section as a function of the selection count).
- `affordances.inspector.one-form-of-sections` — **[GAP]** (#7111, #4540; UX review 2026-12-10; file: U1 of `reviews/2026-12-10-ux-review-first-pass.md`; Q26) app. Under the Inspector's one row of section icons the Source section is ONE scrolling form of titled sections, for a document, a page, a line and several lines alike: no second row of tabs under the first, no titled box inside the form, and no list that scrolls by itself inside the column. Each section has a disclosure triangle; a section a person closed stays closed for every selection and across launches; a section with nothing in it for the selection is hidden (`source/build-notes-inspector.md`, ruling 2). With several lines selected each section shows what they share, "Multiple Values" where they differ, and counts where it lists ("12 lines: 9 read, 3 with none"); no sentence tells the person to select one line instead. The Order list is a section and takes the column's scroll. Acceptance: with a line selected the column holds one scroll view and one row of tabs; closing Hands, selecting another line and relaunching all leave Hands closed; with twelve lines of two directions selected Direction reads "Multiple Values". *Not built:* a segmented row under Source (`Views/Inspector/Source/SourceSectionView.swift:89-99`), four boxes after the form (`Models/InspectorSegmentLayout.swift:14-19`), the Order list capped at 260 points (`Views/Inspector/Source/SegmentInspectorView.swift:181-184`), and the caption that replaces the boxes for several lines (`:116-120`). *Tests:* `InspectorSectionLayoutTests` (to write: the sections for each selection kind as a pure function; the closed set kept per section id; the shared value or "Multiple Values" per field), `InspectorControlShapeUITests` (to write: one scroll view and one tab row in the column).

**The pane head and its title menu**

- `affordances.pane-menu.head-controls-are-drawn` — **[PARTIAL]** (#5435, #5633, #7111; owner 2026-12-01; file: A60) app. Every control of a pane head is drawn as one: a path component that has children shows a chevron, the narrow head's overflow is a bar pop-up, and inside that overflow every item has a title. *Built:* the pane menu button (icon, name, chevron, the bar's style) and the same list on a right-click of the head. *Not built:* the two R1 rows and the R4 row of the pane-head table. *Tests:* `PaneHeadShapeUITests` (to write: the pane menu, a component with children and the overflow are pop-up elements; no overflow item has an empty title).
- `affordances.pane-menu.dimmed-entry-says-why` — **[GAP]** (#4856, #7111; owner 2026-12-01; file: A60; Q24) app. A pane-menu entry the pane cannot take is dimmed with a reason line under it ("This is the only pane", "A workflow does not split"). An entry that is never enabled in any pane is not in the menu: Follow Focus goes until it is built. The head's ↑ stays in place, dimmed at the top. *Not built:* the four R2 rows of the pane-head table. *Tests:* `PaneMenuReasonTests` (to write: for each pane kind, every dimmed entry has a reason; no entry is dimmed for all kinds).
- `affordances.pane-menu.entries-are-in-the-menu-bar` — **[PARTIAL]** (#6435, #7111; owner 2026-12-01; file: A59; Q25) app. Every entry of the pane menu is also a menu-bar item that acts on the focused pane: Pane ▸ (its kind), View As ▸ for every pane that has views, Pin Pane, Close Pane with a chord, Full Screen, Show Tools Row. Transcription Font ▸ is no longer a pane entry (owner 2026-12-13, `source.fonts.pane-keeps-size-only` in `source/languages-scripts-signs.md`), so it owes no menu-bar twin. A path component's children and its drag have menu twins (`affordances.path.hold-menu-has-a-twin`). *Built:* Split Right ▸, Split Below ▸ and Focus on Pane (⌃⌘R) are in the menu bar. *Not built:* the nine R3 rows of the pane-head table. *Tests:* `PaneMenuCommandsTests` (to write: every pane-menu entry's title is mounted in a menu-bar body), `PaneEntryPointsUITests` (to write).
- `affordances.pane-menu.modes-show-their-state` — **[PARTIAL]** (#7111; owner 2026-12-01; file: A60; Q24) app. A mode of a pane shows on the closed head: a pinned pane wears a pin mark beside its name, a pane in Focus a second glyph on the Focus button, an open tools row a filled toggle; and the entry that leaves the mode is titled for leaving ("Unpin Pane", "Exit Full Screen"). *Built:* Focus on Pane / Leave Focus flips its title. *Not built:* the five R5 rows of the pane-head table. *Tests:* `PaneModeStateTests` (to write: the head's marks and the entries' titles as a pure function of pinned, focused, tools open and full screen).
- `affordances.pane-menu.one-glyph-per-verb` — **[GAP]** (#7111; owner 2026-12-01; file: A60; Q22) app. In the pane head and its menu a verb wears one glyph wherever it is shown (Focus, Up), an entry does one thing or is titled by which thing it will do (Full Screen), "…" is not both the tools toggle and the overflow, and the current kind keeps its icon beside its tick. *Not built:* the six R6 rows of the pane-head table. *Tests:* `PaneGlyphTableTests` (to write: a table of verb to glyph over the head, the pane menu and the menu bar; each verb has one).

## Guards (what a script or a test can enforce)

Each is a ratchet in the repo's idiom: it passes today against a recorded baseline that only shrinks,
and fails on a new offender. Ordered by cost.

- `affordances.guard.failure-reaches-an-alert` — **[PARTIAL]** (#7109; owner 2026-11-28) repo. An action call whose error branch neither throws to an alert presenter nor sets one fails a check, in three rungs: an empty or comment-only `catch` under `Views/`; then, in a function named for an action (delete, rename, move, duplicate, create, import, export, run, stop, retry, a `perform…`, a drop's `performDrop`), a `catch` whose body neither rethrows, nor assigns a `FailureAlertPrompt`, nor calls the presenter, and a `try?` on a service call in such a function; then a Swift test that drives each store action with a failing service and asserts the prompt. *Built:* the first rung, `scripts/check_no_silent_catch_in_views.py` (`affordances.failure.no-silent-catch`), at a count of 0. *Not built:* the second rung, a guard script `check_action_failure_reaches_alert` whose baseline is the count per file from "Failures that do not reach an alert" (about 69 log-only, 77 state-only, 35 `try?`), and the third, `FailureAlertCoverageTests`. *Tests:* `fichero-server/tests/unit/scripts/test_check_no_silent_catch_in_views_7109.py` (the first rung).
- `affordances.guard.plain-button-has-an-affordance` — **[GAP]** (#5435, #7111; owner 2026-11-28) repo. `check_plain_button_affordance`, a guard script (to write): every `.buttonStyle(.plain)` and every `.onTapGesture` on a non-control under `Views/` is followed, within the same modifier chain, by one of the affordance modifiers (`.paneBarButtonStyle()`, the link style, the row-opens style of `affordances.look.one-affordance-style`) or carries a `// affordance:` comment naming the enclosing control. Baseline: the 231 plain styles in 123 files, per file, shrink-only. It cannot run usefully before the three styles exist; until then it counts and refuses growth. *Tests:* `test_check_plain_button_affordance` (to write: a bare plain button fails, one with a style passes, a stale baseline entry fails).
- `affordances.guard.every-state-has-a-label` — **[GAP]** (#7111; owner 2026-11-28) repo. `check_toggle_state_labels`, a guard script (to write): a `Button` or `Toggle` whose label picks its glyph or tint by a ternary on a Bool has a `.help(` that depends on the same Bool (two strings), and an `.accessibilityValue` or a state-dependent `.accessibilityLabel`; a `switch` that advances an enum on a tap (a cycler) covers every case of the enum and has a per-case title. Baseline: the seven sites listed. The Swift twin, `CyclerTests`, checks the cycle itself. *Tests:* `test_check_toggle_state_labels` (to write).
- `affordances.guard.commands-are-in-the-menu-bar` — **[GAP]** (#6435, #7111; owner 2026-11-28) repo and app. Every command registered in the app's command list appears in the main menu, and in a context menu where its object is shown. Blocked on the list: `menus.one-command-table` is [GAP], and there is no one list to read. Until it exists the guard is `affordances.guard.matrix-does-not-regress`, over the verb tables that do exist (`ItemVerbs`, `LineVerbsTarget`, `ActivityPaneVerbs`, `CanvasMenuItem`): a Swift test, `VerbTablesAreMountedTests` (to write), asserts that each case of each table is rendered by a menu-bar `Commands` body and by the context menu of each surface that shows its object. When the one table lands the test reads it instead. *Tests:* `VerbTablesAreMountedTests` (to write).
- `affordances.guard.matrix-does-not-regress` — **[GAP]** (#1925, #7111; owner 2026-11-28) repo. `check_command_matrix`, a guard script (to write) reads `command-matrix.json` (`affordances.commands.matrix-is-kept`) and fails when: a cell names a file that no longer holds the title it claims (the verb left that surface: a CRUD cell regressed); a cell marked absent has no issue; an object type or a create, open, rename, delete, duplicate, move or export row is missing; the tables in this spec differ from the file. It extends the idea of `scripts/check_action_surface_matrix.py` (named actions on four surfaces) to object types and to eight surfaces; that script stays until this one covers its rows. *Tests:* `test_check_command_matrix` (to write: a removed mount fails, an absent cell without an issue fails, a filled cell passes).
- `affordances.guard.empty-space-and-path-menus` — **[GAP]** (#7111; owner 2026-11-28) app. A Swift test, `EmptySpaceMenuTests`, holds the table of surfaces (the 16 above) and asserts each one's menu for "no row clicked" is its container's and is not empty; `PathComponentMenuTests` asserts the path's. A new list or canvas is added to the table by `scripts/check_native_row_containers.py`'s inventory, so one cannot be added without a row. *Tests:* `EmptySpaceMenuTests`, `PathComponentMenuTests` (to write).

## Issues to file

The manager files these; each cites its spec line. file:line is under `fichero/fichero/`.

| # | Title | Where | Spec line |
|---|---|---|---|
| A1 | The six silent `catch` blocks in views show an alert | `Views/Components/NodeClassPicker.swift:177`, `Views/Library/Notes/NoteListView.swift:150`, `Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Claims.swift:218`, `Views/Inspector/Knowledge/EntityDigestView.swift:188`, `Views/Library/LibraryOutlineModel.swift:63`, `Views/Workflow/Canvas/WorkflowDiagramPreview.swift:152` | `affordances.failure.no-silent-catch` |
| A2 | Deleting a layout order that fails shows an alert (#7109) | `Views/Components/ReadingOrderPicker.swift:113-123`, `Views/Inspector/Source/Sections/InspectorMakingSection.swift:139-149` | `affordances.failure.delete-order-alerts` |
| A3 | One failure presenter per window; the four other presenters route to it | `Views/Shell/Alert/FailureAlert.swift:6`, `fichero/fichero-core/Sources/FicheroCore/EngineClient/ErrorService.swift:33`, `App/Menus/ExportPresentation.swift:50`, `Models/DocumentStore.swift:104` | `affordances.failure.one-presenter` |
| A4 | Delete, rename, move, duplicate and create failures that only log or `try?` show an alert | the lists Delete, Rename, Move, Create under "Failures that do not reach an alert" | `affordances.failure.alert-names-what-and-why` |
| A5 | Segment-edit failures show an alert, not the self-dismissing strip | `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+SegmentEdits.swift:291,368`, `ZoomableImagePreviewMac+Regions.swift:323,354` | `affordances.failure.alert-names-what-and-why` |
| A6 | Run, stop, retry, model and knowledge-graph failures show an alert | the lists Run, Models, Knowledge graph, Save | `affordances.failure.alert-names-what-and-why` |
| A7 | A run that fails later is told to the person (after Q7) | `Views/Activity/Detail/ActivityDetailsView.swift:211-261` | `affordances.failure.late-run-failure-is-told` |
| A8 | An offered drop that fails alerts; no target accepts and drops silently | `Views/Chat/ChatView+Extensions.swift:152-168`, `Views/Inspector/Knowledge/Citations/CitationsInspectorPane.swift:99-104`, `Views/Sidebar/ItemRow/SidebarItemRow+Drop.swift:135,182` | `affordances.failure.offered-drop-that-fails-alerts` |
| A9 | The segment outline has no move buttons; the four moves are in the row's menu (#7111 part 13) | `Views/Components/ReadingOrderList.swift:205-213,336-348` | `segment-editor.outline.no-move-buttons` |
| A10 | Previous / Next in Order is not drawn as a second move pair (after Q10) | `Views/Components/ReadingOrderPicker.swift:62-67` | `affordances.one-home.select-is-not-drawn-as-move` |
| A11 | One name for deleting an order; no second button for it in the Inspector | `Views/Components/ReadingOrderPicker.swift:53`, `Views/Inspector/Source/Sections/InspectorMakingSection.swift:56` | `affordances.one-home.no-control-twice-in-a-pane`, `affordances.commands.one-word-per-verb` |
| A12 | The workflow toolbar draws Import, Export and Run once; two verbs do not share a glyph | `Views/Workflow/WorkflowToolbar.swift:52,98,105,138,161,180,183,202` | `affordances.one-home.no-control-twice-in-a-pane` |
| A13 | The Markup toolbar and its toggle show only when Source shows a page | `Views/Shell/ContentView/Layout/ContentView+WorkflowBar.swift:23`, `Views/Shell/ContentView/ContentView+Toolbar.swift:409-413` | `affordances.toolbar.markup-only-on-a-page` |
| A14 | The Preview head drops a page's tools when the pane turns to a folder | `Views/Shell/PaneHead/PreviewHeadControls.swift:45,108`, `Views/Shell/ContentView/Layout/ContentView+PreviewPaneHead.swift:44` | `affordances.toolbar.shown-only-with-its-content` |
| A15 | No empty or inert menu in a bar (Reader Filter, Items overflow, Activity) | `Views/Reader/ReaderToolbar.swift:308-310`, `Views/Library/LibraryView+BottomActionBar.swift:80-81`, `Views/Activity/Pane/ActivityPaneView.swift:190-208` | `affordances.toolbar.no-empty-menu` |
| A16 | Disabled controls say why (segment Delete and Join, Clear Filter, the trash, Show Folder As, and the listed sites) | `Views/Shell/PaneHead/PreviewMarkupToolsRow.swift:211-233`, `Views/Segments/SegmentsFilterBar.swift:62`, `Views/Library/LibraryView+BottomActionBar.swift:205-206` | `affordances.look.disabled-says-why` |
| A17 | Items: empty space shows the folder's eight-item menu in every view | `Views/Library/LibraryView+ContextMenu.swift:121-129`, `ViewModes/Table/LibraryView+TableView.swift:27`, `ViewModes/Canvas/CanvasContextMenu.swift:59` | `affordances.context.items-empty-space-menu` |
| A18 | Empty space is the container in the outline, Source, Reader, workflows, Activity, Notes, Entities, Claims, Models | "Right-click on empty space, list by list" | `affordances.context.empty-space-is-the-container`, `segment-editor.outline.empty-space-is-the-page` |
| A19 | A path component's right-click is that container's menu | `Views/Shell/PaneHead/PaneHead.swift:230-260` | `affordances.path.component-has-the-containers-menu`, `affordances.path.hold-menu-has-a-twin` |
| A20 | Path icons equal the sidebar's; the middle collapses to icons first and icon-only components keep their behaviours | `Views/Shell/PaneHead/PaneHead.swift:214-227,284-295,374-381` | `affordances.path.component-shows-icon-and-name`, `affordances.path.narrow-collapses-middle-to-icons` |
| A21 | A folder opens on the canvas with its cards in view; off-screen cards are counted (#7110) | `Views/Library/ViewModes/Canvas/Engine/Cards/CanvasCameraFit.swift:45-55`, `2D/CanvasOrtho2DRenderer.swift:209-225` | `affordances.canvas.opens-with-every-card-in-view`, `affordances.canvas.says-what-is-off-screen` |
| A22 | The canvas's verbs are in the menu bar | `App/Menus/CanvasMenuCommands.swift:33-49`, `Views/Library/ViewModes/Canvas/CanvasContextMenu.swift:58-100` | `affordances.canvas.verbs-in-the-menu-bar` |
| A23 | The density bar: one component; the Reader's toggles and value buttons | `Views/Reader/ReaderToolbar.swift` | `affordances.density.one-component`, `reader.density.*` |
| A24 | The outline's density: what differs on a row, the page's values in the head row, the toggles | `Views/Components/ReadingOrderList.swift`, `Views/Segments/SegmentsPaneView.swift:129` | `segment-editor.density.*` |
| A25 | The canvas's density bar: Links, Sets, Proposals, Labels; zoom percentage | `Views/Library/LibraryView+MiniToolbar.swift:51-53` | `affordances.density.canvas-bar` |
| A26 | Orientation of a region or a line is a verb with a visible value (#7108) | `Models/SegmentEdit.swift:78-88` | `reader.density.value-buttons-show-and-change`, `segment-editor.density.row-shows-what-differs` |
| A27 | Script and language can be set from the attribute menu | `Views/Components/SegmentAttributeMenu.swift:49-53` | `reader.density.value-buttons-show-and-change` |
| A28 | Three shared affordance looks; status text and captions that act are drawn as controls | "Controls that act and do not look clickable" | `affordances.look.one-affordance-style`, `affordances.look.clickable-looks-clickable`, `affordances.look.inert-is-not-drawn-as-a-control` |
| A29 | Every toggle and cycler labels each state; cyclers return to their start | "Unlabelled toggles and cyclers" | `affordances.states.every-state-is-labelled`, `affordances.states.cycle-returns-to-start`, `affordances.states.three-or-more-is-a-pop-up` |
| A30 | Hidden gestures get a menu twin (Expand All, Collapse All, Remove Point, Grow and Shrink Edges, and the rest) | "Hidden gestures" | `affordances.gestures.have-a-visible-twin` |
| A31 | Icon-only buttons outside toolbars have tooltips; the tooltip guard reads every view | "Icon-only buttons with no tooltip" | `affordances.look.icon-only-has-a-tooltip-everywhere` |
| A32 | Edit › Delete, Rename and File › Duplicate reach the focused note, entity, statement, model and workflow lists | `App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+ItemVerbs.swift:273-331` | `affordances.commands.menu-bar-follows-the-focus` |
| A33 | Context-only verbs join the menu bar (folder Share…, Run Step ▸, a note's and a workflow's verbs, entity and statement verbs, Models) | the list under the gap count | `affordances.commands.every-command-in-the-menu-bar` |
| A34 | Move To… for items, folders and pages; a page's reorder as a command; ⌘D | the matrix's move, reorder and duplicate rows | `affordances.drag.every-drag-has-a-command`, `affordances.commands.frequent-has-a-chord` |
| A35 | Copy and Paste of items | the Item matrix's copy, paste row | `affordances.context.items-empty-space-menu`, `affordances.commands.every-command-in-the-menu-bar` |
| A36 | Tags: assign, unassign, rename and delete a tag | the Tag matrix | `affordances.commands.every-command-in-the-menu-bar` |
| A37 | Notes: New Note on a row and in the menu bar; a free note; export | the Note matrix | `affordances.commands.context-menu-holds-the-objects-commands` |
| A38 | One word for accepting an entity; Accept for a statement in the table and the Inspector | `Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Menus.swift:118-136`, `Views/Library/ViewModes/Table/EntitiesTableView.swift:221-229` | `affordances.commands.one-word-per-verb` |
| A39 | The Items Table takes a drop on a folder's whole row; drop targets light for what they take | `Views/Library/ViewModes/Table/LibraryView+TableColumns.swift:229`, `Views/Workflow/Canvas/WorkflowCanvasView.swift:177` | `affordances.drag.table-row-is-the-target`, `affordances.drag.offered-drop-lights-and-delivers` |
| A40 | The command matrix as a data file, and its guard | this spec's matrix | `affordances.commands.matrix-is-kept`, `affordances.guard.matrix-does-not-regress` |
| A41 | Guards: plain buttons, state labels, action failures, verb tables mounted, empty-space menus | `scripts/` | `affordances.guard.*` |
| A42 | Source: the bars' buttons, the zoom pill, the magnifier strip, the loupe's rim and the navigator map are drawn as controls | the R1 rows of "The Source view" | `affordances.source.controls-are-drawn-as-controls` |
| A43 | Source: a head, pill or bar control that cannot act stays in place, dimmed, with its reason | the R2 rows of "The Source view" | `affordances.source.unavailable-stays-dimmed-with-a-reason` |
| A44 | Source: one page context menu; Previous / Next Page, Rendition, Pass Shown, Reload, Enhance and the zoom controls as menu-bar commands; a PDF page publishes zoom | the R3 rows of "The Source view" | `affordances.source.page-menu-and-commands` |
| A45 | Source: counters and values carry labels ("Page 3 of 12", "Rendition:"); toggles name their state | the R4 and R5 rows of "The Source view" | `affordances.source.values-carry-labels`, `affordances.source.toggles-name-their-state` |
| A46 | Source: one glyph per verb, one job per key; a right-click always opens the page menu; one pin | the R6 rows of "The Source view" | `affordances.source.one-glyph-one-key-one-job` |
| A47 | Segment editor: the tool row's look, the armed tool's look and cursor, handles on what can be resized, a handle on a cut mark; every tool returns to Select | the R1 and R5 rows of "The segment editor" | `affordances.editor.tools-and-handles-are-drawn`, `affordances.editor.armed-tool-shows-and-returns-to-select` |
| A48 | Segment editor: every tool, point verb, edge verb and move is a command (Edit › Segments ▸ Tool ▸); one menu body for the menu bar and the page menu | the R3 rows of "The segment editor" | `affordances.editor.every-tool-and-gesture-is-a-command` |
| A49 | Segment editor: dimmed items say why; counts, chords in tooltips and names agree across the row, the menu bar and the page menu | the R2 and R4 rows of "The segment editor" | `affordances.editor.unavailable-verb-says-why`, `affordances.editor.labels-match` |
| A50 | Segment editor: Esc never commits; Delete names its target; a button makes what its label says; one Change Kind, one Join (after Q23) | the R6 rows of "The segment editor" | `affordances.editor.one-key-one-outcome` |
| A51 | Reader: the line editor's keys are commands (Save Reading, Revert, Split Line at Caret, Join with Previous Line, Move with chords, Show in Preview); the transcript has a context menu; Find reaches the pane | the R3 rows of "The Reader and the line editor" | `affordances.reader.line-edit-is-commands` |
| A52 | Reader: the line picture, the editable words, the find arrows and a doubtful word are drawn as controls; dimmed ones say why | the R1 and R2 rows of "The Reader and the line editor" | `affordances.reader.controls-are-drawn-as-controls`, `affordances.reader.unavailable-stays-dimmed-with-a-reason` |
| A53 | Reader: text says whose reading it is; an edit shows its state with Revert; menus check the state in use (after Q19) | the R4, R5 and R6 rows of "The Reader and the line editor" | `affordances.reader.says-which-reading`, `affordances.reader.menus-check-the-state-in-use`, `affordances.reader.edit-shows-commit-and-cancel` |
| A54 | Segments: Order ▸, Move Into, Lift Out, Rename Segment, the match verbs and the filter as commands; Strip and Grid take the keyboard and the list's menu | the R3 rows of "The Segments pane and its bar" | `affordances.segments.keys-and-drags-are-commands` |
| A55 | Segments: rows that open look it, refusals say why, counts carry a noun, the filter shows when on, one meaning per gesture | the R1, R2, R4, R5 and R6 rows of "The Segments pane and its bar" | `affordances.segments.rows-are-drawn-as-controls`, `affordances.segments.unavailable-stays-dimmed-with-a-reason`, `affordances.segments.counts-carry-a-noun`, `affordances.segments.filter-shows-when-it-is-on`, `affordances.segments.one-gesture-one-meaning` |
| A56 | Inspector: no text is edited in the Inspector; Edit…, Type a Reading… and the Order tab's rename become the Correct This Line… action (after Q18) | the list under "The Inspector's actions" | `affordances.inspector.offers-actions-never-edits` |
| A57 | Inspector: every action is also a menu-bar item and a context-menu item (hands, marks, rights, links, a reading's and an order's verbs, a statement's corrections) | the R3 rows of "The Inspector's actions" | `affordances.inspector.actions-are-commands` |
| A58 | Inspector: actions have a shape, keep their places dimmed with a reason, label a reading's caption and counts, and do one thing | the R1, R2, R4 and R6 rows of "The Inspector's actions" | `affordances.inspector.actions-are-drawn-as-controls`, `affordances.inspector.actions-stay-dimmed-with-a-reason`, `affordances.inspector.values-carry-labels`, `affordances.inspector.one-control-one-outcome` |
| A59 | Pane menu: Pane ▸, View As ▸, Pin, Close, Full Screen and Show Tools Row are menu-bar items for the focused pane (after Q25) | the R3 rows of "The pane head and its title menu" | `affordances.pane-menu.entries-are-in-the-menu-bar` |
| A60 | Pane head: modes show on the closed head (pin, Focus, tools, full screen); one glyph per verb; chevrons on path components with children; dimmed entries say why; Follow Focus goes until built | the R1, R2, R4, R5 and R6 rows of "The pane head and its title menu" | `affordances.pane-menu.head-controls-are-drawn`, `affordances.pane-menu.dimmed-entry-says-why`, `affordances.pane-menu.modes-show-their-state`, `affordances.pane-menu.one-glyph-per-verb` |
| A61 | Click-around tests for Source and the editors: one XCUITest file per surface (shape, menu item, context-menu item, label); the Mac UI folder holds two files today | `fichero/Tests/UI/mac/` | the Test matrix's "Source and the editors, a test per line" |

## Build order

Smallest first; each step is three to five related lines, one reviewable commit with its tests. Steps
1.x need no answer from the owner. A step marked "after Q<n>" waits for that answer.

### Stage 1 — Say it when it fails, and stop drawing what cannot act

#### Step 1.1 — The silent catches and the order delete
- Behaviours: `affordances.failure.no-silent-catch`, `affordances.failure.delete-order-alerts`, `affordances.guard.failure-reaches-an-alert`
- Tests: fichero-server/tests/unit/scripts/test_check_no_silent_catch_in_views_7109.py, DeleteOrderFailureTests
- Size: S

#### Step 1.2 — The outline loses its buttons
- Behaviours: `segment-editor.outline.no-move-buttons`, `affordances.one-home.select-is-not-drawn-as-move`, `affordances.one-home.no-control-twice-in-a-pane`
- Tests: OrderListHasNoMoveButtonsTests, OneHomePerControlTests
- Size: S

#### Step 1.3 — Tool bars follow the content
- Behaviours: `affordances.toolbar.markup-only-on-a-page`, `affordances.toolbar.shown-only-with-its-content`, `affordances.toolbar.no-empty-menu`, `affordances.look.disabled-says-why`
- Tests: ToolbarFollowsContentTests, DisabledReasonTests
- Size: M

#### Step 1.4 — The canvas opens on its cards
- Behaviours: `affordances.canvas.opens-with-every-card-in-view`, `affordances.canvas.says-what-is-off-screen`, `affordances.canvas.verbs-in-the-menu-bar`
- Tests: CanvasCameraFitTests, CanvasMenuCommandsTests
- Size: M

### Stage 2 — Empty space and the path

#### Step 2.1 — The Items pane's empty space
- Behaviours: `affordances.context.items-empty-space-menu`, `affordances.drag.table-row-is-the-target`
- Tests: EmptySpaceMenuTests, LibraryDropTargetTests
- Size: M

#### Step 2.2 — Every other list and canvas
- Behaviours: `affordances.context.empty-space-is-the-container`, `segment-editor.outline.empty-space-is-the-page`, `affordances.guard.empty-space-and-path-menus`
- Tests: EmptySpaceMenuTests, OutlineEmptySpaceMenuTests
- Depends on: 2.1
- Size: M

#### Step 2.3 — The path
- Behaviours: `affordances.path.component-has-the-containers-menu`, `affordances.path.component-shows-icon-and-name`, `affordances.path.narrow-collapses-middle-to-icons`, `affordances.path.hold-menu-has-a-twin`
- Tests: PathComponentMenuTests, PathComponentIconTests, PathCollapseTests
- Depends on: 2.1
- Size: M

### Stage 3 — Failures reach one alert

#### Step 3.1 — One presenter
- Behaviours: `affordances.failure.one-presenter`, `affordances.failure.alert-names-what-and-why`
- Tests: FailureAlertCoverageTests
- Size: M

#### Step 3.2 — Drops and late runs (after Q7)
- Behaviours: `affordances.failure.offered-drop-that-fails-alerts`, `affordances.failure.late-run-failure-is-told`, `affordances.drag.offered-drop-lights-and-delivers`
- Tests: OfferedDropTests, RunFailureNoticeTests
- Depends on: 3.1
- Size: M

### Stage 4 — Looks and states

#### Step 4.1 — Three looks, and the guard that counts
- Behaviours: `affordances.look.one-affordance-style`, `affordances.look.clickable-looks-clickable`, `affordances.look.inert-is-not-drawn-as-a-control`, `affordances.guard.plain-button-has-an-affordance`
- Tests: AffordanceStyleTests, test_check_plain_button_affordance
- Size: M

#### Step 4.2 — States and tooltips (after Q8)
- Behaviours: `affordances.states.every-state-is-labelled`, `affordances.states.cycle-returns-to-start`, `affordances.states.three-or-more-is-a-pop-up`, `affordances.guard.every-state-has-a-label`, `affordances.look.icon-only-has-a-tooltip-everywhere`
- Tests: StateLabelTests, CyclerTests, test_check_toggle_state_labels
- Size: M

#### Step 4.3 — Gestures get twins
- Behaviours: `affordances.gestures.have-a-visible-twin`
- Tests: GestureTwinTests
- Size: M

### Stage 5 — Density (after Q1, Q2, Q9)

#### Step 5.1 — The component and the Reader
- Behaviours: `affordances.density.one-component`, `reader.density.show-hide-toggles-in-the-bar`, `reader.density.value-buttons-show-and-change`, `reader.density.same-idiom-as-outline-and-canvas`
- Tests: DensityBarInventoryTests, ReaderDensityBarTests, ReaderValueButtonsTests
- Size: M

#### Step 5.2 — The outline
- Behaviours: `segment-editor.density.row-shows-what-differs`, `segment-editor.density.head-row-shows-the-pages-values`, `segment-editor.density.show-hide-toggles`
- Tests: OutlineRowDensityTests, OutlineHiddenKindTests
- Depends on: 5.1
- Size: M

#### Step 5.3 — The canvas
- Behaviours: `affordances.density.canvas-bar`
- Tests: CanvasDensityBarTests
- Depends on: 5.1
- Size: M

### Stage 6 — The matrix closes

#### Step 6.1 — The matrix as data, and its guard
- Behaviours: `affordances.commands.matrix-is-kept`, `affordances.guard.matrix-does-not-regress`, `affordances.guard.commands-are-in-the-menu-bar`
- Tests: test_check_command_matrix, VerbTablesAreMountedTests
- Size: M

#### Step 6.2 — The menu bar reaches every list
- Behaviours: `affordances.commands.menu-bar-follows-the-focus`, `affordances.commands.one-word-per-verb`, `affordances.commands.frequent-has-a-chord`
- Tests: FocusedVerbRoutingTests, VerbNamesTests
- Depends on: 6.1
- Size: M

#### Step 6.3 — The missing cells, one object type per commit
- Behaviours: `affordances.commands.every-command-in-the-menu-bar`, `affordances.commands.context-menu-holds-the-objects-commands`, `affordances.drag.every-drag-has-a-command`
- Tests: CommandMatrixTests
- Depends on: 6.1
- Size: L

Step 6.3 is Size L on purpose: it is fourteen object types and is cut into one step per type (issues
A32 to A38) when the matrix file exists and the owner has ordered the types.

### Stage 7 — Source and the editors (owner 2026-12-01)

The stage number is not its rank: the owner asked for these surfaces on 2026-12-01, and the steps
run the most-used first (the Source view, then the segment editor, the Reader, the Segments pane, the
Inspector, the pane head). Steps 7.1 to 7.8 need no answer beyond the picks under "For the owner:
Source and the editors"; a step marked "after Q<n>" changes an older line's acceptance and waits.

#### Step 7.1 — Source: shapes, reasons, states
- Behaviours: `affordances.source.controls-are-drawn-as-controls`, `affordances.source.unavailable-stays-dimmed-with-a-reason`, `affordances.source.toggles-name-their-state`
- Tests: SourceControlShapeUITests, SourceDisabledReasonTests, SourceToggleStateTests
- Size: M

#### Step 7.2 — Source: the page menu, commands, labels
- Behaviours: `affordances.source.page-menu-and-commands`, `affordances.source.values-carry-labels`, `affordances.source.one-glyph-one-key-one-job`
- Tests: SourcePageMenuTests, SourceEntryPointsUITests, SourceLabelsTests, SourceGlyphTableTests, SourceKeyRoutingTests
- Depends on: 7.1
- Size: M

#### Step 7.3 — Segment editor: the tool row and the page show what is armed
- Behaviours: `affordances.editor.tools-and-handles-are-drawn`, `affordances.editor.armed-tool-shows-and-returns-to-select`, `affordances.editor.labels-match`
- Tests: SegmentToolRowUITests, SegmentHandleCursorTests, SegmentToolCycleTests, SegmentVerbTitlesTests
- Size: M

#### Step 7.4 — Segment editor: every tool and gesture is a command (after Q23)
- Behaviours: `affordances.editor.every-tool-and-gesture-is-a-command`, `affordances.editor.unavailable-verb-says-why`, `affordances.editor.one-key-one-outcome`
- Tests: SegmentToolCommandsTests, SegmentEditorEntryPointsUITests, SegmentMenuReasonTests, SegmentEscapeAndDeleteTests
- Depends on: 7.3
- Size: M

#### Step 7.5 — Reader: shapes, reasons, checked menus
- Behaviours: `affordances.reader.controls-are-drawn-as-controls`, `affordances.reader.unavailable-stays-dimmed-with-a-reason`, `affordances.reader.menus-check-the-state-in-use`
- Tests: ReaderControlShapeUITests, ReaderDisabledReasonTests, ReaderMenuStateTests
- Size: M

#### Step 7.6 — Reader: the line editor's commands and its state (after Q19)
- Behaviours: `affordances.reader.line-edit-is-commands`, `affordances.reader.says-which-reading`, `affordances.reader.edit-shows-commit-and-cancel`
- Tests: ReaderLineEditCommandsTests, ReaderEntryPointsUITests, ReaderLabelsTests, ReaderEditStateTests
- Depends on: 7.5
- Size: M

#### Step 7.7 — Segments: shapes, reasons, labels
- Behaviours: `affordances.segments.rows-are-drawn-as-controls`, `affordances.segments.unavailable-stays-dimmed-with-a-reason`, `affordances.segments.counts-carry-a-noun`, `affordances.segments.filter-shows-when-it-is-on`
- Tests: SegmentsControlShapeUITests, SegmentsDisabledReasonTests, SegmentsLabelsTests, SegmentsFilterStateTests
- Size: M

#### Step 7.8 — Segments: keys and drags are commands (after Q3, Q10)
- Behaviours: `affordances.segments.keys-and-drags-are-commands`, `affordances.segments.one-gesture-one-meaning`
- Tests: SegmentsCommandsTests, SegmentsEntryPointsUITests, SegmentsGestureMeaningTests
- Depends on: 7.7
- Size: M

#### Step 7.9 — Inspector: actions, not editors (after Q18)
- Behaviours: `affordances.inspector.offers-actions-never-edits`, `affordances.inspector.actions-are-commands`, `affordances.inspector.one-control-one-outcome`
- Tests: InspectorHoldsNoEditorTests, InspectorActionsAreCommandsTests, InspectorOutcomeTests
- Depends on: 7.6
- Size: M

#### Step 7.10 — Inspector: shapes, reasons, labels (after Q17)
- Behaviours: `affordances.inspector.actions-are-drawn-as-controls`, `affordances.inspector.actions-stay-dimmed-with-a-reason`, `affordances.inspector.values-carry-labels`
- Tests: InspectorControlShapeUITests, InspectorActionReasonTests, InspectorLabelsTests
- Depends on: 7.9
- Size: M

#### Step 7.11 — The pane head and its menu (after Q24, Q25)
- Behaviours: `affordances.pane-menu.head-controls-are-drawn`, `affordances.pane-menu.dimmed-entry-says-why`, `affordances.pane-menu.entries-are-in-the-menu-bar`, `affordances.pane-menu.modes-show-their-state`, `affordances.pane-menu.one-glyph-per-verb`
- Tests: PaneHeadShapeUITests, PaneMenuReasonTests, PaneMenuCommandsTests, PaneEntryPointsUITests, PaneModeStateTests, PaneGlyphTableTests
- Size: M

#### Step 7.12 — Inspector: one form of sections (after Q26)
- Behaviours: `affordances.inspector.one-form-of-sections`
- Tests: InspectorSectionLayoutTests, InspectorControlShapeUITests
- Depends on: 7.9
- Size: M

#### Step 7.13 — Reader: a typed line is never lost; one saving rule (after Q27, Q28)
- Behaviours: `affordances.reader.a-typed-line-is-never-lost`, `affordances.reader.one-saving-rule-for-a-line`
- Tests: ReaderLineLeaveSavesTests, ReaderLineKeysTests, ReaderEntryPointsUITests
- Depends on: 7.6
- Size: M

Step 7.8 holds two lines, not three: the Segments pane's other four are one look-and-label pass
(7.7), and its commands wait on Q3 and Q10 while those do not.

## Decisions

- 2026-12-01 owner: q.52 Does the affordances spec reach the Source view and the editors (the affordances critique of 2026-11)? Answer: Yes: extend ui/affordances-and-commands.md to the Source view and the editors. (moved from the questions list, #8514)
- 2026-12-01 owner: The affordances spec is extended to the Source view and the editors. (moved from the master plan of 2026-11-28, §0.1 (Q52), #8514)
- undated: Decision with no spec home or a partial one: An audit of every Settings toggle and an inventory of places the UI silently shows nothing (deleted 2026-07-14 UX critique, 7bb7f4de76): hand the file to the spec-affordances lane as input to owner-polish. Now. (moved from the master plan of 2026-11-28, §15.1 row 12, #8514)

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | menus per surface, the path's forms, the camera on open, cyclers, reasons | `fichero/Tests/Unit/general/…` (the test names above) |
| Availability (Swift) | y | every verb table case is mounted in the menu bar and its context menus | `VerbTablesAreMountedTests` |
| Backend (pytest) | n | no engine change | — |
| Guard scripts (pytest) | y | the five guards | `fichero-server/tests/unit/scripts/test_check_*.py` |
| MCP | n | the three MCP gaps of the matrix are the engine contract's, not this spec's | — |
| CLI | n | — | — |
| Click-around (XCUITest, Mac) | y | right-click on empty space and on a path component; a failed delete shows an alert | `fichero/Tests/UI/…` (to write) |
| iPhone, iPad | n | Mac first; long-press on empty space is a later slice | — |
| Load | n | — | — |

### Source and the editors, a test per line

Every line under J has a pure Swift test of its rule and, where the rule is something a person sees, a
click-around (XCUITest) that looks for it: the control is an element of the right type with a frame (a
visible shape), its command is found in the menu bar and in the right-click menu, its label is on
screen. No snapshot test exists under `fichero/Tests` today, and the Mac UI folder holds two files
(`MacUITargetCanaryTests.swift`, `SharingPaneUITests.swift`), so the click-around files below are new
(issue A61); a snapshot leg is not asked for until the repo has a harness for one. All are to write.

| Line | Pure Swift | Click-around (XCUITest, Mac) | What it pins |
|---|---|---|---|
| `affordances.source.controls-are-drawn-as-controls` | `AffordanceStyleTests` | `SourceControlShapeUITests` | shape |
| `affordances.source.unavailable-stays-dimmed-with-a-reason` | `SourceDisabledReasonTests` | `SourceEntryPointsUITests` | the dimmed control's reason |
| `affordances.source.page-menu-and-commands` | `SourcePageMenuTests` | `SourceEntryPointsUITests` | menu item, context-menu item |
| `affordances.source.values-carry-labels` | `SourceLabelsTests` | `SourceEntryPointsUITests` | label |
| `affordances.source.toggles-name-their-state` | `SourceToggleStateTests` | `SourceEntryPointsUITests` | state by glyph and tooltip |
| `affordances.source.one-glyph-one-key-one-job` | `SourceGlyphTableTests`, `SourceKeyRoutingTests` | `SourceEntryPointsUITests` | one glyph, one outcome |
| `affordances.editor.tools-and-handles-are-drawn` | `SegmentHandleCursorTests` | `SegmentToolRowUITests` | shape |
| `affordances.editor.unavailable-verb-says-why` | `SegmentMenuReasonTests` | `SegmentToolRowUITests` | the dimmed control's reason |
| `affordances.editor.every-tool-and-gesture-is-a-command` | `SegmentToolCommandsTests` | `SegmentEditorEntryPointsUITests` | menu item, context-menu item |
| `affordances.editor.labels-match` | `SegmentVerbTitlesTests` | `SegmentToolRowUITests` | label |
| `affordances.editor.armed-tool-shows-and-returns-to-select` | `SegmentToolCycleTests` | `SegmentToolRowUITests` | state by glyph and cursor |
| `affordances.editor.one-key-one-outcome` | `SegmentEscapeAndDeleteTests`, `SegmentVerbTitlesTests` | `SegmentToolRowUITests` | one glyph, one outcome |
| `affordances.reader.controls-are-drawn-as-controls` | — | `ReaderControlShapeUITests` | shape |
| `affordances.reader.unavailable-stays-dimmed-with-a-reason` | `ReaderDisabledReasonTests` | `ReaderEntryPointsUITests` | the dimmed control's reason |
| `affordances.reader.line-edit-is-commands` | `ReaderLineEditCommandsTests` | `ReaderEntryPointsUITests` | menu item, context-menu item |
| `affordances.reader.says-which-reading` | `ReaderLabelsTests` | `ReaderEntryPointsUITests` | label |
| `affordances.reader.menus-check-the-state-in-use` | `ReaderMenuStateTests` | `ReaderEntryPointsUITests` | state by glyph and tooltip |
| `affordances.reader.edit-shows-commit-and-cancel` | `ReaderEditStateTests` | `ReaderEntryPointsUITests` | commit and cancel are visible |
| `affordances.reader.a-typed-line-is-never-lost` | `ReaderLineLeaveSavesTests` | — | a typed line saved on every way of leaving it |
| `affordances.reader.one-saving-rule-for-a-line` | `ReaderLineKeysTests` | `ReaderEntryPointsUITests` | Return, Tab, Esc and ⌘Z in a line |
| `affordances.segments.rows-are-drawn-as-controls` | — | `SegmentsControlShapeUITests` | shape |
| `affordances.segments.unavailable-stays-dimmed-with-a-reason` | `SegmentsDisabledReasonTests` | `SegmentsEntryPointsUITests` | the dimmed control's reason |
| `affordances.segments.keys-and-drags-are-commands` | `SegmentsCommandsTests` | `SegmentsEntryPointsUITests` | menu item, context-menu item |
| `affordances.segments.counts-carry-a-noun` | `SegmentsLabelsTests` | `SegmentsEntryPointsUITests` | label |
| `affordances.segments.filter-shows-when-it-is-on` | `SegmentsFilterStateTests` | `SegmentsEntryPointsUITests` | state by glyph and tooltip |
| `affordances.segments.one-gesture-one-meaning` | `SegmentsGestureMeaningTests` | `SegmentsEntryPointsUITests` | one glyph, one outcome |
| `affordances.inspector.offers-actions-never-edits` | `InspectorHoldsNoEditorTests` | `InspectorControlShapeUITests` | no editor; the action opens the sheet |
| `affordances.inspector.actions-are-drawn-as-controls` | — | `InspectorControlShapeUITests` | shape |
| `affordances.inspector.actions-stay-dimmed-with-a-reason` | `InspectorActionReasonTests` | `InspectorControlShapeUITests` | the dimmed control's reason |
| `affordances.inspector.actions-are-commands` | `InspectorActionsAreCommandsTests` | `InspectorControlShapeUITests` | menu item, context-menu item |
| `affordances.inspector.values-carry-labels` | `InspectorLabelsTests` | `InspectorControlShapeUITests` | label |
| `affordances.inspector.one-control-one-outcome` | `InspectorOutcomeTests` | `InspectorControlShapeUITests` | one glyph, one outcome |
| `affordances.inspector.one-form-of-sections` | `InspectorSectionLayoutTests` | `InspectorControlShapeUITests` | one tab row, one scroll, sections remembered |
| `affordances.pane-menu.head-controls-are-drawn` | — | `PaneHeadShapeUITests` | shape |
| `affordances.pane-menu.dimmed-entry-says-why` | `PaneMenuReasonTests` | `PaneHeadShapeUITests` | the dimmed control's reason |
| `affordances.pane-menu.entries-are-in-the-menu-bar` | `PaneMenuCommandsTests` | `PaneEntryPointsUITests` | menu item |
| `affordances.pane-menu.modes-show-their-state` | `PaneModeStateTests` | `PaneHeadShapeUITests` | state by glyph and tooltip |
| `affordances.pane-menu.one-glyph-per-verb` | `PaneGlyphTableTests` | `PaneHeadShapeUITests` | one glyph, one outcome |

The click-around files, under `fichero/Tests/UI/mac/`: `SourceControlShapeUITests` and
`SourceEntryPointsUITests` (the Source view), `SegmentToolRowUITests` and `SegmentEditorEntryPointsUITests`
(the segment editor), `ReaderControlShapeUITests` and `ReaderEntryPointsUITests` (the Reader),
`SegmentsControlShapeUITests` and `SegmentsEntryPointsUITests` (the Segments pane),
`InspectorControlShapeUITests` (the Inspector), `PaneHeadShapeUITests` and `PaneEntryPointsUITests` (the
pane head). Where a line has no file of its own, its case is in the surface's file named in its row.
