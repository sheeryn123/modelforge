"""Tests for API key generation, validation, and scope checking."""
import pytest
from app.core.api_keys import check_scope, extract_prefix, generate_api_key
from app.core.security import hash_api_key, verify_api_key_hash
from app.config import settings


class TestAPIKeyGeneration:
    def test_generate_key_has_prefix(self):
        key = generate_api_key()
        assert key.startswith(settings.API_KEY_PREFIX)

    def test_generate_key_length(self):
        key = generate_api_key()
        expected_len = len(settings.API_KEY_PREFIX) + settings.API_KEY_LENGTH
        assert len(key) == expected_len

    def test_keys_are_unique(self):
        keys = {generate_api_key() for _ in range(100)}
        assert len(keys) == 100

    def test_extract_prefix(self):
        key = generate_api_key()
        prefix = extract_prefix(key)
        assert key.startswith(prefix)
        assert len(prefix) == len(settings.API_KEY_PREFIX) + 8


class TestAPIKeyHashing:
    def test_hash_and_verify(self):
        key = generate_api_key()
        hashed = hash_api_key(key)
        assert verify_api_key_hash(key, hashed)

    def test_wrong_key_fails(self):
        key1 = generate_api_key()
        key2 = generate_api_key()
        hashed = hash_api_key(key1)
        assert not verify_api_key_hash(key2, hashed)


class TestScopeChecking:
    def test_wildcard_scope(self):
        assert check_scope(["*"], "anything")
        assert check_scope(["*"], "registry:read")

    def test_exact_match(self):
        assert check_scope(["inference", "registry:read"], "inference")
        assert check_scope(["inference", "registry:read"], "registry:read")

    def test_no_match(self):
        assert not check_scope(["inference"], "registry:read")

    def test_prefix_wildcard(self):
        assert check_scope(["registry:*"], "registry:read")
        assert check_scope(["registry:*"], "registry:write")
        assert not check_scope(["registry:*"], "inference")

    def test_empty_scopes(self):
        assert not check_scope([], "anything")
