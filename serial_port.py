import serial

PORT = "COM3"
BAUD = 9600

_ser = None
_buf = ""


def open_port(port=PORT, baud=BAUD):
    global _ser
    try:
        _ser = serial.Serial(port, baud, timeout=0)
        return True
    except serial.SerialException:
        _ser = None
        return False


def close_port():
    global _ser
    if _ser is not None:
        _ser.close()
        _ser = None


def send_command(cmd):
    if _ser is not None:
        try:
            _ser.write((cmd + "\n").encode())
        except serial.SerialException:
            pass


def read_distance():
    global _buf
    if _ser is None:
        return None
    dist = None
    try:
        _buf += _ser.read(_ser.in_waiting).decode(errors="ignore")
    except serial.SerialException:
        return None
    *lines, _buf = _buf.split("\n")
    for line in lines:
        line = line.strip()
        if line.startswith("DIST:"):
            try:
                dist = int(line[5:])
            except ValueError:
                pass
    return dist