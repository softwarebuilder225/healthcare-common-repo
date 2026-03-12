# Media Layer — Architecture & S3 Key Reference

## S3 Path Conventions — Single Source of Truth

All S3 key and prefix construction lives in **[`s3_paths.py`](s3_paths.py)**.
No handler may hard-code a bucket path string directly.

```python
from common.media.s3_paths import get_s3_paths

# Upload — base_path is the full prefix; pass directly to MediaUploadRequest
paths = get_s3_paths("site_gallery", kitsa_id=site.kitsa_id, photo_slot=photo_id)
MediaUploadRequest(base_path=paths.base_path, ...)

# Scan / delete — scan_prefix is ready to pass to storage.list_objects()
paths = get_s3_paths("org_gallery", org_id=org.id)
storage.list_objects(paths.scan_prefix)

# Cleanup old media via MediaUploader
uploader.cleanup_old_media(scan_prefix=paths.scan_prefix, exclude_keys=new_keys)

# QR codes — paths.key is the full deterministic S3 key (no UUID)
paths = get_s3_paths("qr_code", profile_type="org", profile_id=org.org_uq_id)
storage.upload(data, paths.key, content_type="image/png")
```

For **DATASTORE_BUCKET** types, `base_path` and `scan_prefix` start with `public/`.
`MediaUploader` appends `/{uuid}/{filename}` to `base_path` to produce the final key — it no
longer needs an `access_level` argument.

For **MEDIALIBRARY_BUCKET** types, paths start with `authenticated/my_trials/` (authenticated, trial-scoped, no org prefix).
Use `MediaBucketS3Storage()` directly — do not use `MediaUploader` for documents.

### DATASTORE_BUCKET types

| `media_type` | Required kwargs | `.key` set? |
|---|---|---|
| `"site_gallery"` | `kitsa_id`, `[photo_slot]` | No |
| `"org_gallery"` | `org_id`, `[photo_slot]` | No |
| `"org_profile_photo"` | `org_id` | No |
| `"org_logo"` | `org_uq_id` | No |
| `"user_profile_photo"` | `user_id` | No |
| `"social_org_post"` | `org_id`, `post_uq_id`, `user_id` | No |
| `"social_user_post"` | `user_id`, `post_uq_id` | No |
| `"qr_code"` | `profile_type`, `profile_id` | Yes |
| `"gallery_batch"` | `path_id`, `photo_slot`, `upload_key`, `is_org` | No — scan only |

### MEDIALIBRARY_BUCKET types (agentic platform)

| `media_type` | Required kwargs | `.key` set? |
|---|---|---|
| `"trial_data_hub_file"` | `trial_id`, `filename`, `[uuid]` | Yes |
| `"trial_site_activity"` | `trial_id`, `module_id`, `site_id`, `activity_id`, `[uuid, filename]` | Yes (when uuid+filename given) |
| `"trial_generated_doc"` | `trial_id`, `module_id`, `deliverable_id`, `filename` | Yes |
| `"trial_doc_template"` | `trial_id`, `module_id`, `deliverable_id` | No — scan only |
| `"trial_research_agent"` | `url_hash`, `filename` | Yes |

```
Route handler
    └── MediaUploader  (_common/common/media/uploader.py)
            └── DataStoreBucketStorage  (_common/common/media/storage.py)
                    └── S3MediaStorage (base class)
                            └── S3 bucket  (settings.DATASTORE_BUCKET)
```

Alternatively, handlers may instantiate `DataStoreBucketStorage` directly for operations like listing or deleting objects without using `MediaUploader`.

For document library operations in other repos, use `MediaBucketS3Storage` which targets `settings.MEDIALIBRARY_BUCKET`.

Media for photos, videos, documents, and QR codes is served via CloudFront distributions backed by S3 buckets whose names are resolved at runtime from SSM Parameter Store.

---

## S3 Buckets

| Bucket setting | SSM path | Contents |
|---|---|---|
| `settings.DATASTORE_BUCKET` | `/{PROJECT}/{STAGE}/s3/website/datastore/bucket_name` | All photos, videos, QR codes |
| `settings.MEDIALIBRARY_BUCKET` | `/{PROJECT}/{STAGE}/s3/website/medialibrary/bucket_name` | Documents / PDFs |
| `settings.EHR_DATA_BUCKET` | `/{PROJECT}/{STAGE}/s3/ehr_data/bucket_name` | EHR / FHIR pipeline data (read-only from app layer) |

