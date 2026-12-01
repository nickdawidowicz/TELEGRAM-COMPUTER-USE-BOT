from ipaddress import IPv4Address, IPv4Network

import requests


HOME_NETWORKS = tuple(
    IPv4Network(network)
    for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)

COMMANDS = {
    "led_on": ("POST", "/led/on"),
    "led_off": ("POST", "/led/off"),
    "temp": ("GET", "/temp"),
}


def validate_ip(value: str) -> IPv4Address:
    address = IPv4Address(value)
    if not any(address in network for network in HOME_NETWORKS):
        raise ValueError("ESP32_IP musi być prywatnym adresem IPv4 sieci domowej.")
    return address


def send_command(address: IPv4Address, command: str) -> str:
    method, path = COMMANDS[command]
    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.request(
                method, f"http://{address}{path}", timeout=(2, 4), allow_redirects=False
            )
            if response.status_code == 503 and command == "temp":
                return "ESP32 nie może odczytać temperatury. Sprawdź czujnik."
            if response.status_code != 200:
                return f"ESP32 zwróciło błąd HTTP {response.status_code}."
            return response.text.strip()[:500] or "ESP32 zwróciło pustą odpowiedź."
    except (requests.Timeout, requests.ConnectionError):
        return "ESP32 nie odpowiada. Sprawdź zasilanie, Wi-Fi i adres IP w .env."
    except requests.RequestException:
        return "Nie udało się odczytać odpowiedzi ESP32."
