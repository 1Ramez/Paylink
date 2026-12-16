"""Mock biller services for testing.

Each mock runs as a standalone FastAPI service with controllable behavior.
See docs/billers/contracts.md for the mock control API.

Control modes:
- normal: immediate success
- slow: delay response by X ms
- refuse: refuse all requests with code
- duplicate_callback: send callback twice (TopUpNet)
- down: return 503 Service Unavailable
"""
