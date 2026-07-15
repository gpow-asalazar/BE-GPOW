import pytest
from apps.whmcpanel.api.whmcs import getClient
from rest_framework.response import Response
from rest_framework import status


def test_getClient_success(monkeypatch):

    class MockResponse:
        def json(self):
            return {'result': 'success'}

    def mock_post(url, params, headers):
        return MockResponse()

    monkeypatch.setattr('requests.post', mock_post)

    email = "linknin3@gmail.com"
    result = getClient(email)

    assert result == {'result': 'success'}
