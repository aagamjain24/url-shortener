import pytest
from src.services.encoder import Base62Encoder


def test_encode_decode_roundtrip():
    encoder = Base62Encoder()
    for n in [0, 1, 61, 62, 12345, 999999, 10_000_000]:
        code = encoder.encode(n)
        decoded = encoder.decode(code)
        assert decoded == n, f"Failed for {n}: {code} -> {decoded}"


def test_encode_unique():
    encoder = Base62Encoder()
    codes = {encoder.encode(i) for i in range(1000)}
    assert len(codes) == 1000


def test_zero():
    encoder = Base62Encoder()
    assert encoder.encode(0) == "0"
    assert encoder.decode("0") == 0
