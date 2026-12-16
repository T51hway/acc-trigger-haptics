"""Isolated test doubles for the Qt panel tests (no ACC, HID, or proxy files)."""

import time


class FakeRunner:
    instances = []

    def __init__(self, log):
        self.log = log
        self.started = False
        self.alive = False
        self.writer = False
        self.state_dict = {"acc": False, "pad": False,
                           "driving": False, "message": ""}
        self.drive_requests = []
        self.stop_requests = 0
        FakeRunner.instances.append(self)

    def start(self):
        self.started = True
        self.alive = True

    def is_alive(self):
        return self.alive

    def state(self):
        return dict(self.state_dict)

    def set_drive(self, wanted):
        self.drive_requests.append(bool(wanted))

    def request_stop(self):
        self.stop_requests += 1

    def writer_alive(self):
        return self.writer


class FakeTelemetry:
    default_available = True

    def __init__(self, log=None):
        self.closed = False
        self.calls = 0
        self.available = self.default_available

    def latest(self):
        self.calls += 1
        return object() if self.available else None

    def close(self):
        self.closed = True


class FakeEngine:
    def __init__(self, tuning):
        self.tuning = tuning
        self.resets = 0

    def update(self, snap, now=None):
        return (0.1, 0.0, 0.0, 0.0)

    def reset(self):
        self.resets += 1

    def set_tuning(self, tuning):
        self.tuning = tuning


class AliveThread:
    def __init__(self, alive=True):
        self.alive = alive

    def is_alive(self):
        return self.alive


class FakePadDriver:
    instances = []
    default_connected_state = True
    default_start_error = None

    def __init__(self, log=None):
        self.log = log
        self.generation = 0
        self.write_error_generation = 0
        self.zeros = 0
        self.started = False
        self.connected_state = FakePadDriver.default_connected_state
        self.start_error = FakePadDriver.default_start_error
        self.stopped = False
        self.disabled = False
        self._thread = None
        self.stuck_on_stop = False
        FakePadDriver.instances.append(self)

    def start(self):
        if self.start_error is not None:
            raise self.start_error
        self.started = True

    def status(self):
        connected = self.started and self.connected_state
        return {
            "connected": connected,
            "write_error_generation": self.write_error_generation,
            "writer_error_generation": 0,
            "last_error": None,
            "last_sent": (10, 0, 0, 0),
        }

    def set_vibration(self, *values):
        self.generation += 1
        return self.generation

    def wait_write_ack(self, generation, timeout):
        return True

    def request_zero(self):
        self.zeros += 1
        return self.zeros

    def wait_zero_ack(self, request_id, timeout):
        return True

    def disable_reconnect(self):
        self.disabled = True
        return self.stop()

    def stop(self):
        self.stopped = True
        self.started = False
        if self.stuck_on_stop:
            self._thread = AliveThread(True)
            return False
        self._thread = None
        return True


def wait_until(app, predicate, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return predicate()
