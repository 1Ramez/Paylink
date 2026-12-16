# Pattern note: Adapter + Factory Method (Biller Integration, Member 3)

Folder: `src/paylink/modules/biller_integration/` (supporting Decorator in the same folder).

## Problem

PayLink pays three billers whose interfaces we cannot edit: ElectroCo (REST JSON, pounds, and in
Phase 2 a new API with piasters and signed requests), AquaCo (SOAP-style XML, numeric result
codes, 2 to 4 s) and TopUpNet (REST, answers "accepted" and calls back later). Payment
Processing must treat them the same way (FR-15), a biller change must stay inside one module, and
adding a biller must not change existing modules (hard case 8, NFR-06).

## Code before (without the patterns)

The direct way puts every protocol in the payment use case:

```python
def send_to_biller(payment):
    if payment.biller_code == "ELECTROCO":
        r = httpx.post(f"{ELECTRO}/api/v1/payments", json={"reference": payment.ref, ...})
        ok = r.json()["status"] == "PAID"
    elif payment.biller_code == "AQUACO":
        xml = f"<Envelope><Body><PayBill>...</PayBill></Body></Envelope>"
        ok = ET.fromstring(httpx.post(f"{AQUA}/soap", content=xml).text)...ResultCode == "0"
    elif payment.biller_code == "TOPUPNET":
        ...
```

Every new biller or API version edits this function, the timeout and error handling are copied
into each branch, and payment code knows XML and piasters.

## AI refactoring prompt and answer

Prompt (Claude Code, Claude Opus 5.5, M3-07 in the prompt log): "One BillerGateway interface for
all billers, one integration subclass per biller that creates its own adapter, the 10 s timeout
from RulesProvider applied once for every adapter, and a common BillerResult (PAID, REFUSED,
ACCEPTED, TIMEOUT with code and reason)."

Answer: `BillerGateway` protocol (Adapter target), adapters `ElectroCoAdapter`,
`ElectroCoV2Adapter`, `AquaCoAdapter`, `TopUpNetAdapter`; abstract creator `BillerIntegration`
with the factory method `create_gateway(settings)`; `IntegrationRegistry` mapping biller codes to
integrations; `TimeoutGateway` and `LoggingGateway` decorators wrapped around every adapter by
`BillerIntegration.gateway()`.

## Critique

- Kept: the factory method lives on a class per biller, so ElectroCo v2 is a decision inside
  `ElectroCoIntegration.create_gateway` (`ELECTROCO_API_VERSION`), not a new `if` elsewhere.
- Fixed: the first error mapping turned every exception into REFUSED. That would release held
  money for a payment the biller may have taken. Now only "never reached the biller" (connection
  refused, 503 from the mock) is REFUSED; any other failure is TIMEOUT, so the payment goes to
  Unknown and is re-queried (section 2.5).
- Fixed in review: a test stub named its attribute `gateway`, which hid the template method.
- Limit: the registry is built from a list in `wiring.py`; a biller still needs one line there and
  its settings. That is the "configuration" the brief allows.

## Final code (excerpts)

```python
class BillerIntegration(ABC):                      # creator
    biller_code: str

    @abstractmethod
    def create_gateway(self, settings: BillerSettings) -> BillerGateway: ...  # factory method

    def gateway(self, settings, timeout_seconds) -> BillerGateway:
        inner = TimeoutGateway(self.create_gateway(settings), self.biller_code, timeout_seconds)
        return LoggingGateway(inner, self.biller_code)


class ElectroCoIntegration(BillerIntegration):
    biller_code = "ELECTROCO"

    def create_gateway(self, settings):
        client = make_client(settings.base_url)
        if settings.options.get("api_version", "v1") == "v2":
            return ElectroCoV2Adapter(client, settings.options["secret"])
        return ElectroCoAdapter(client)
```

Hard case 8 (`tests/hard_cases/test_hc8_new_biller.py`) adds GasCo with one `GasCoIntegration`
subclass and its settings; `BillerService`, the catalog and the other adapters are unchanged.
