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

import json

from managers.addons_service.mcp_addon.v1.connector_info import build_connector_info, describe_connector


def config(values: dict):
    """A stand-in for ConfigManager.get_config over a flat dict of dotted keys."""
    def get_config(key, default=None):
        return values.get(key, default)
    return get_config


def connector(role: str, dialect: str | None, host: str = "http://edc", secret: str = "s3cr3t") -> dict:
    values = {
        f"{role}.connector.controlplane.hostname": host,
        f"{role}.connector.controlplane.managementPath": "/management",
        f"{role}.connector.controlplane.protocolPath": "/api/v1/dsp",
        f"{role}.connector.controlplane.apiKeyHeader": "X-Api-Key",
        f"{role}.connector.controlplane.apiKey": secret,
    }
    if dialect is not None:
        values[f"{role}.connector.dataspace.version"] = dialect
    return values


class TestDescribeConnector:

    def test_neptune_is_edc_1_0_with_management_api_v4(self):
        out = describe_connector(config(connector("consumer", "neptune")), "consumer")
        assert out["sdk_dialect"] == "neptune"
        assert out["edc"] == "Tractus-X EDC 1.0"
        assert out["management_api"] == "v4"
        assert out["dataspace_protocol"] == "DSP 2025-1"
        assert out["management_url"] == "http://edc/management"
        assert out["dsp_url"] == "http://edc/api/v1/dsp"

    def test_saturn_is_edc_0_11_and_later(self):
        out = describe_connector(config(connector("provider", "saturn")), "provider")
        assert out["management_api"] == "v3"
        assert out["dataspace_protocol"] == "DSP 2025-1"
        assert "0.11" in out["edc"]

    def test_missing_dialect_defaults_to_jupiter_like_the_connector_setup(self):
        out = describe_connector(config(connector("provider", None)), "provider")
        assert out["sdk_dialect"] == "jupiter"
        assert out["dataspace_protocol"] == "DSP 0.8"

    def test_unknown_dialect_is_reported_not_guessed(self):
        out = describe_connector(config(connector("consumer", "pluto")), "consumer")
        assert out["sdk_dialect"] == "pluto"
        assert out["edc"] == "unknown"

    def test_trailing_slash_on_hostname(self):
        out = describe_connector(config(connector("consumer", "saturn", host="https://cp.example/")), "consumer")
        assert out["dsp_url"] == "https://cp.example/api/v1/dsp"

    def test_no_hostname_gives_no_urls(self):
        values = connector("consumer", "saturn")
        del values["consumer.connector.controlplane.hostname"]
        out = describe_connector(config(values), "consumer")
        assert out["management_url"] is None and out["dsp_url"] is None


class TestBuildConnectorInfo:

    def values(self, consumer="neptune", provider="neptune", bpn="BPNL000000000001"):
        return {"bpn": bpn, "hostname": "http://ichub:9000",
                **connector("consumer", consumer), **connector("provider", provider)}

    def test_names_the_own_participant_from_the_partner_table(self):
        partners = [{"bpnl": "BPNL000000000002", "name": "Alice"}, {"bpnl": "BPNL000000000001", "name": "Bob"}]
        info = build_connector_info(config(self.values()), partners, "/addons/mcp-addon/mcp")
        assert info["participant"] == {"bpnl": "BPNL000000000001", "name": "Bob"}
        assert info["mcp_path"] == "/addons/mcp-addon/mcp"
        assert info["summary"] == "Bob: Tractus-X EDC 1.0 (neptune)"

    def test_without_partners_falls_back_to_the_bpnl(self):
        info = build_connector_info(config(self.values()), None)
        assert info["participant"]["name"] is None
        assert info["summary"].startswith("BPNL000000000001: ")

    def test_mixed_versions_during_a_migration_are_shown_per_role(self):
        info = build_connector_info(config(self.values(consumer="neptune", provider="saturn")), [])
        assert info["consumer_connector"]["management_api"] == "v4"
        assert info["provider_connector"]["management_api"] == "v3"
        assert "consumer Tractus-X EDC 1.0 (neptune)" in info["summary"]
        assert "provider Tractus-X EDC 0.11 and later (0.x) (saturn)" in info["summary"]

    def test_empty_bpn_is_none(self):
        info = build_connector_info(config(self.values(bpn="")), [])
        assert info["participant"]["bpnl"] is None
        assert info["summary"].startswith("this IC-Hub: ")

    def test_never_returns_secrets(self):
        info = build_connector_info(config(self.values()), [])
        dumped = json.dumps(info)
        assert "s3cr3t" not in dumped
        assert "apiKey" not in dumped and "X-Api-Key" not in dumped
