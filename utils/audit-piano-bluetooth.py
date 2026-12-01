"""Audit the Piano Windows Bluetooth ACPI resources in an iASL-disassembled DSDT."""
import argparse
import re
from pathlib import Path


def block(text, kind, name):
    match = re.search(r"(?m)^([ ]*)" + kind + r" \(" + name + r"(?:\)|,)", text)
    if not match:
        raise ValueError(f"missing {kind} {name}")
    return text[match.start():text.index("\n" + match[1] + "}", match.end())]


def number(value):
    if value == "Zero":
        return 0
    if value == "One":
        return 1
    return int(value, 0)


def audit(text):
    radio = block(text, "Device", "BTH0")
    uart = block(text, "Device", "UR15")
    pins = block(block(text, "Device", "PM01"), "Method", "PMIQ")
    for token in ('"QCOMF18C"', "FlowControlHardware", "DataBitsEight", "StopBitsOne", "ParityTypeNone", "UR15", "PM01", "SOCP"):
        if token not in radio:
            raise ValueError(f"BTH0 lacks {token}")
    if not re.search(r"UartSerialBusV2\s*\(0x0001C200,", radio):
        raise ValueError("unexpected Bluetooth startup baud rate")
    for token in ('"QCOMF18B"', '"QUP_2_SE_6_4W"', "0x00898000", "0x000001ED"):
        if token not in uart:
            raise ValueError(f"UR15 lacks {token}")
    match = re.search(r'GpioIo\s*\([^)]*PM01[^)]*\)\s*\{\s*(0x[0-9A-Fa-f]+)\s*\}', radio)
    if not match:
        raise ValueError("missing PM01 Bluetooth enable line")
    pin = int(match[1], 16)
    for row in re.findall(r"Package \(0x06\)\s*\{([^{}]+)\}", pins):
        start, sid, _, periph, count, gpio = map(number, (v.strip() for v in row.split(",")))
        if start <= pin < start + count:
            if (sid, periph, gpio, pin - start) != (5, 0x8A, 2, 0):
                raise ValueError(f"pin {pin:#x} resolves to an unexpected PMIC peripheral")
            return f"UR15 at 0x898000, 115200 8N1 RTS/CTS; PM01 pin {pin:#x} -> SID 5, peripheral 0x8a, GPIO 3"
    raise ValueError(f"PM01 pin {pin:#x} has no PMIQ mapping")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dsl", type=Path)
    args = parser.parse_args()
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", args.dsl.read_text(), flags=re.S)
    print(audit(source))
