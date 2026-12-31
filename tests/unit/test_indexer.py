"""Unit tests for pipeline.indexer helpers that need no Qdrant connection."""

from pipeline.indexer import version_skew_warning


class TestVersionSkewWarning:
    def test_same_version_ok(self):
        assert version_skew_warning("1.18.0", "1.18.3") is None

    def test_one_minor_apart_ok(self):
        assert version_skew_warning("1.18.0", "1.17.2") is None
        assert version_skew_warning("1.17.0", "1.18.2") is None

    def test_client_far_ahead_warns(self):
        msg = version_skew_warning("1.18.0", "1.14.1")
        assert msg is not None
        assert "1.18" in msg and "1.14.1" in msg

    def test_client_far_behind_warns(self):
        assert version_skew_warning("1.14.0", "1.18.3") is not None

    def test_major_mismatch_warns(self):
        assert version_skew_warning("2.0.0", "1.18.3") is not None
