import errno
import socket
import time

import dht
import network
from machine import Pin

from wifi_config import DHT_GPIO, LED_ACTIVE_HIGH, LED_GPIO, WIFI_PASSWORD, WIFI_SSID


def connect_wifi(wlan):
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        deadline = time.ticks_add(time.ticks_ms(), 20000)
        while not wlan.isconnected():
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise OSError("Nie udało się połączyć z Wi-Fi")
            time.sleep_ms(250)
    return wlan.ifconfig()[0]


def respond(client, status, message):
    body = message.encode("utf-8")
    headers = (
        "HTTP/1.1 {}\r\nContent-Type: text/plain; charset=utf-8\r\n"
        "Content-Length: {}\r\nConnection: close\r\n\r\n"
    ).format(status, len(body))
    client.write(headers.encode() + body)


def read_request(client):
    request = bytearray()
    deadline = time.ticks_add(time.ticks_ms(), 2000)
    while b"\r\n\r\n" not in request:
        remaining = time.ticks_diff(deadline, time.ticks_ms())
        if remaining <= 0 or len(request) >= 2048:
            return []
        client.settimeout(remaining / 1000)
        chunk = client.recv(min(256, 2048 - len(request)))
        if not chunk:
            return []
        request.extend(chunk)
    return request.split(b"\r\n", 1)[0].split()


def subnet_address(ip, mask):
    return tuple(
        int(octet) & int(mask_octet)
        for octet, mask_octet in zip(ip.split("."), mask.split("."))
    )


def serve(wlan, ip, led, sensor):
    last_read = None
    temperature = None
    mask = wlan.ifconfig()[1]
    subnet = subnet_address(ip, mask)
    server = socket.socket()
    try:
        server.bind((ip, 80))
        server.listen(2)
        server.settimeout(2)
        print("ESP32 HTTP:", ip)
        while wlan.isconnected() and wlan.ifconfig()[0] == ip:
            try:
                client, peer = server.accept()
            except OSError as error:
                if error.args[0] == errno.ETIMEDOUT:
                    continue
                raise
            try:
                if subnet_address(peer[0], mask) != subnet:
                    continue
                fields = read_request(client)
                if len(fields) != 3:
                    respond(client, "400 Bad Request", "Niepoprawne zapytanie")
                    continue
                method, path, _ = fields
                if path in (b"/led/on", b"/led/off") and method == b"POST":
                    enabled = path == b"/led/on"
                    led.value(int(enabled == LED_ACTIVE_HIGH))
                    respond(client, "200 OK", "LED włączona" if enabled else "LED wyłączona")
                elif path == b"/temp" and method == b"GET":
                    now = time.ticks_ms()
                    if last_read is None or time.ticks_diff(now, last_read) >= 2000:
                        last_read = now
                        try:
                            sensor.measure()
                            temperature = sensor.temperature()
                        except OSError:
                            temperature = None
                    if temperature is None:
                        respond(client, "503 Service Unavailable", "Błąd odczytu DHT22")
                    else:
                        respond(client, "200 OK", "Temperatura: {:.1f} °C".format(temperature))
                elif path in (b"/led/on", b"/led/off", b"/temp"):
                    respond(client, "405 Method Not Allowed", "Nieprawidłowa metoda HTTP")
                else:
                    respond(client, "404 Not Found", "Nieznany endpoint")
            except OSError:
                pass
            finally:
                client.close()
    finally:
        server.close()


def main():
    network.WLAN(network.AP_IF).active(False)
    wlan = network.WLAN(network.STA_IF)
    led = Pin(LED_GPIO, Pin.OUT, value=int(not LED_ACTIVE_HIGH))
    sensor = dht.DHT22(Pin(DHT_GPIO))
    while True:
        try:
            ip = connect_wifi(wlan)
            serve(wlan, ip, led, sensor)
        except OSError as error:
            print("Błąd sieci:", error)
            time.sleep(3)


main()
