from fastapi.testclient import TestClient

from mock_billers import aquaco, electroco, topupnet


def test_all_mock_health_endpoints():
    for app, expected in [
        (electroco.app, "ELECTROCO"),
        (aquaco.app, "AQUACO"),
        (topupnet.app, "TOPUPNET"),
    ]:
        response = TestClient(app).get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "biller": expected}


def test_electroco_refuse_control_returns_provider_refusal_not_http_error():
    client = TestClient(electroco.app)
    client.post("/_control", json={"mode": "refuse", "code": "MAINTENANCE"})
    response = client.post("/pay", json={
        "reference": "MOCK-REFUSE-1", "meter_number": "1234567890", "amount_piasters": 1000,
    })
    assert response.status_code == 200
    assert response.json()["success"] is False
    assert response.json()["code"] == "MAINTENANCE"
    client.post("/_control", json={"mode": "normal"})


def test_aquaco_refuse_control_returns_xml_business_refusal():
    client = TestClient(aquaco.app)
    client.post("/_control", json={"mode": "refuse", "code": "OVERPAYMENT", "ms": 0})
    response = client.post(
        "/soap/pay",
        content=("<Envelope><Body><PaymentRequest><Reference>MOCK-AQ-1</Reference>"
                 "<AccountNumber>WA12345678</AccountNumber><Amount>200.00</Amount>"
                 "</PaymentRequest></Body></Envelope>"),
        headers={"Content-Type": "application/xml"},
    )
    assert response.status_code == 200
    assert "<ErrorCode>OVERPAYMENT</ErrorCode>" in response.text
    client.post("/_control", json={"mode": "normal", "ms": 0})


def test_topupnet_duplicate_callback_mode_is_accepted():
    client = TestClient(topupnet.app)
    response = client.post("/_control", json={"mode": "duplicate_callback", "ms": 0})
    assert response.status_code == 200
    assert response.json()["mode"] == "duplicate_callback"
    client.post("/_control", json={"mode": "normal", "ms": 0})


def test_unknown_control_mode_is_rejected_by_all_mocks():
    for app in (electroco.app, aquaco.app, topupnet.app):
        response = TestClient(app).post("/_control", json={"mode": "invented"})
        assert response.status_code == 422


def test_electroco_adapter_integrates_with_mock_and_converts_piasters():
    import httpx
    from decimal import Decimal

    from paylink.modules.biller_integration.domain.result import BillerResultStatus
    from paylink.modules.biller_integration.infrastructure.electroco import ElectroCoAdapter

    mock_client = TestClient(electroco.app)
    mock_client.post("/_control", json={"mode": "normal"})

    def forward(request):
        response = mock_client.request(
            request.method, request.url.path, content=request.content,
            headers=dict(request.headers),
        )
        return httpx.Response(
            response.status_code, headers=response.headers, content=response.content,
            request=request,
        )

    adapter = ElectroCoAdapter("http://electroco.test")
    adapter._client = httpx.Client(
        transport=httpx.MockTransport(forward), base_url="http://electroco.test"
    )
    inquiry = adapter.inquire("ELECTRICITY", {"meter_number": "1234567890"})
    assert inquiry.success is True
    assert inquiry.bill_amount == Decimal("350.00")
    payment = adapter.pay(
        "INTEGRATION-EC-1", "ELECTRICITY", {"meter_number": "1234567890"},
        Decimal("10.00"),
    )
    assert payment.status == BillerResultStatus.PAID
    adapter.close()


def test_aquaco_adapter_integrates_with_mock_overpayment_refusal():
    import httpx
    from decimal import Decimal

    from paylink.modules.biller_integration.domain.result import BillerResultStatus
    from paylink.modules.biller_integration.infrastructure.aquaco import AquaCoAdapter

    mock_client = TestClient(aquaco.app)
    mock_client.post("/_control", json={"mode": "refuse", "code": "OVERPAYMENT", "ms": 0})

    def forward(request):
        response = mock_client.request(
            request.method, request.url.path, content=request.content,
            headers=dict(request.headers),
        )
        return httpx.Response(
            response.status_code, headers=response.headers, content=response.content,
            request=request,
        )

    adapter = AquaCoAdapter("http://aquaco.test")
    adapter._client = httpx.Client(
        transport=httpx.MockTransport(forward), base_url="http://aquaco.test"
    )
    result = adapter.pay(
        "INTEGRATION-AQ-1", "WATER", {"account_number": "WA12345678"},
        Decimal("200.00"),
    )
    assert result.status == BillerResultStatus.REFUSED
    assert result.code == "OVERPAYMENT"
    assert "exceeds the bill amount" in result.reason
    adapter.close()
    mock_client.post("/_control", json={"mode": "normal", "ms": 0})


