#################################################################################
# Eclipse Tractus-X - Industry Core Hub Backend
#
# Copyright (c) 2026 Contributors to the Eclipse Foundation
#
# See the NOTICE file(s) distributed with this work for additional
# information regarding copyright ownership.
#
# This program and the accompanying materials are made available under the
# terms of the Apache License, Version 2.0 which is available at
# https://www.apache.org/licenses/LICENSE-2.0.
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND,
# either express or implied. See the
# License for the specific language govern in permissions and limitations
# under the License.
#
# SPDX-License-Identifier: Apache-2.0
#################################################################################

# Which participant and which connectors this IC-Hub stands for.
#
# An MCP client can be connected to several IC-Hubs at once (one per participant
# or dataspace). get_connector_info lets it tell them apart: the own BPNL, the
# consumer and provider connectors and the EDC generation behind each, as the
# Tractus-X SDK dialect ("dataspace version") configured for it.
#
# Read from the configuration only: no dataspace calls. Secrets (API keys,
# client secrets) are never part of the result.

from typing import Any, Callable

# SDK dialect -> what it talks to. Keep in sync with tractusx_sdk.dataspace
# (services/connector/<dialect>).
DIALECTS: dict[str, dict[str, str]] = {
    "jupiter": {
        "edc": "Tractus-X EDC 0.8 to 0.10",
        "management_api": "v3",
        "dataspace_protocol": "DSP 0.8",
    },
    "saturn": {
        "edc": "Tractus-X EDC 0.11 and later (0.x)",
        "management_api": "v3",
        "dataspace_protocol": "DSP 2025-1",
    },
    "neptune": {
        "edc": "Tractus-X EDC 1.0",
        "management_api": "v4",
        "dataspace_protocol": "DSP 2025-1",
    },
}

_UNKNOWN = {"edc": "unknown", "management_api": "unknown", "dataspace_protocol": "unknown"}

# The same default as connector.py / the consumer service use when the key is missing.
_DEFAULT_DIALECT = "jupiter"


def _join(base: Any, path: Any) -> str | None:
    if not base:
        return None
    base = str(base).rstrip("/")
    return f"{base}{path}" if path else base


def describe_connector(get_config: Callable[..., Any], role: str) -> dict[str, Any]:
    """Describe the consumer or provider connector of this IC-Hub (no secrets)."""
    prefix = f"{role}.connector"
    dialect = str(get_config(f"{prefix}.dataspace.version", default=_DEFAULT_DIALECT) or _DEFAULT_DIALECT).lower()
    host = get_config(f"{prefix}.controlplane.hostname", default=None)
    return {
        "sdk_dialect": dialect,
        **DIALECTS.get(dialect, _UNKNOWN),
        "management_url": _join(host, get_config(f"{prefix}.controlplane.managementPath", default=None)),
        "dsp_url": _join(host, get_config(f"{prefix}.controlplane.protocolPath", default=None)),
    }


def build_connector_info(
        get_config: Callable[..., Any],
        partners: list[dict] | None = None,
        mcp_path: str | None = None,
) -> dict[str, Any]:
    """Who this IC-Hub is and which connectors it uses.

    get_config: ConfigManager.get_config (or a stand-in in tests).
    partners:   list_known_partners() output, to name the own BPNL; may be None.
    mcp_path:   the MCP endpoint path (addons.mcp_addon.mount_path); the public host is
                not always the configured hostname, so it is not prefixed.
    """
    bpnl = get_config("bpn", default=None) or None
    name = None
    for partner in partners or []:
        if bpnl and partner.get("bpnl") == bpnl:
            name = partner.get("name")
            break
    consumer = describe_connector(get_config, "consumer")
    provider = describe_connector(get_config, "provider")
    same = consumer["sdk_dialect"] == provider["sdk_dialect"]
    return {
        "participant": {"bpnl": bpnl, "name": name},
        "ichub_hostname": get_config("hostname", default=None),
        "mcp_path": mcp_path,
        "consumer_connector": consumer,
        "provider_connector": provider,
        "summary": (
            f"{name or bpnl or 'this IC-Hub'}: "
            + (f"{consumer['edc']} ({consumer['sdk_dialect']})" if same else
               f"consumer {consumer['edc']} ({consumer['sdk_dialect']}), "
               f"provider {provider['edc']} ({provider['sdk_dialect']})")
        ),
    }