### Storage Classes

| Class | Bucket | Usage |
|---|---|---|
| `DataStoreBucketStorage` | `DATASTORE_BUCKET` | **Use this** for all user-uploaded media (photos, videos, posts, profiles, QR codes). This is the default storage used by `MediaUploader`. |
| `MediaBucketS3Storage` | `MEDIALIBRARY_BUCKET` | Use in other repos for document library and shared media resources. |
| `S3MediaStorage` | *(abstract base)* | Base class — don't instantiate directly. Subclass to specify bucket. |

**Example:**
```python
from common.media.storage import DataStoreBucketStorage

storage = DataStoreBucketStorage()
objects = storage.list_objects("public/site_profile/123/")
storage.delete_objects(objects)
```

---

## DATASTORE_BUCKET — Full Key Map

All keys follow the pattern:

```
{base_path}/{uuid}/{filename}
```

`base_path` always starts with `public/` and is the full prefix from
`S3Paths.base_path`.  `MediaUploader` appends `/{uuid}/{filename}` to produce
the final key.

### Site photos

| Source | Key pattern |
|---|---|
| User gallery upload | `public/site_profile/{kitsa_id}/{photo_id}/{uuid}/photo_{variant}.webp` |
| Google Maps sync | `public/site_profile/{kitsa_id}/{slot_index}/{uuid}/photo_{variant}.webp` |

`photo_id` / `slot_index` are integers 1–10 (slot position, not a DB id).  
Image variants: `original`, `thumbnail`, `medium`.

Handler: `src-backend-app/profiles/sites/photos/handler_profile_site_photo_upload.py`  
Sync: `src-backend-app/profiles/common/google_maps/sync/handler_profile_google_maps_sync.py`

### Organisation photos

| Source | Key pattern |
|---|---|
| User gallery upload | `public/org_photos/{org_id}/{photo_id}/{uuid}/photo_{variant}.webp` |
| Google Maps sync | `public/org_photos/{org_id}/{slot_index}/{uuid}/photo_{variant}.webp` |
| Profile / header photo | `public/org_profile/{org_id}/{uuid}/photo_{variant}.webp` |

> **Important**: User gallery photos and Google Maps synced gallery photos both live under `org_photos/`.
> The standalone profile/header photo lives under `org_profile/` (no slot number in path).
> These two trees must not be mixed — the gallery deletion logic sweeps the `org_photos/` tree only.

Handler: `src-backend-app/profiles/org/photos/handler_profile_org_photo_upload.py`  
Profile photo: `src-backend-app/profiles/org/profile_photo/handler_profile_org_profile_photo_upload.py`

### User profile photo

| Source | Key pattern |
|---|---|
| User upload | `public/user_profile/{user_id}/{uuid}/photo_{variant}.webp` |

Handler: `src-backend-app/profiles/user/info/handler_put_user_profile_photo.py`

### Social post media

| Source | Key pattern |
|---|---|
| Org post (image) | `public/social/posts/org/{org_id}/{post_uq_id}/{user_id}/{uuid}/photo_{variant}.webp` |
| User post (image) | `public/social/posts/{user_id}/{post_uq_id}/{uuid}/photo_{variant}.webp` |
| Video / document | Same path, `{uuid}/{original_filename}` at end |

Handler: `src-backend-app/social/posts/write/upload_media.py`

### QR codes

| Source | Key pattern |
|---|---|
| Org QR code | `public/qr_codes/org/{org_uq_id}.png` |
| Site QR code | `public/qr_codes/site/{kitsa_id}.png` |

Generator: `_common/common/media/qrcode.py`

### Authenticated / private media (served via signed CloudFront URLs)

Keys are built via config helpers:

```python
settings.get_authenticated_s3_key(file_path)  # → "authenticated/{file_path}"
settings.get_private_s3_key(file_path)         # → "private/{file_path}"
settings.get_org_s3_key(file_path)             # → "org/{file_path}"
```

Used in: `src-backend-app/media/authenticated_media_routes.py`

---

## MEDIALIBRARY_BUCKET — Key Map

All document paths are **trial-scoped** — no `org_id` prefix.  Multiple organisations
collaborate on a single trial, so org-level scoping is not meaningful.

Upload helper: `_common/common/utils/utils_documents.py → upload_document_to_s3(file_data, key, content_type)`  
Storage class: `MediaBucketS3Storage()` from `_common/common/media/storage.py`

