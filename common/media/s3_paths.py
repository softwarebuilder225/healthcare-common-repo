"""
Centralised S3 key and prefix definitions for the DATASTORE_BUCKET.

All S3 path construction for media operations MUST use ``get_s3_paths()``
from this module.  This is the single source of truth for how objects are
organised in the bucket — a path rename requires an edit in exactly one place.

KEY ANATOMY
-----------
Full S3 key produced by MediaUploader:

    {base_path}/{uuid}/{filename}

    - base_path  full S3 prefix from S3Paths.base_path (always starts with "public/")
    - uuid       per-upload random UUID injected by MediaUploader
    - filename   variant name (e.g. "photo_original.webp") or original filename

USAGE
-----
Upload (base_path is the complete prefix — pass it directly to MediaUploadRequest):

    paths = get_s3_paths("site_gallery", kitsa_id=site.kitsa_id, photo_slot=photo_id)
    request = MediaUploadRequest(base_path=paths.base_path, ...)

Scan / delete (scan_prefix is the full ready-to-use S3 prefix):

    paths = get_s3_paths("site_gallery", kitsa_id=site.kitsa_id)
    objects = storage.list_objects(paths.scan_prefix)

QR codes (no UUID / no MediaUploader — use paths.key directly):

    paths = get_s3_paths("qr_code", profile_type="org", profile_id=org.org_uq_id)
    storage.upload(data, paths.key, content_type="image/png")

MEDIA TYPES  (DATASTORE_BUCKET)
-----------
Type                  Required kwargs
--------------------  -------------------------------------------------------
"site_gallery"        kitsa_id, [photo_slot]
"org_gallery"         org_id, [photo_slot]
                      Note: org_gallery and org_profile_photo are SEPARATE trees.
                      Gallery deletion must never scan the org_profile_photo tree.
"org_profile_photo"   org_id
"org_logo"            org_uq_id
"user_profile_photo"  user_id
"social_org_post"     org_id, post_uq_id, user_id
"social_user_post"    user_id, post_uq_id
"qr_code"             profile_type ("org"|"site"), profile_id
"gallery_batch"       path_id, photo_slot, upload_key, is_org
                      Narrow prefix covering exactly one upload batch
                      (a single slot + UUID) within a gallery.  Used for
                      partial-failure rollback in the Google Maps sync pipeline.

DOCUMENT TYPES  (MEDIALIBRARY_BUCKET — agentic platform)
--------------
All document paths are trial-scoped (no org_id prefix).  Multiple organisations
collaborate on a single trial so org-level scoping is not meaningful here.

Type                      Required kwargs
------------------------  -------------------------------------------------------
"trial_data_hub_file"     trial_id, uuid, filename
"trial_site_activity"     trial_id, module_id, site_id, activity_id, [uuid, filename]
"trial_generated_doc"     trial_id, module_id, deliverable_id, filename
"trial_doc_template"      trial_id, module_id, deliverable_id   — per-deliverable DOCX template
"trial_research_agent"    url_hash, filename   — research-agent web-fetched cache
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import uuid as _uuid

PUBLIC = "public"


@dataclass(frozen=True)
class S3Paths:
    """Resolved S3 paths for a single media category.

    Attributes:
        base_path:    Full S3 prefix passed to ``MediaUploadRequest(base_path=...)``.
                      DATASTORE_BUCKET types always start with ``public/``.
                      MEDIALIBRARY_BUCKET types start with ``authenticated/my_trials/``.
                      MediaUploader appends ``/{uuid}/{filename}`` to produce the
                      final key.
        scan_prefix:  Full S3 prefix ending with "/", passed to
                      ``storage.list_objects()``.  For non-gallery types this is
                      simply ``base_path + "/"``.  For gallery types it covers the
                      *entire entity tree* (no slot) so callers can filter by
                      slot in Python.
        key:          Set only for single-file, UUID-free uploads that bypass
                      MediaUploader (e.g. ``qr_code``, ``trial_generated_doc``).
                      None otherwise.
    """
    base_path: str
    scan_prefix: str
    key: Optional[str] = None


def get_s3_paths(media_type: str, **kwargs) -> S3Paths:
    """Return the S3Paths for *media_type*.

    Args:
        media_type: One of the type strings listed in the module docstring.
        **kwargs:   Type-specific parameters (see module docstring table).

    Returns:
        S3Paths with ``.base_path``, ``.scan_prefix``, and optionally ``.key``.

    Raises:
        ValueError: Unknown media_type or missing required kwarg.
    """
    try:
        if media_type == "site_gallery":
            kitsa_id   = kwargs["kitsa_id"]
            photo_slot = kwargs.get("photo_slot")
            base = f"{PUBLIC}/site_profile/{kitsa_id}" + (f"/{photo_slot}" if photo_slot is not None else "")
            scan = f"{PUBLIC}/site_profile/{kitsa_id}/"
            return S3Paths(base_path=base, scan_prefix=scan)

        if media_type == "org_gallery":
            org_id     = kwargs["org_id"]
            photo_slot = kwargs.get("photo_slot")
            # org_gallery lives under org_photos/ — deliberately separate from
            # org_profile_photo (org_profile/).  Do NOT cross-scan these trees.
            base = f"{PUBLIC}/org_photos/{org_id}" + (f"/{photo_slot}" if photo_slot is not None else "")
            scan = f"{PUBLIC}/org_photos/{org_id}/"
            return S3Paths(base_path=base, scan_prefix=scan)

        if media_type == "org_profile_photo":
            org_id = kwargs["org_id"]
            base   = f"{PUBLIC}/org_profile/{org_id}"
            scan   = f"{PUBLIC}/org_profile/{org_id}/"
            return S3Paths(base_path=base, scan_prefix=scan)

        if media_type == "org_logo":
            org_uq_id = kwargs["org_uq_id"]
            base      = f"{PUBLIC}/org_logo/{org_uq_id}"
            scan      = f"{PUBLIC}/org_logo/{org_uq_id}/"
            return S3Paths(base_path=base, scan_prefix=scan)

        if media_type == "user_profile_photo":
            user_id = kwargs["user_id"]
            base    = f"{PUBLIC}/user_profile/{user_id}"
            scan    = f"{PUBLIC}/user_profile/{user_id}/"
            return S3Paths(base_path=base, scan_prefix=scan)

        if media_type == "social_org_post":
            org_id      = kwargs["org_id"]
            post_uq_id  = kwargs["post_uq_id"]
            user_id     = kwargs["user_id"]
            # user_id is part of the path so old media can be found when
            # a post is re-assigned to a different user.
            base = f"{PUBLIC}/social/posts/org/{org_id}/{post_uq_id}/{user_id}"
            scan = f"{PUBLIC}/social/posts/org/{org_id}/{post_uq_id}/{user_id}/"
            return S3Paths(base_path=base, scan_prefix=scan)

        if media_type == "social_user_post":
            user_id    = kwargs["user_id"]
            post_uq_id = kwargs["post_uq_id"]
            base = f"{PUBLIC}/social/posts/{user_id}/{post_uq_id}"
            scan = f"{PUBLIC}/social/posts/{user_id}/{post_uq_id}/"
            return S3Paths(base_path=base, scan_prefix=scan)

        if media_type == "qr_code":
            profile_type = kwargs["profile_type"]  # "org" or "site"
            profile_id   = kwargs["profile_id"]    # org_uq_id or kitsa_id
            # QR codes are deterministic single-file uploads — no UUID, no
            # MediaUploader.  The full key is returned in .key.
            full_key = f"{PUBLIC}/qr_codes/{profile_type}/{profile_id}.png"
            return S3Paths(base_path="", scan_prefix="", key=full_key)

        if media_type == "gallery_batch":
            # Narrow prefix for partial-failure rollback only.
            # Covers exactly one upload slot + UUID so that previously-stored
            # photos in other slots are never accidentally deleted.
            path_id    = kwargs["path_id"]     # kitsa_id (sites) or str(org_id) (orgs)
            photo_slot = kwargs["photo_slot"]
            upload_key = kwargs["upload_key"]
            is_org     = kwargs["is_org"]
            if is_org:
                scan = f"{PUBLIC}/org_photos/{path_id}/{photo_slot}/{upload_key}/"
            else:
                scan = f"{PUBLIC}/site_profile/{path_id}/{photo_slot}/{upload_key}/"
            return S3Paths(base_path="", scan_prefix=scan)

        # ── MEDIALIBRARY_BUCKET document types (agentic platform) ─────────
        # All paths are trial-scoped — no org_id prefix.  Multiple orgs
        # collaborate on a single trial, so org-level scoping is wrong here.

        if media_type == "trial_data_hub_file":
            trial_id  = kwargs["trial_id"]
            file_uuid = kwargs.get("uuid") or str(_uuid.uuid4())
            filename  = kwargs["filename"]
            key  = f"authenticated/my_trials/{trial_id}/data_hub/{file_uuid}/{filename}"
            scan = f"authenticated/my_trials/{trial_id}/data_hub/"
            return S3Paths(base_path=f"authenticated/my_trials/{trial_id}/data_hub/{file_uuid}", scan_prefix=scan, key=key)

        if media_type == "trial_site_activity":
            trial_id    = kwargs["trial_id"]
            module_id   = kwargs["module_id"]
            site_id     = kwargs["site_id"]
            activity_id = kwargs["activity_id"]
            file_uuid   = kwargs.get("uuid")
            filename    = kwargs.get("filename")
            scan = f"authenticated/my_trials/{trial_id}/modules/{module_id}/site_selection/sites/{site_id}/activities/{activity_id}/"
            if file_uuid and filename:
                key = f"{scan}{file_uuid}_{filename}"
                return S3Paths(base_path=scan.rstrip("/"), scan_prefix=scan, key=key)
            return S3Paths(base_path=scan.rstrip("/"), scan_prefix=scan)

        if media_type == "trial_generated_doc":
            trial_id       = kwargs["trial_id"]
            module_id      = kwargs["module_id"]
            deliverable_id = kwargs["deliverable_id"]
            filename       = kwargs["filename"]
            key  = f"authenticated/my_trials/{trial_id}/modules/{module_id}/deliverables/{deliverable_id}/generated-documents/{filename}"
            scan = f"authenticated/my_trials/{trial_id}/modules/{module_id}/deliverables/{deliverable_id}/generated-documents/"
            return S3Paths(base_path=f"authenticated/my_trials/{trial_id}/modules/{module_id}/deliverables/{deliverable_id}/generated-documents", scan_prefix=scan, key=key)

        if media_type == "trial_doc_template":
            # Templates live in MEDIALIBRARY_BUCKET, scoped per deliverable.
            trial_id       = kwargs["trial_id"]
            module_id      = kwargs["module_id"]
            deliverable_id = kwargs["deliverable_id"]
            scan = f"authenticated/my_trials/{trial_id}/modules/{module_id}/deliverables/{deliverable_id}/templates/"
            return S3Paths(base_path=scan.rstrip("/"), scan_prefix=scan)

        if media_type == "trial_research_agent":
            url_hash = kwargs["url_hash"]
            filename = kwargs["filename"]
            key  = f"authenticated/my_trials/research-agent/{url_hash}/{filename}"
            scan = f"authenticated/my_trials/research-agent/{url_hash}/"
            return S3Paths(base_path=f"authenticated/my_trials/research-agent/{url_hash}", scan_prefix=scan, key=key)

    except KeyError as exc:
        raise ValueError(
            f"get_s3_paths('{media_type}'): missing required kwarg {exc}"
        ) from exc

    raise ValueError(
        f"get_s3_paths: unknown media_type '{media_type}'. "
        "Valid DATASTORE_BUCKET types: site_gallery, org_gallery, org_profile_photo, "
        "org_logo, user_profile_photo, social_org_post, social_user_post, qr_code, "
        "gallery_batch. "
        "Valid MEDIALIBRARY_BUCKET types: trial_data_hub_file, trial_site_activity, "
        "trial_generated_doc, trial_doc_template, trial_research_agent."
    )
