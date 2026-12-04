# Industry Core Hub: E2E test

The hub's end-to-end test for [Tractus-X TestLab](https://github.com/eclipse-tractusx/tractusx-testlab), built from
the [Industry Core Hub spec](https://eclipse-tractusx.github.io/tutorial-resources/e2e-testing/specs/industry-core-hub/)
of the E2E testing tutorial. `index.yaml` is the manifest, `tests/` holds one file per test, `schemas/` the JSON schemas
the answers are held to (the AAS shell descriptor, and the hub's own answers with the required fields of its OpenAPI).

| Test | What it proves |
|---|---|
| `register_and_share.yaml` | one call to the hub is enough: a shared catalog part is found by the partner in the owner's registry, through the owner's connector |
| `unknown_part_is_not_found.yaml` | the hub creates nothing on its own |
| `catalog_part_round_trip.yaml` | the part management API keeps, changes and removes a catalog part; a deleted part answers 404 |
| `partner_and_mapping.yaml` | the hub knows the partner (409 when it is registered twice) and maps a part to the partner's own part id |
| `serialized_part_share_and_unshare.yaml` | a shared serialized part reaches the partner, and unsharing takes it back |
| `hub_misses_unshared_twin.yaml` | as a consumer, the hub invents no twin |

Not yet here: `hub_consumes_partner_twin.yaml` of the spec (the hub finds a twin TestLab offers as a partner). It needs a
registry offered on the partner's side, which neither the developer toolbox nor a single local dataspace provides yet.

## Run it

Variables: `hub_url` (the backend API with its path prefix, e.g. `https://ichub.example.org/v1`), `owner_bpnl` (the
hub's BPN, the manufacturer id of the parts) and `engine_bpnl` (the partner's BPN), plus TestLab's connector and
registry variables for both sides.

```bash
pip install "tractusx-testlab==1.0.0a25"
testlab validate tck/e2e/index.yaml
testlab compile tck/e2e/index.yaml -o e2e.tck
testlab run e2e.tck --config run-config.yaml --yes \
  --var hub_url=https://ichub.example.org/v1 --var owner_bpnl=BPNL000000000001 --var engine_bpnl=BPNL000000000002
```

In CI, [`.github/workflows/e2e-test.yml`](../../.github/workflows/e2e-test.yml) validates and compiles it on every pull
request with the tutorial's reusable workflow. It does not run the tests yet (`run-in-toolbox: false`): the developer
toolbox has no submodel server and does not deploy the hub.
