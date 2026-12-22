"""Конфигурация Gunicorn для production-сервиса музея."""

bind = '127.0.0.1:8000'
workers = 2
timeout = 60
graceful_timeout = 30
keepalive = 5
accesslog = '-'
errorlog = '-'
loglevel = 'info'
control_socket_disable = True
