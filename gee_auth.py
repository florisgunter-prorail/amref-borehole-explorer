"""Google Earth Engine authentication helpers.

The app must remain usable even when GEE credentials are not yet configured,
so ``initialize_ee`` returns a status tuple instead of raising. Callers should
treat GEE layers as optional overlays that are skipped when ``ready`` is False.
"""
from __future__ import annotations

import json
import os
from typing import Tuple

import streamlit as st


def _load_service_account_from_secrets() -> dict | None:
    try:
        if "gee_service_account" in st.secrets:
            return dict(st.secrets["gee_service_account"])
    except Exception:
        return None
    return None


def _load_service_account_from_env() -> dict | None:
    raw = os.environ.get("GEE_SERVICE_ACCOUNT_JSON")
    if not raw:
        return None
    try:
        if os.path.isfile(raw):
            with open(raw, "r", encoding="utf-8") as handle:
                return json.load(handle)
        return json.loads(raw)
    except Exception:
        return None


def resolve_project() -> str | None:
    """Find a Google Cloud project id to use with Earth Engine.

    Earth Engine's Python API requires an associated Cloud project when
    initialising via Application Default Credentials. We accept (in order):
    the ``GEE_PROJECT`` env var, the ``GOOGLE_CLOUD_PROJECT`` env var, and a
    ``gee_project`` key in Streamlit secrets.
    """
    for env_key in ("GEE_PROJECT", "GOOGLE_CLOUD_PROJECT"):
        value = os.environ.get(env_key)
        if value:
            return value

    try:
        value = st.secrets.get("gee_project") if hasattr(st, "secrets") else None
        if value:
            return str(value)
    except Exception:
        return None

    return None


@st.cache_resource(show_spinner=False)
def initialize_ee() -> Tuple[bool, str | None]:
    """Initialize Earth Engine once per session.

    Returns a ``(ready, error_message)`` tuple. ``ready`` is ``True`` when
    ``ee.Initialize`` has succeeded via any of the supported credential
    sources. When ``ready`` is ``False`` the caller should hide GEE layers and
    surface ``error_message`` in the UI.

    Credential resolution order:

    1. Service-account JSON in the ``gee_service_account`` Streamlit secret.
    2. Service-account JSON referenced by the ``GEE_SERVICE_ACCOUNT_JSON``
       environment variable (either a file path or the raw JSON string).
    3. Application Default Credentials (ADC) + a Cloud project id.
    """
    try:
        import ee
    except ImportError as exc:
        return False, f"earthengine-api is not installed: {exc}"

    project = resolve_project()

    for loader in (_load_service_account_from_secrets, _load_service_account_from_env):
        info = loader()
        if not info:
            continue
        try:
            credentials = ee.ServiceAccountCredentials(
                info["client_email"],
                key_data=json.dumps(info),
            )
            kwargs = {"project": project} if project else {}
            ee.Initialize(credentials, **kwargs)
            return True, None
        except Exception as exc:
            return False, f"Service account credentials rejected: {exc}"

    try:
        if project:
            ee.Initialize(project=project)
        else:
            ee.Initialize()
        return True, None
    except Exception as exc:
        hint = (
            "Set GEE_PROJECT (or GOOGLE_CLOUD_PROJECT) to your Cloud project id "
            "and ensure Application Default Credentials are configured, or "
            "provide a service account via GEE_SERVICE_ACCOUNT_JSON / the "
            "[gee_service_account] Streamlit secret."
        )
        return False, f"Earth Engine not authenticated: {exc}. {hint}"
