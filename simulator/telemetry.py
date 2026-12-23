"""Telemetry publishers: HTTP, optional MQTT, and newline-delimited JSON."""

from __future__ import annotations

import json
import os
import socket
from typing import Any, Iterable
from urllib import error, request


NOTICE = "SYNTHETIC SAMPLE TELEMETRY STREAM"


def encode_frame(frame: dict[str, Any]) -> str:
    return json.dumps(frame, separators=(",", ":"), ensure_ascii=True)


def publish_http(url: str, frame: dict[str, Any], timeout_s: float = 5.0) -> int:
    """POST one telemetry frame to the AEGIS backend."""
    body = encode_frame(frame).encode("utf-8")
    req = request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "X-AEGIS-Synthetic": "true"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout_s) as response:
            return int(response.status)
    except error.HTTPError as exc:
        return int(exc.code)


def publish_stdout(frame: dict[str, Any]) -> None:
    print(encode_frame(frame), flush=True)


class MqttPublisher:
    """Minimal MQTT 3.1.1 publisher using the standard library.

    This is a tiny QoS 0 publisher for local demos. It is not a full MQTT stack.
    If no broker is configured, publish() is a no-op.
    """

    def __init__(
        self,
        host: str | None = None,
        port: int = 1883,
        topic: str = "aegis/telemetry",
        client_id: str = "aegis-sim",
    ) -> None:
        self.host = host or os.environ.get("AEGIS_MQTT_BROKER") or ""
        self.port = int(os.environ.get("AEGIS_MQTT_PORT", port))
        self.topic = os.environ.get("AEGIS_MQTT_TOPIC", topic)
        self.client_id = client_id
        self._sock: socket.socket | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.host)

    def connect(self) -> bool:
        if not self.enabled:
            return False
        sock = socket.create_connection((self.host, self.port), timeout=3.0)
        payload = self._encode_connect()
        sock.sendall(payload)
        ack = sock.recv(4)
        if len(ack) < 4 or ack[0] != 0x20:
            sock.close()
            raise ConnectionError("MQTT CONNACK not received")
        self._sock = sock
        return True

    def publish(self, frame: dict[str, Any]) -> bool:
        if not self.enabled:
            return False
        if self._sock is None:
            self.connect()
        assert self._sock is not None
        packet = self._encode_publish(self.topic, encode_frame(frame).encode("utf-8"))
        self._sock.sendall(packet)
        return True

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.sendall(bytes([0xE0, 0x00]))
            except OSError:
                pass
            self._sock.close()
            self._sock = None

    def _encode_connect(self) -> bytes:
        protocol = b"\x00\x04MQTT\x04\x02\x00\x3c"
        client = self.client_id.encode("utf-8")
        payload = protocol + len(client).to_bytes(2, "big") + client
        return bytes([0x10]) + self._remaining_length(len(payload)) + payload

    def _encode_publish(self, topic: str, payload: bytes) -> bytes:
        topic_bytes = topic.encode("utf-8")
        variable = len(topic_bytes).to_bytes(2, "big") + topic_bytes + payload
        return bytes([0x30]) + self._remaining_length(len(variable)) + variable

    @staticmethod
    def _remaining_length(length: int) -> bytes:
        encoded = bytearray()
        while True:
            digit = length % 128
            length //= 128
            if length > 0:
                digit |= 0x80
            encoded.append(digit)
            if length == 0:
                break
        return bytes(encoded)


def stream_frames(
    frames: Iterable[dict[str, Any]],
    *,
    http_url: str | None = None,
    mqtt: MqttPublisher | None = None,
    stdout: bool = True,
) -> int:
    count = 0
    publisher = mqtt or MqttPublisher()
    try:
        if publisher.enabled:
            publisher.connect()
        for frame in frames:
            if stdout:
                publish_stdout(frame)
            if http_url:
                publish_http(http_url, frame)
            if publisher.enabled:
                publisher.publish(frame)
            count += 1
    finally:
        publisher.close()
    return count
