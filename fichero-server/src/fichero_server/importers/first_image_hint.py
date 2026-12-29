"""A concrete path from a pathless document, for an import's error message."""

from fichero_server.importers.manifest_import import preferred_image


def first_image_hint(document) -> str:
    images = (document.metadata or {}).get("images") or []
    image = preferred_image({"images": images})
    return str(image.get("source_path")) if image else "an unrecorded location"