def test_topupnet_adapter_integrates_with_mock_async_acceptance():
    import httpx
    from decimal import Decimal

    from paylink.modules.biller_integration.domain.result import BillerResultStatus
    from paylink.modules.biller_integration.infrastructure.topupnet import TopUpNetAdapter

    mock_client = TestClient(topupnet.app)
    mock_client.post("/_control", json={"mode": "normal", "ms": 0})

    def forward(request):
        response = mock_client.request(
            request.method, request.url.path, content=request.content,
            headers=dict(request.headers),
        )
        return httpx.Response(
            response.status_code, headers=response.headers, content=response.content,
            request=request,
        )

    adapter = TopUpNetAdapter(
        "http://topupnet.test", callback_url="http://paylink.test/callbacks/topupnet"
    )
    adapter._client = httpx.Client(
        transport=httpx.MockTransport(forward), base_url="http://topupnet.test"
    )
    result = adapter.pay(
        "INTEGRATION-TN-1", "MOBILE", {"phone_number": "01012345678"},
        Decimal("50.00"),
    )
    assert result.status == BillerResultStatus.ACCEPTED
    adapter.close()


def test_each_mock_accepts_all_declared_control_modes_and_resets_cleanly():
    modes = ("normal", "slow", "refuse", "duplicate_callback", "down")
    for app in (electroco.app, aquaco.app, topupnet.app):
        client = TestClient(app)
        for mode in modes:
            response = client.post("/_control", json={"mode": mode, "ms": 0, "code": "TEST"})
            assert response.status_code == 200
            assert response.json()["mode"] == mode
        client.post("/_control", json={"mode": "normal", "ms": 0})


def test_all_mocks_report_down_mode_as_service_unavailable():
    clients = (TestClient(electroco.app), TestClient(aquaco.app), TestClient(topupnet.app))
    requests = (
        lambda c: c.post("/inquiry", json={"meter_number": "1234567890"}),
        lambda c: c.post(
            "/soap/inquiry",
            content="<Envelope><AccountNumber>WA12345678</AccountNumber></Envelope>",
            headers={"Content-Type": "application/xml"},
        ),
        lambda c: c.post("/topup", json={
            "reference": "MOCK-DOWN-TN", "phone_number": "01012345678",
            "amount": "50.00", "callback_url": "http://localhost/callback",
        }),
    )
    for client, request in zip(clients, requests):
        client.post("/_control", json={"mode": "down"})
        assert request(client).status_code == 503
        assert client.get("/health").status_code == 200
        client.post("/_control", json={"mode": "normal", "ms": 0})


def test_topupnet_duplicate_callback_mode_sends_callback_twice(monkeypatch):
    calls = []

    class FakeAsyncClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, json, timeout):
            calls.append((url, json, timeout))
            class Response:
                status_code = 200
            return Response()

    monkeypatch.setattr(topupnet.httpx, "AsyncClient", FakeAsyncClient)
    client = TestClient(topupnet.app)
    client.post("/_control", json={"mode": "duplicate_callback", "ms": 0})
    response = client.post("/topup", json={
        "reference": "MOCK-DUP-CB-1", "phone_number": "01012345678",
        "amount": "50.00", "callback_url": "http://paylink.test/callbacks/topupnet",
    })
    assert response.status_code == 200
    assert response.json()["accepted"] is True
    assert len(calls) == 2
    assert calls[0][1]["reference"] == calls[1][1]["reference"] == "MOCK-DUP-CB-1"
    client.post("/_control", json={"mode": "normal", "ms": 0})
