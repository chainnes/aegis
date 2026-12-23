# REFERENCE STARTER CODE — tiny MAVLink v1 HEARTBEAT packer.
# Not a full MAVLink stack. Not flight-certified.
# CRC_EXTRA for HEARTBEAT (msgid 0) is 50.

MAVLINK_STX_V1 = 0xFE
MSG_ID_HEARTBEAT = 0
CRC_EXTRA_HEARTBEAT = 50
MAV_TYPE_QUADROTOR = 2
MAV_AUTOPILOT_GENERIC = 0
MAV_STATE_ACTIVE = 4


def _crc_accumulate(byte, crc):
    tmp = byte ^ (crc & 0xFF)
    tmp ^= (tmp << 4) & 0xFF
    return ((crc >> 8) ^ (tmp << 8) ^ (tmp << 3) ^ (tmp >> 4)) & 0xFFFF


def _crc(data, extra):
    crc = 0xFFFF
    for byte in data:
        crc = _crc_accumulate(byte, crc)
    return _crc_accumulate(extra, crc)


def pack_heartbeat(seq=0, system_id=1, component_id=1, custom_mode=0, base_mode=0):
    """Return a MAVLink v1 HEARTBEAT frame as bytes."""
    payload = bytearray(9)
    payload[0] = custom_mode & 0xFF
    payload[1] = (custom_mode >> 8) & 0xFF
    payload[2] = (custom_mode >> 16) & 0xFF
    payload[3] = (custom_mode >> 24) & 0xFF
    payload[4] = MAV_TYPE_QUADROTOR
    payload[5] = MAV_AUTOPILOT_GENERIC
    payload[6] = base_mode
    payload[7] = MAV_STATE_ACTIVE
    payload[8] = 3  # mavlink_version

    header = bytearray(
        [
            len(payload),
            seq & 0xFF,
            system_id & 0xFF,
            component_id & 0xFF,
            MSG_ID_HEARTBEAT,
        ]
    )
    checksum = _crc(header + payload, CRC_EXTRA_HEARTBEAT)
    frame = bytearray([MAVLINK_STX_V1]) + header + payload
    frame.append(checksum & 0xFF)
    frame.append((checksum >> 8) & 0xFF)
    return bytes(frame)
