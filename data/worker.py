"""Run one fetch at a time, with a deadline even for a stuck DNS lookup."""
import logging
import multiprocessing
import time

from client.api import ApiClient
from data.data_updater import DataUpdater


def _serve(connection):
    api = ApiClient()
    updater = DataUpdater(api)
    try:
        while connection.recv():
            try:
                result = updater.fetch()
            except Exception:
                logging.exception("Blockclock refresh failed")
                result = False
            connection.send(result)
    except (EOFError, BrokenPipeError):
        pass
    finally:
        api.close()
        connection.close()


class FetchWorker:
    def __init__(self):
        self.process = None
        self.deadline = None

    def start_fetch(self):
        if self.process is not None and self.connection.closed:
            self.close()
            if self.process is not None:
                raise RuntimeError("Previous network process is still stopping")
        if self.deadline is not None:
            raise RuntimeError("Refresh already running")
        if self.process is None:
            context = multiprocessing.get_context("spawn")
            self.connection, child = context.Pipe()
            process = context.Process(target=_serve, args=(child,), daemon=True)
            try:
                process.start()
            except Exception:
                self.connection.close()
                raise
            finally:
                child.close()
            self.process = process
        self.connection.send(True)
        self.deadline = time.monotonic() + 90

    def poll(self):
        """Return None while pending, False on failure, or a fresh snapshot."""
        if self.connection.poll():
            result = self.connection.recv()
            self.deadline = None
            return result
        if time.monotonic() >= self.deadline:
            raise TimeoutError("Refresh exceeded 90 seconds")
        return None

    def close(self):
        if self.process is None:
            return
        self.connection.close()
        if self.process.is_alive():
            self.process.kill()
        self.process.join(timeout=0.5)
        if self.process.is_alive():
            logging.error("Network process did not exit yet")
            return
        self.process.close()
        self.process = None
        self.deadline = None
