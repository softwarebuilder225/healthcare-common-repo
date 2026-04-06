import base64
from typing import Dict
import boto3
import logging
from datetime import datetime, timedelta, timezone
from common.utils.config_settings import get_settings

# Configure logging
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# KMS-backed JWKS helpers
# ─────────────────────────────────────────────────────────────────────────────

# In-process caches (reset on Lambda cold-start / process restart)
_kms_key_arns_cache: Dict[str, dict] = {}          # cache_key → {"current": arn, "previous": arn}
_kms_key_arns_expiry: Dict[str, datetime] = {}     # cache_key → expiry datetime

_kms_public_key_cache: Dict[str, object] = {}      # key_arn → RSAPublicKey object
_kms_public_key_expiry: Dict[str, datetime] = {}   # key_arn → expiry datetime

KMS_ARN_CACHE_TTL_SECONDS       = 1800   # 30 minutes – after rotation, new logins use new key within 30 min
                                         # (lower = faster emergency rotation propagation, 30 min is a reasonable trade-off)
KMS_PUBLIC_KEY_CACHE_TTL_SECONDS = 86400 # 24 hours – KMS asymmetric key material is immutable;
                                         # same ARN always returns the same public key bytes, safe to cache long-term


def get_kms_key_arns(project_name: str, stage: str) -> Dict[str, str]:
    """
    Return {"current": arn, "previous": arn} for the JWKS auth signing keys.

    Values come from SSM parameters:
        /{project_name}/{stage}/jwt/jwks/current_key_arn
        /{project_name}/{stage}/jwt/jwks/previous_key_arn

    Results are cached for KMS_ARN_CACHE_TTL_SECONDS (10 min).  Call
    invalidate_kms_arns_cache() to force a re-fetch (e.g. on unknown kid).
    """
    cache_key    = f"kms_arns_{project_name}_{stage}"
    current_time = datetime.now(timezone.utc)

    if (
        cache_key in _kms_key_arns_cache
        and cache_key in _kms_key_arns_expiry
        and current_time < _kms_key_arns_expiry[cache_key]
    ):
        return _kms_key_arns_cache[cache_key]

    try:
        settings = get_settings()
        session  = boto3.session.Session(region_name=settings.ENV_REGION)
        ssm      = session.client("ssm")

        current_param_name  = f"/{project_name}/{stage}/jwt/jwks/current_key_arn"
        previous_param_name = f"/{project_name}/{stage}/jwt/jwks/previous_key_arn"

        response = ssm.get_parameters(Names=[current_param_name, previous_param_name])
        params   = {p["Name"]: p["Value"] for p in response["Parameters"]}

        arns = {
            "current":  params.get(current_param_name,  ""),
            "previous": params.get(previous_param_name, ""),
        }

        _kms_key_arns_cache[cache_key]  = arns
        _kms_key_arns_expiry[cache_key] = current_time + timedelta(seconds=KMS_ARN_CACHE_TTL_SECONDS)
        logger.info(f"Fetched KMS key ARNs for {project_name}/{stage}")
        return arns

    except Exception as e:
        logger.error(f"Error fetching KMS key ARNs from SSM: {e}")
        # Return cached value even if expired rather than hard-failing
        if cache_key in _kms_key_arns_cache:
            return _kms_key_arns_cache[cache_key]
        raise


def invalidate_kms_arns_cache(project_name: str, stage: str) -> None:
    """Force the next call to get_kms_key_arns() to re-fetch from SSM."""
    cache_key = f"kms_arns_{project_name}_{stage}"
    _kms_key_arns_cache.pop(cache_key, None)
    _kms_key_arns_expiry.pop(cache_key, None)


def get_kms_public_key(key_arn: str):
    """
    Return the cryptography RSAPublicKey object for the given KMS key ARN.

    The DER-encoded public key is fetched from KMS via get_public_key() and
    cached for KMS_PUBLIC_KEY_CACHE_TTL_SECONDS (1 hour).

    If key_arn is empty or the KMS call fails, raises ValueError so callers
    can fall back gracefully.
    """
    if not key_arn:
        raise ValueError("key_arn must not be empty")

    current_time = datetime.now(timezone.utc)

    if (
        key_arn in _kms_public_key_cache
        and key_arn in _kms_public_key_expiry
        and current_time < _kms_public_key_expiry[key_arn]
    ):
        return _kms_public_key_cache[key_arn]

    try:
        from cryptography.hazmat.primitives.serialization import load_der_public_key
        from cryptography.hazmat.backends import default_backend

        settings = get_settings()
        session  = boto3.session.Session(region_name=settings.ENV_REGION)
        kms      = session.client("kms")

        response     = kms.get_public_key(KeyId=key_arn)
        der_bytes    = response["PublicKey"]
        public_key   = load_der_public_key(der_bytes, backend=default_backend())

        _kms_public_key_cache[key_arn]  = public_key
        _kms_public_key_expiry[key_arn] = current_time + timedelta(seconds=KMS_PUBLIC_KEY_CACHE_TTL_SECONDS)
        logger.info(f"Fetched and cached KMS public key for {key_arn}")
        return public_key

    except Exception as e:
        logger.error(f"Error fetching KMS public key for {key_arn}: {e}")
        raise ValueError(f"Could not fetch KMS public key: {e}") from e


def build_jwk_from_key_arn(key_arn: str) -> dict:
    """
    Return a JWK dict (for inclusion in a JWKS response) derived from the
    RSA public key stored in KMS under key_arn.
    """
    public_key  = get_kms_public_key(key_arn)
    pub_numbers = public_key.public_numbers()

    n_bytes = pub_numbers.n.to_bytes(
        (pub_numbers.n.bit_length() + 7) // 8, byteorder="big"
    )
    e_bytes = pub_numbers.e.to_bytes(
        (pub_numbers.e.bit_length() + 7) // 8, byteorder="big"
    )

    return {
        "kty"    : "RSA",
        "alg"    : "RS256",
        "use"    : "sig",
        "key_ops": ["verify"],
        "kid"    : key_arn,
        "n"      : base64.urlsafe_b64encode(n_bytes).decode("utf-8").rstrip("="),
        "e"      : base64.urlsafe_b64encode(e_bytes).decode("utf-8").rstrip("="),
    }
