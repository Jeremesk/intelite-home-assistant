"""Small in-memory diagnostics for the Intelite controller."""
from datetime import datetime, timezone


class InteliteDiagnostics:
    """Track the last successful exchange and the most recent error."""

    def __init__(self):
        self.last_success = None
        self.last_operation = None
        self.last_error = None
        self.last_error_time = None
        self.detected = False
        self.rssi = None
        self.connectable = False

    def update_bluetooth(self, info):
        """Record the latest Bluetooth advertisement for this controller."""
        self.detected = True
        self.rssi = getattr(info, "rssi", None)
        self.connectable = bool(getattr(info, "connectable", False))

    def mark_unavailable(self):
        """Mark the controller as no longer detected."""
        self.detected = False
        self.connectable = False
        self.rssi = None

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def record_success(self, operation):
        """Record a successful GATT operation and clear the previous error."""
        self.last_success = self._now()
        self.last_operation = operation
        self.last_error = None
        self.last_error_time = None

    def record_error(self, operation, error):
        """Record an operation failure without losing the last success time."""
        self.last_operation = operation
        self.last_error = f"{type(error).__name__}: {error}"
        self.last_error_time = self._now()

    def as_dict(self):
        """Return a JSON-serializable diagnostic snapshot."""
        return {
            "last_success": self.last_success,
            "last_operation": self.last_operation,
            "last_error": self.last_error,
            "last_error_time": self.last_error_time,
            "detected": self.detected,
            "rssi": self.rssi,
            "connectable": self.connectable,
        }
