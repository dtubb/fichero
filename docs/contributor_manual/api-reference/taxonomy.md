(AI generated. Not reviewed.)

# Taxonomy

The entity taxonomy: a closed list of kinds, two trees of categories with counts, and an entity's memberships. The rules
live in `models/entity_taxonomy.py`; the routes are in `api/routes/entity/taxonomy.py`. The trees themselves are made,
renamed, moved and retired through `/api/classifications`. A change answers the entity's taxonomy and the `audit_id` of
the audited action that made it.

## Kinds

- `GET /api/taxonomy/kinds` — the closed list of kinds, each with the field it is `stored_as`.
- `PUT /api/taxonomy/entities/{entity_id}/kinds` — set an entity's kinds (a subset of the closed list). Action
  `taxonomy.set_kinds`.

## Trees

- `GET /api/taxonomy/trees/{tree}` — a tree of categories with its counts: `own` (accepted), `beneath` and `proposed`,
  plus `retired` and `parent_key`. `{tree}` is a classification dimension; one that is not a tree of categories is a 422.
  Whole-library readers only.

## Memberships

- `POST /api/taxonomy/entities/{entity_id}/memberships` — propose an entity into a category. Action
  `taxonomy.propose_membership`.
- `POST /api/taxonomy/entities/{entity_id}/memberships/decision` — accept or reject a proposed membership. Action
  `taxonomy.decide_membership`.
- `POST /api/taxonomy/category-decision` — accept or reject every proposal in a category and beneath it
  (`category_key`, `accept`); answers the `decided` entities and their `audit_ids`. An unknown category is a 404.
  Whole-library readers only.

## Starter trees

- `GET /api/taxonomy/starter-trees` — the starter trees the app carries (offered, never imposed): `id`, `tree`, `title`
  per language and the number of `categories`.
- `POST /api/taxonomy/starter-trees/{tree_id}/import?lang=en` — copy a starter tree into the project's own tree, one
  `classification.create` action per category; answers `created` and `audit_ids`. An unknown starter tree is a 404, a
  taxonomy refusal a 422.
