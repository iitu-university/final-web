"""Check how access tokens are issued and which tokens are rejected (SEC-01)."""

import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import jwt

import security
from config import settings

SECRET = "unit-test-secret-key-long-enough-for-hs256-and-for-the-hs512-check"
OTHER_SECRET = "another-secret-key-that-is-also-32-chars-long"


def encode(claims=None, *, key=SECRET, algorithm=security.ALGORITHM, **overrides):
    now = datetime.now(UTC)
    payload = {
        "sub": "42",
        "iss": security.ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=15),
    }
    payload.update(claims or {})
    payload.update(overrides)
    payload = {name: value for name, value in payload.items() if value is not None}
    return jwt.encode(payload, key, algorithm=algorithm)


class AccessTokenTests(unittest.TestCase):
    def setUp(self) -> None:
        # A fixed key keeps the tests independent of the generated local secret.
        self.enterContext(
            patch.multiple(settings, secret_key=SECRET, access_token_minutes=15)
        )

    def test_round_trip_returns_user_id(self):
        token = security.create_access_token(42)
        self.assertEqual(security.read_access_token(token), 42)

    def test_issued_claims(self):
        claims = jwt.decode(
            security.create_access_token(7),
            SECRET,
            algorithms=[security.ALGORITHM],
            issuer=security.ISSUER,
        )
        self.assertEqual(claims["sub"], "7")
        self.assertEqual(claims["iss"], security.ISSUER)
        self.assertEqual(claims["exp"] - claims["iat"], 15 * 60)

    def test_lifetime_follows_settings(self):
        with patch.object(settings, "access_token_minutes", 1):
            claims = jwt.decode(
                security.create_access_token(7),
                SECRET,
                algorithms=[security.ALGORITHM],
                issuer=security.ISSUER,
            )
        self.assertEqual(claims["exp"] - claims["iat"], 60)

    def test_largest_bigint_id_is_accepted(self):
        token = encode(sub=str(security.MAX_USER_ID))
        self.assertEqual(security.read_access_token(token), security.MAX_USER_ID)

    def test_expired_token(self):
        past = datetime.now(UTC) - timedelta(hours=1)
        token = encode(iat=past, exp=past + timedelta(minutes=15))
        with self.assertRaises(jwt.ExpiredSignatureError):
            security.read_access_token(token)

    def test_foreign_signature(self):
        with self.assertRaises(jwt.InvalidSignatureError):
            security.read_access_token(encode(key=OTHER_SECRET))

    def test_tampered_payload(self):
        header, _, signature = security.create_access_token(42).split(".")
        forged = encode(sub="1").split(".")[1]
        with self.assertRaises(jwt.InvalidSignatureError):
            security.read_access_token(f"{header}.{forged}.{signature}")

    def test_other_algorithm_is_refused(self):
        with self.assertRaises(jwt.InvalidAlgorithmError):
            security.read_access_token(encode(algorithm="HS512"))

    def test_unsigned_token_is_refused(self):
        unsigned = jwt.encode(
            {"sub": "42", "iss": security.ISSUER, "exp": datetime.now(UTC)},
            None,
            algorithm="none",
        )
        with self.assertRaises(jwt.InvalidTokenError):
            security.read_access_token(unsigned)

    def test_wrong_issuer(self):
        with self.assertRaises(jwt.InvalidIssuerError):
            security.read_access_token(encode(iss="someone-else"))

    def test_required_claims(self):
        for claim in ("exp", "sub", "iss"):
            with self.subTest(claim=claim):
                with self.assertRaises(jwt.MissingRequiredClaimError):
                    security.read_access_token(encode({claim: None}))

    def test_subject_must_be_a_user_id(self):
        subjects = [
            "",
            "abc",
            "-1",
            "+1",
            "0",
            "1.5",
            " 42",
            "42 ",
            "١٢",  # Arabic-Indic digits pass str.isdecimal() but are not ASCII
            str(security.MAX_USER_ID + 1),
            "9" * 20,
        ]
        for subject in subjects:
            with self.subTest(subject=subject):
                with self.assertRaises(jwt.InvalidTokenError):
                    security.read_access_token(encode(sub=subject))

    def test_non_string_subject(self):
        with self.assertRaises(jwt.InvalidTokenError):
            security.read_access_token(encode(sub=42))


if __name__ == "__main__":
    unittest.main()
