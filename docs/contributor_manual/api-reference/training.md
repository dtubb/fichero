(AI generated. Not reviewed.)

# Training window

Routes in `api/routes/training.py` behind the training window.

- `GET /api/training/tree?offset=0&limit=100` — the project's training tree: each row's state and the editors' truth
  (the editors' ground truth counted, and beside it the answers other people gave, kept but in no training or
  held-out set). `limit` is 1 to 100; `next_offset` is null on the last page.
- `GET /api/training/steps/{step_id}/trend` — a step's kept evaluations in time order, one line per held-out set, with
  the switches of the step's model. A line after the first says in `new_because` that it was measured on different
  pages. 404 when the recipe has no such step.
- `GET /api/training/steps/{step_id}/switches` — every switch of a step's model, newest first: who or what made it,
  when, why, both scores and the model it replaced; `can_switch_back` says whether the newest line is a switch.
- `POST /api/training/steps/{step_id}/switch-back` — restore the model the step's last switch replaced. 409 when the
  step has no switch to undo. The trained model is kept; the switch back is a line in the history. Answers the
  switch history.
