#!/usr/bin/env python
"""
Точка запуска приложения «Художественная мастерская».

Обычный запуск (HTTP, режим разработки):
    python run.py

Запуск с HTTPS (для демонстрации Secure cookie):
    python run.py --https

Изменить порт:
    python run.py --port 8080
"""
import sys
import os


def generate_adhoc_cert(cert_dir):
    """
    Генерация самоподписанного сертификата через cryptography
    (библиотека уже установлена — новых зависимостей не требуется).
    """
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    import datetime

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, 'localhost'),
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.utcnow())
        .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365))
        .sign(key, hashes.SHA256())
    )

    cert_path = os.path.join(cert_dir, 'adhoc.crt')
    key_path = os.path.join(cert_dir, 'adhoc.key')

    with open(cert_path, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, 'wb') as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        ))

    return (cert_path, key_path)


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description='Художественная мастерская — запуск приложения',
    )
    parser.add_argument(
        '--https', action='store_true',
        help='Запуск с самоподписанным сертификатом (демонстрация Secure cookie)',
    )
    parser.add_argument('--port', type=int, default=5000)
    parser.add_argument('--host', default='127.0.0.1')
    args = parser.parse_args()

    from app import create_app

    app = create_app()

    if args.https:
        # Включаем флаг Secure для cookie (работает только по HTTPS)
        app.config['SESSION_COOKIE_SECURE'] = True
        app.config['APP_ENV'] = 'prod'

        cert_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), 'instance',
        )
        os.makedirs(cert_dir, exist_ok=True)

        cert_path = os.path.join(cert_dir, 'adhoc.crt')
        key_path = os.path.join(cert_dir, 'adhoc.key')

        if not (os.path.exists(cert_path) and os.path.exists(key_path)):
            print('Генерация самоподписанного сертификата...')
            generate_adhoc_cert(cert_dir)

        ssl_context = (cert_path, key_path)
        print(f'\n  HTTPS: https://{args.host}:{args.port}')
        print(f'  Браузер предупредит о недоверенном сертификате — это нормально.')
        print(f'  Нажмите «Дополнительно» → «Перейти на сайт».\n')
        app.run(
            host=args.host, port=args.port,
            ssl_context=ssl_context, debug=app.config['DEBUG'],
        )
    else:
        print(f'\n  HTTP: http://{args.host}:{args.port}\n')
        app.run(
            host=args.host, port=args.port,
            debug=app.config['DEBUG'],
        )


if __name__ == '__main__':
    main()
