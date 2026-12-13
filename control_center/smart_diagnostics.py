"""Normalize collector diagnostics without exposing raw command output."""
REASONS=("disabled","worker_missing","binary_missing","no_devices","permission_denied","timeout","unsupported","invalid_output","command_failed","reported")
def diagnostic(enabled, worker_alive=None, binary_available=None, device_count=None, reason=None):
    def flag(value):
        return value if type(value) is bool else None
    count=device_count if type(device_count) is int and 0<=device_count<=256 else None
    if enabled is False:
        reason="disabled"
    elif worker_alive is False:
        reason="worker_missing"
    elif binary_available is False:
        reason="binary_missing"
    elif count==0:
        reason="no_devices"
    if reason not in REASONS:
        reason=None
    return {"enabled":flag(enabled),"worker_alive":flag(worker_alive),"binary_available":flag(binary_available),
            "device_count":count,"reason":reason,
            "status":"partial" if enabled is True and worker_alive is True and binary_available is True and count and reason=="reported" else "unavailable"}
