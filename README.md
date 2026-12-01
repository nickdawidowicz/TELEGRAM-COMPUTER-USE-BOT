# Bot Telegram do komputera i ESP32

Uruchom bota na komputerze, którym chcesz sterować. Komputer łączy się z Telegramem przez Internet i z ESP32 przez domową sieć lokalną. Telefon może korzystać z Telegrama także poza domem.

| Komenda | Działanie |
| --- | --- |
| `/status` | Pokazuje użycie CPU, RAM-u i dysku systemowego. Pokazuje też temperatury udostępniane przez `psutil`, jeśli są dostępne. |
| `/wylacz` | Wyświetla przyciski **Tak** i **Nie**. Potwierdzenie jest jednorazowe i wygasa po 60 sekundach. |
| `/led_on` | Włącza LED na ESP32. |
| `/led_off` | Wyłącza LED na ESP32. |
| `/temp` | Odczytuje temperaturę otoczenia z DHT22. |

## ESP32 z MicroPythonem

1. Zainstaluj MicroPython dla swojego modelu płytki. [Instrukcja MicroPython dla ESP32](https://docs.micropython.org/en/latest/esp32/quickref.html).
2. Podłącz DHT22 do zasilania 3,3 V i wspólnej masy. Podłącz DATA do GPIO 4. Jeśli używasz czujnika bez modułu z rezystorem podciągającym, dodaj rezystor 4,7–10 kΩ między DATA a 3,3 V.
3. Skopiuj `esp32/wifi_config.example.py` do `esp32/wifi_config.py` i wpisz nazwę oraz hasło do domowego Wi-Fi. Przykład zakłada LED aktywną stanem wysokim na GPIO 2. Dopasuj piny i `LED_ACTIVE_HIGH` do płytki. Zewnętrzną LED podłącz przez rezystor, np. 330 Ω.
4. Wgraj `esp32/main.py` jako `main.py` oraz `esp32/wifi_config.py` jako `wifi_config.py` do katalogu głównego ESP32, np. za pomocą Thonny. Po restarcie odczytaj adres IP z konsoli szeregowej i wpisz go w `ESP32_IP`. Rezerwacja DHCP w routerze pozwoli zachować ten sam adres po restarcie.

ESP32 nasłuchuje na porcie 80 w domowej podsieci. Z komputera możesz sprawdzić `GET /temp`, `POST /led/on` i `POST /led/off`, podmieniając przykładowy adres na swój.

```bash
curl http://192.168.1.50/temp
curl -X POST http://192.168.1.50/led/on
curl -X POST http://192.168.1.50/led/off
```

## Bot na komputerze

1. Utwórz nowego bota poleceniem `/newbot` w rozmowie z `@BotFather`. Skopiuj `.env.example` do `.env` i uzupełnij `TELEGRAM_BOT_TOKEN` i `ESP32_IP`.
2. Zainstaluj zależności w Pythonie 3.10 lub nowszym. W Windows użyj `py -m venv .venv` i zamiast `.venv/bin/python` wpisuj `.venv\Scripts\python.exe`.

   ```bash
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

3. Jeśli nie znasz swojego ID, wyślij nowemu botowi wiadomość prywatną. Z katalogu projektu uruchom interpreter poleceniem `.venv/bin/python` (lub odpowiednikiem dla Windows), wklej poniższe linie, a potem zakończ interpreter przez `exit()`. Wpisz w `TELEGRAM_USER_ID` identyfikator przypisany do swojej wiadomości. [Telegram Bot API i metoda getUpdates](https://core.telegram.org/bots/api#getupdates).

   ```python
   from dotenv import dotenv_values
   import requests
   token = dotenv_values(".env")["TELEGRAM_BOT_TOKEN"]
   updates = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=10).json()
   messages = [u["message"] for u in updates.get("result", []) if "message" in u]
   print([(m["from"]["id"], m.get("text")) for m in messages if m["chat"]["type"] == "private"])
   ```

4. Uruchom `.venv/bin/python bot.py` na sterowanym komputerze. Wyślij botowi prywatnie `/status` oraz `/temp`. Przycisk **Nie** pozwala sprawdzić przebieg `/wylacz` bez wyłączania komputera.

## Wyłączanie komputera

- **Windows** — `shutdown.exe /s /t 0` zleca wyłączenie. `/s` oznacza wyłączenie, a `/t 0` ustawia zerowy czas oczekiwania. Konto uruchamiające bota musi mieć prawo do wyłączenia systemu. [Dokumentacja Microsoft](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/shutdown).
- **Linux z systemd** — `systemctl --no-ask-password poweroff` zleca wyłączenie przez systemd bez interaktywnego pytania o hasło. Uprawnienie zależy od systemu, sesji i ustawień polkit. Jeśli system odmówi, bot zgłosi błąd. [Dokumentacja systemd](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

## Bezpieczeństwo

Bot porównuje numeryczny identyfikator nadawcy z `TELEGRAM_USER_ID` przy każdej komendzie i każdym kliknięciu przycisku. Działa w rozmowie prywatnej, a potwierdzenie chroni przed przypadkowym wyłączeniem. Trzymaj token w lokalnym `.env`, a hasło Wi-Fi w lokalnym `wifi_config.py`.

Serwer HTTP na ESP32 przyjmuje połączenia z domowej podsieci. Urządzenia w tej podsieci mogą wywołać endpointy bezpośrednio. Trzymaj ESP32 w zaufanej sieci Wi-Fi i wyłącz przekierowanie portu 80 na ESP32 oraz dostęp do niego z sieci gościnnej. Bot łączy się z Telegramem wychodząco, więc zdalne sterowanie z telefonu nie wymaga otwierania portu w routerze.
