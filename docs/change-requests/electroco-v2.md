# Change request: ElectroCo API v2 (work item 16, Member 3)

## The change
ElectroCo moves to API v2:
- the fields have new names;
- amounts are sent and returned in piasters, not pounds;
- every request is signed with HMAC-SHA256 over `timestamp + "." + body`.

The rule for this change is that only the ElectroCo integration may change.

## How the design absorbs it
- **Adapter + Factory Method** (see `docs/patterns/adapter-factory-method.md`). Payment code
  only sees the `BillerGateway` port. `ElectroCoIntegration.create_gateway()` is the only place
  that chooses a concrete adapter. Since v2 is one more adapter class, catalog, payment, wallet,
  fee and route code never notice the switch.
- **Version choice.** The integration reads `api_version` from its options
  (`ELECTROCO_API_VERSION=v1|v2`, default `v1`) and the secret from `ELECTROCO_V2_SECRET`.
- **Rollback.** Switching back is a configuration change, not a deploy.
- **Money conversion stays at the edge.** Pounds are converted to piasters, and back, only
  inside `electroco_v2.py`. The rest of PayLink keeps `Decimal` pounds.

## Files changed (commits 3b1ca74 red, 345e428 green, 924d69a cleanup)

| File | Change |
|------|--------|
| `src/paylink/modules/biller_integration/infrastructure/electroco_v2.py` | new: v2 adapter (field mapping, piasters, signing) |
| `src/paylink/modules/biller_integration/infrastructure/electroco.py` | `create_gateway()` picks v1 or v2 from `api_version` |
| `tests/biller_integration/test_electroco_v2.py` | new: v2 tests (written first, red) |
| `src/paylink/modules/biller_integration/infrastructure/signing.py` | cleanup: HMAC helper shared with TopUpNet |
| `infrastructure/topupnet.py`, `routes/callbacks.py` (biller_integration) | cleanup only: use the shared helper, no behaviour change |

The mock ElectroCo serves v1 and v2 side by side (`mock_billers/electroco.py`). It was written
before the change, as part of work item 11.

## Evidence that nothing else changed
- No file outside `biller_integration/` changed. `git diff 3b1ca74^ 345e428 --stat` lists only
  the two ElectroCo files and the new test.
- The cleanup commit touched TopUpNet only to share the signing code. That is a refactor with no
  behaviour change: its tests passed unchanged before and after.
- Every existing test, including the v1 adapter tests and hard cases 3, 6 and 8, passed without
  edits after the switch.

## Limits
- One `ELECTROCO_API_VERSION` setting covers the whole deployment. Running v1 and v2 for
  different services at the same time would need the option per service in the catalog.
- The v2 secret comes from an environment variable. A production system would read it from a
  secret store.
