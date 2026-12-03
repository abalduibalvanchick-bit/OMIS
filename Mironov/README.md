# ОМИС ЛР2. Мониторинг аварий

Учебное настольное приложение на Python и PySide6. Оно отслеживает показания датчиков, обнаруживает превышение порогов и показывает ход реагирования. TimescaleDB хранит измерения, а RabbitMQ передаёт команды учебному шлюзу. Датчики, исполнительные устройства и вызов служб имитируются.

## Запуск

Понадобятся Python 3.10 или новее, графическая сессия и запущенный Docker с Compose. Команды приведены для Bash в Linux.

```bash
git clone https://github.com/abalduibalvanchick-bit/OMIS.git
cd OMIS/Mironov

read -rsp 'Пароль владельца БД: ' OMIS_OWNER_PASSWORD; echo
read -rsp 'Пароль приложения: ' PGPASSWORD; echo
read -rsp 'Пароль RabbitMQ: ' OMIS_BROKER_PASSWORD; echo
export OMIS_OWNER_PASSWORD PGPASSWORD OMIS_BROKER_PASSWORD
export PGHOST=127.0.0.1 PGPORT=55432 PGUSER=omis_app PGDATABASE=omis_lab2

docker compose up -d --build --wait &&
  python3 -m venv .venv &&
  .venv/bin/python -m pip install -r requirements.txt &&
  .venv/bin/python omis_stage6/main.py
```

При первом запуске задайте три непустых пароля. При повторном запуске используйте те же пароли для существующих томов. Остановить сервисы можно командой `docker compose stop`.

## Быстрая проверка

Войдите как диспетчер (`o.smirnov`, пароль `demo`). Выберите «Перегрев в цехе №2», нажмите «Учебная тревога» и дождитесь окончания выдержки. В «Ручном перехвате» видно состояние устройств и доставку команд через шлюз.

Другие учебные учётные записи с тем же паролем — `e.kuznetsova` (инженер), `i.volkov` (администратор), `a.belova` (аналитик).
