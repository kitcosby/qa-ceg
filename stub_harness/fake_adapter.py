"""Deterministic fake client used only to test the stub runner contract."""
class Response:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self.data = data


class FakeClient:
    def get(self, path):
        return Response(200, ("fixture-client:" + path).encode("utf-8"))


def create_client(profile, fixture_root):
    return FakeClient()


def adapter(method, route, fixture_data):
    """Fake GET adapter for CLI contract tests; never calls BibleApp."""
    if method != "GET":
        raise AssertionError("fake adapter only accepts GET")
    import json
    body = json.dumps({"route": route, "fixture": fixture_data}, sort_keys=True).encode("utf-8")
    return Response(200, body)