```python
from common.media.s3_paths import get_s3_paths
from common.media.storage import MediaBucketS3Storage

# Upload a data hub file
paths = get_s3_paths("trial_data_hub_file", trial_id=42, filename="protocol.pdf")
MediaBucketS3Storage().upload(file_bytes, paths.key, content_type="application/pdf")

# Resolve a per-deliverable template
paths = get_s3_paths("trial_doc_template", trial_id=42, module_id=3, deliverable_id=7)
objects = MediaBucketS3Storage().list_objects(paths.scan_prefix)
```

### Data hub files

| Source | Key pattern |
|---|---|
| User upload | `authenticated/my_trials/{trial_id}/data_hub/{uuid}/{filename}` |

Handler: `src-backend-app/my_trials/data_hub/operations/handler_my_trials_data_hub_add.py`

### Site feasibility activity documents

| Source | Key pattern |
|---|---|
| User upload | `authenticated/my_trials/{trial_id}/modules/{module_id}/site_selection/sites/{site_id}/activities/{activity_id}/{uuid}_{filename}` |

Scan prefix (all docs for an activity): `authenticated/my_trials/{trial_id}/modules/{module_id}/site_selection/sites/{site_id}/activities/{activity_id}/`

Handlers: `src-backend-app/site_selection/site_feasibility/activity/operations/handler_site_activity_add.py`  
`src-backend-app/site_selection/site_feasibility/activity/operations/handler_site_activity_edit.py`  
`src-backend-app/site_selection/site_feasibility/activity/operations/handler_site_activity_delete.py`

### Generated documents

| Source | Key pattern |
|---|---|
| Generate pipeline output | `authenticated/my_trials/{trial_id}/modules/{module_id}/deliverables/{deliverable_id}/generated-documents/{trial_id}_document_{timestamp}.docx` |

Produced by: `src-backend-app/my_trials/generate/new_doc/stage_doc_filler.py → fill_document_template()`  
Used by both new-doc and existing-doc pipelines.

### DOCX templates (per deliverable)

| Source | Key pattern |
|---|---|
| User-uploaded template | `authenticated/my_trials/{trial_id}/deliverables/{deliverable_id}/templates/protocol_template.docx` |
| Global fallback | `authenticated/templates/protocol_template_default.docx` |

Resolved by: `src-backend-app/my_trials/generate/util/template_resolver.py → resolve_template_key(trial_id, module_id, deliverable_id, s3_client)`  
Fallback order: deliverable-specific template → global default → programmatic in-memory template.

### Research agent cache

| Source | Key pattern |
|---|---|
| Web-fetched document | `authenticated/my_trials/research-agent/{url_hash}/{filename}` |

Handler: `src-backend-app/my_trials/knowledge_base/research_agent/handler_kb_research_agent_add.py`

### Document access endpoint

All MEDIALIBRARY documents are served via:

```
GET /documents/{s3_key}
```

Route: `src-backend-app/document/document_routes.py`  
Security: JWT authentication, path must start with `authenticated/my_trials/`.  No `active_org_id` required.

URL helper: `settings.s3_key_to_medialibrary_url(key)` — converts an S3 key to a CloudFront-backed URL.

---

## Image Variants

| Category | Variants produced |
|---|---|
| `profile` | `original`, `thumbnail`, `medium` |
| `gallery` | `original`, `thumbnail`, `medium` |
| `qrcode` | `original` (1024×1024, PNG) |
| `full_size` | `original` only |
| `video_hd` | `1080p`, `720p`, `480p` (mp4) |
| `video_compressed` | `720p`, `480p` (mp4) |
| `video_social` | `720p` (mp4) |

Configuration lives in `uploader.py → get_media_variants()` and `config_settings.py`.

---

## Deletion / Replacement Logic

When an upload replaces existing photos (e.g. user re-uploads slot 2), the handler:

1. Scans S3 with `storage.list_objects(prefix)` — returns **all** keys under the prefix, paginating through every result page.
2. Extracts `photo_id` from `path_parts[0]` after stripping the entity prefix.
3. Uploads new photos first, commits DB, **then** deletes old S3 objects and DB records.

The prefix used per entity type:

| Entity | Deletion scan prefix |
|---|---|
| Site photos (all sources) | `public/site_profile/{kitsa_id}/` |
| Org gallery photos (all sources) | `public/org_photos/{org_id}/` |

> Org profile/header photos (`public/org_profile/{org_id}/`) are **not** touched by gallery deletion — only by the dedicated profile photo delete handler.
