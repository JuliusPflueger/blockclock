import os
import time
import unittest
from collections import Counter
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import requests

from client.api import ApiClient
from data.data_updater import DataUpdater
from data.worker import FetchWorker
from view import BlockClockApp


class FakeApi:
    def __init__(self):
        self.calls = Counter()
        self.hash = "a" * 64

    def block_hash(self, height):
        self.calls["hash"] += 1
        return self.hash

    def block_details(self, block_hash):
        self.calls["details"] += 1
        return dict(height=900000, id=block_hash, difficulty=1e14, timestamp=100, tx_count=10)

    def mempool(self, path):
        self.calls[path] += 1
        if path.startswith("/v1/block/"):
            return {"extras": {"pool": {"name": "Pool"}, "totalFees": 100000}}
        return {
            "/blocks/tip/height": 900000,
            "/v1/difficulty-adjustment": dict(progressPercent=10, remainingBlocks=1800),
            "/v1/mining/hashrate/1m": dict(currentHashrate=1e20),
            "/v1/prices": dict(USD=50000),
            "/mempool": dict(count=300, total_fee=6000),
        }[path]


def stalled(connection):
    connection.recv()
    time.sleep(120)


def serve_fake(connection):
    with patch("data.worker.ApiClient", FakeClosableApi):
        from data.worker import _serve
        _serve(connection)


class FakeClosableApi(FakeApi):
    def close(self):
        pass


class RefreshTests(unittest.TestCase):
    def test_cache_and_same_height_reorg(self):
        api = FakeApi()
        updater = DataUpdater(api)
        with patch("data.data_updater.time.monotonic", side_effect=[0, 20, 60, 600]):
            self.assertEqual(updater.fetch().total_fees_usd, 50)
            updater.fetch()
            self.assertEqual(sum(api.calls.values()), 11)
            updater.fetch()
            self.assertEqual(api.calls["details"], 1)
            api.hash = "b" * 64
            updater.fetch()
            self.assertEqual(api.calls["details"], 2)
            self.assertEqual(api.calls["/v1/prices"], 3)
            self.assertEqual(api.calls["/v1/mining/hashrate/1m"], 2)

    def test_transport_limits(self):
        api = ApiClient()
        self.addCleanup(api.close)
        with patch.object(api.session, "get") as get:
            response = get.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_content.return_value = [b"x" * 16384] * 129
            with self.assertRaises(ValueError):
                api.mempool("/mempool")
            self.assertEqual(get.call_args.kwargs["timeout"], (4, 8))
            get.return_value.__exit__.assert_called_once()
            response.raise_for_status.side_effect = requests.HTTPError()
            with self.assertRaises(requests.HTTPError):
                api.mempool("/mempool")

    def test_stalled_process_recovers(self):
        worker = FetchWorker()
        self.addCleanup(worker.close)
        with patch("data.worker._serve", stalled):
            worker.start_fetch()
            self.assertIsNone(worker.poll())
            with self.assertRaises(RuntimeError):
                worker.start_fetch()
            worker.deadline = 0
            with self.assertRaises(TimeoutError):
                worker.poll()
            worker.close()
        with patch("data.worker._serve", serve_fake):
            worker.start_fetch()
            self.assertTrue(worker.connection.poll(10))
            self.assertEqual(worker.poll().block_height, 900000)

    def test_backoff_status_failure_and_recovery(self):
        app = BlockClockApp.__new__(BlockClockApp)
        app.root = Mock()
        app.label_last_updated = Mock()
        app.label_last_block_time = Mock()
        app.label_block_height = Mock()
        app.enabled_infos = app.detail_cards = []
        app.last_successful_refresh = "—"
        app.delay = 20
        with TemporaryDirectory() as directory, patch.dict(os.environ, {"BLOCKCLOCK_STATUS_FILE": directory + "/status"}):
            for seconds in (20, 40, 80, 160, 300, 300):
                app._finish_refresh(False)
                app.root.after.assert_called_with(seconds * 1000, app.update_data)
            with patch("view.status_reporter.report_success", side_effect=OSError()), self.assertLogs():
                app._finish_refresh(DataUpdater(FakeApi()).fetch())
            app.root.after.assert_called_with(20000, app.update_data)
            self.assertEqual(app.root.after.call_count, 7)
