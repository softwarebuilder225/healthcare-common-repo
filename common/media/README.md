# Media Layer — Architecture & S3 Key Reference

## Overview

All media uploads in the Kitsa backend flow through a three-layer stack:

```
Route handler
    └── MediaUploader  (_common/common/media/uploader.py)
            └── S3MediaStorage  (_common/common/media/storage.py)
                    └── S3 bucket  (name from AWS SSM)
```

Media for photos, videos, documents, and QR codes is served via CloudFront distributions backed by S3 buckets whose names are resolved at runtime from SSM Parameter Store.

---

## S3 Buckets

| Bucket setting | SSM path | Contents |
|---|---|---|
| `settings.DATASTORE_BUCKET` | `/{PROJECT}/{STAGE}/s3/website/datastore/bucket_name` | All photos, videos, QR codes |
| `settings.MEDIALIBRARY_BUCKET` | `/{PROJECT}/{STAGE}/s3/website/medialibrary/bucket_name` | Documents / PDFs |
| `settings.EHR_DATA_BUCKET` | `/{PROJECT}/{STAGE}/s3/ehr_data/bucket_name` | EHR / FHIR pipeline data (read-only from app layer) |

---

## DATASTORE_BUCKET — Full Key Map

All keys follow the pattern:

```
{access_level}/{base_path}/{uuid}/{filename}
```

`access_level` is one of `public`, `authenticated`, `private`, or `org`.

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

The upload helper is `_common/common/utils/utils_documents.py → upload_document_to_s3(file_data, key)`.  
The caller is responsible for supplying the full key. There are currently no active callers from the API layer — the function exists for future use.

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
