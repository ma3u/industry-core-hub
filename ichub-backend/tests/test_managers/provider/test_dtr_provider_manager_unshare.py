#################################################################################
# Eclipse Tractus-X - Industry Core Hub Backend
#
# Copyright (c) 2026 Matthias Buchhorn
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

from unittest.mock import Mock
from uuid import UUID

import pytest
from tractusx_sdk.industry.models.aas.v3 import Result, ShellDescriptor

from managers.enablement_services.provider.dtr_provider_manager import DtrProviderManager
from tools.exceptions import ExternalAPIError, NotFoundError

AAS_ID = UUID("6c9a4a3e-1b2c-4d5e-8f90-123456789abc")
OWNER = "BPNL00000003AYRE"
PARTNER = "BPNL00000003AZQP"
OTHER = "BPNL0000000001AB"


def _key(bpn):
    return {"type": "GlobalReference", "value": bpn}


def _shell(*specific_asset_ids):
    return ShellDescriptor.model_validate({"id": AAS_ID.urn, "specificAssetIds": list(specific_asset_ids)})


def _asset_id(name, value, *bpns):
    return {
        "name": name,
        "value": value,
        "supplementalSemanticIds": [],
        "externalSubjectId": {"type": "ExternalReference", "keys": [_key(b) for b in bpns]},
    }


def _manager(shell):
    manager = object.__new__(DtrProviderManager)  # no DTR or connector: only aas_service is used
    manager.aas_service = Mock()
    manager.aas_service.get_asset_administration_shell_descriptor_by_id.return_value = shell
    manager.aas_service.update_asset_administration_shell_descriptor.return_value = None
    return manager


def _bpns(shell, name):
    sa_id = next(s for s in shell.specific_asset_ids if s.name == name)
    return [k.value for k in sa_id.external_subject_id.keys]


class TestRemoveBpnsFromShellDescriptor:
    def test_removes_the_partner_and_keeps_the_others(self):
        shell = _shell(
            _asset_id("manufacturerPartId", "MPI-1", OWNER, PARTNER, OTHER),
            _asset_id("partInstanceId", "SN-1", PARTNER),
        )
        manager = _manager(shell)

        assert manager.remove_bpns_from_shell_descriptor(AAS_ID, [PARTNER], OWNER) is True

        assert _bpns(shell, "manufacturerPartId") == [OWNER, OTHER]
        # left without any partner: visible to the manufacturer only
        assert _bpns(shell, "partInstanceId") == [OWNER]
        # the DTR rejects an empty list on write
        assert all(s.supplemental_semantic_ids is None for s in shell.specific_asset_ids)
        manager.aas_service.update_asset_administration_shell_descriptor.assert_called_once_with(
            shell_descriptor=shell, aas_identifier=AAS_ID.urn, bpn=OWNER
        )

    def test_never_removes_the_manufacturer(self):
        shell = _shell(_asset_id("manufacturerPartId", "MPI-1", OWNER))
        manager = _manager(shell)

        assert manager.remove_bpns_from_shell_descriptor(AAS_ID, [OWNER], OWNER) is False

        assert _bpns(shell, "manufacturerPartId") == [OWNER]
        manager.aas_service.update_asset_administration_shell_descriptor.assert_not_called()

    def test_not_shared_changes_nothing(self):
        shell = _shell(_asset_id("manufacturerPartId", "MPI-1", OWNER, OTHER))
        manager = _manager(shell)

        assert manager.remove_bpns_from_shell_descriptor(AAS_ID, [PARTNER], OWNER) is False

        manager.aas_service.update_asset_administration_shell_descriptor.assert_not_called()

    def test_filter_limits_the_asset_ids(self):
        shell = _shell(
            _asset_id("manufacturerPartId", "MPI-1", OWNER, PARTNER),
            _asset_id("partInstanceId", "SN-1", PARTNER),
        )
        manager = _manager(shell)

        assert manager.remove_bpns_from_shell_descriptor(
            AAS_ID, [PARTNER], OWNER, asset_id_names_filter=["partInstanceId"]
        ) is True

        assert _bpns(shell, "manufacturerPartId") == [OWNER, PARTNER]
        assert _bpns(shell, "partInstanceId") == [OWNER]

    def test_unknown_shell_is_not_found(self):
        manager = _manager(Result.model_validate({"messages": []}))

        with pytest.raises(NotFoundError):
            manager.remove_bpns_from_shell_descriptor(AAS_ID, [PARTNER], OWNER)

    def test_registry_error_on_update_is_reported(self):
        shell = _shell(_asset_id("manufacturerPartId", "MPI-1", OWNER, PARTNER))
        manager = _manager(shell)
        manager.aas_service.update_asset_administration_shell_descriptor.return_value = Result.model_validate(
            {"messages": []}
        )

        with pytest.raises(ExternalAPIError):
            manager.remove_bpns_from_shell_descriptor(AAS_ID, [PARTNER], OWNER)
