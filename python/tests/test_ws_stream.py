from __future__ import annotations

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from metprob.ws_stream import (
    ExponentialBackoffPolicy,
    HeartbeatFrame,
    MetarObservationEvent,
    PosteriorUpdateEvent,
    build_subscribe_frame,
    decode_stream_frame,
)


class TestWebSocketStreamProtocol(unittest.TestCase):
    def test_subscribe_frame_validation(self) -> None:
        msg = build_subscribe_frame(["rjtt", " egll "], channels=["posterior_update"])
        parsed = json.loads(msg)
        self.assertEqual(parsed["op"], "subscribe")
        self.assertEqual(parsed["stations"], ["RJTT", "EGLL"])
        self.assertEqual(parsed["channels"], ["posterior_update"])

        with self.assertRaises(ValueError):
            build_subscribe_frame([])
        with self.assertRaises(ValueError):
            build_subscribe_frame(["RJTT"], channels=["invalid_channel"])

    def test_decode_posterior_update_and_lookahead_guard(self) -> None:
        raw = json.dumps(
            {
                "channel": "posterior_update",
                "station": "rjtt",
                "target_local_date": "2027-01-02",
                "trigger_source": "SPECI_RJTT_0530Z",
                "as_of_ms": 1798781400000,
                "available_ms": 1798781400380,
                "provenance_sha256": "a4f18c902b7e4d139c05f8a21e66b310",
                "distribution": {"mu": 11.85, "sigma": 1.04, "gamma": 1.18, "nu": 6.5},
            }
        )
        ev = decode_stream_frame(raw)
        self.assertIsInstance(ev, PosteriorUpdateEvent)
        assert isinstance(ev, PosteriorUpdateEvent)
        self.assertEqual(ev.station, "RJTT")
        self.assertEqual(ev.available_ms - ev.as_of_ms, 380)
        self.assertGreater(ev.distribution.exceedance_prob(13.0), 0.15)

        bad_lookahead = json.dumps(
            {
                "channel": "posterior_update",
                "station": "RJTT",
                "target_local_date": "2027-01-02",
                "as_of_ms": 1798781400500,
                "available_ms": 1798781400100,
                "provenance_sha256": "a4f18c902b7e4d139c05f8a21e66b310",
                "distribution": {"mu": 11.85, "sigma": 1.04, "gamma": 1.18, "nu": 6.5},
            }
        )
        with self.assertRaises(ValueError):
            decode_stream_frame(bad_lookahead)

    def test_decode_metar_and_heartbeat(self) -> None:
        metar_raw = json.dumps(
            {
                "channel": "metar_observation",
                "station": "EGLL",
                "observed_ms": 1798780800000,
                "received_ms": 1798780812400,
                "temp_c": 8.9,
                "dewpoint_c": 4.2,
                "report_type": "METAR",
                "raw_metar": "METAR EGLL 011020Z AUTO 24011KT 9999 FEW028 09/04 Q1018",
            }
        )
        m = decode_stream_frame(metar_raw)
        self.assertIsInstance(m, MetarObservationEvent)
        assert isinstance(m, MetarObservationEvent)
        self.assertAlmostEqual(m.temp_c, 8.9)

        hb = decode_stream_frame(b'{"channel":"heartbeat","server_ms":1798780820000}')
        self.assertIsInstance(hb, HeartbeatFrame)

    def test_exponential_backoff_capped(self) -> None:
        policy = ExponentialBackoffPolicy(initial_delay_ms=250, max_delay_ms=4_000, multiplier=2.0)
        self.assertEqual([policy.delay_ms_for_attempt(i) for i in range(6)], [250, 500, 1000, 2000, 4000, 4000])


if __name__ == "__main__":
    unittest.main()
