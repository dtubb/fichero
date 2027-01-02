(AI generated. Not reviewed.)

# Documents: file and working reading

Two routes on a record (`api/routes/document/`). Both take the record's `doc_id` in the path.

- `POST /api/documents/{doc_id}/file` — attach a file to a record, or replace its file. The record keeps its id, name,
  metadata, note and links; a PDF's pages are made again from the new file (the old pages go to the Trash). 404 when
  there is no such record; 422 when the upload is empty or unnamed, or the record is a folder.
- `GET /api/documents/{doc_id}/working-reading` — the page's working reading, named, with why; and its readings that
  are not on the image. 404 when there is no such record.
