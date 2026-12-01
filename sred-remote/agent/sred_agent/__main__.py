"""Linha de comando do agente.

  python -m sred_agent pair                 gera um token novo e mostra o QR code de pareamento
  python -m sred_agent run                  sobe a API local
  python -m sred_agent add-app <nome> <alvo>    ex.: add-app "cs" steam://rungameid/730
  python -m sred_agent add-site <nome> <url>    ex.: add-site "netflix" https://www.netflix.com
  python -m sred_agent list                 mostra apps e sites permitidos
"""

from __future__ import annotations

import argparse
import logging
import socket
import sys
from urllib.parse import urlencode

from .audit import AuditLog
from .config import Config, ConfigError, config_dir, validate_app_target, validate_name, validate_site_url
from .security import hash_token, new_token


def lan_ip() -> str:
    """IP do PC na rede local. Não envia pacotes: só consulta a tabela de rotas."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def cmd_pair(cfg: Config) -> None:
    token = new_token()
    cfg.token_sha256 = hash_token(token)
    path = cfg.save()
    payload = "sredremote://pair?" + urlencode({"h": lan_ip(), "p": cfg.port, "t": token})
    print("Escaneie com o app Sred Remote no iPhone:\n")
    try:
        import qrcode

        qr = qrcode.QRCode(border=1)
        qr.add_data(payload)
        qr.print_ascii(invert=True)
    except ImportError:
        print("(instale 'qrcode' para ver o QR no terminal: pip install qrcode)")
    print(f"\nOu digite manualmente:\n  {payload}\n")
    print("Este token não será mostrado de novo. Parear de novo invalida o celular antigo.")
    print(f"Config salva em {path}")


def cmd_run(cfg: Config, host: str | None) -> None:
    import uvicorn

    from .executor import default_backend
    from .server import create_app

    if cfg.token_sha256 is None:
        sys.exit("Ainda não pareado. Rode primeiro: python -m sred_agent pair")
    bind = host or lan_ip()
    audit = AuditLog(config_dir() / "audit.log")
    app = create_app(cfg, default_backend(), audit)
    print(f"Sred Remote ouvindo em http://{bind}:{cfg.port} (só rede local)")
    uvicorn.run(app, host=bind, port=cfg.port, log_level="warning", server_header=False)


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(prog="sred-agent", description="Agente do PC do Sred Remote")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pair", help="gera token e QR de pareamento")
    run = sub.add_parser("run", help="sobe a API local")
    run.add_argument("--host", help="IP para escutar (padrão: IP da rede local)")
    a = sub.add_parser("add-app", help="permite abrir um app ou jogo")
    a.add_argument("name")
    a.add_argument("target")
    s = sub.add_parser("add-site", help="permite abrir um site")
    s.add_argument("name")
    s.add_argument("url")
    sub.add_parser("list", help="mostra apps e sites permitidos")
    args = ap.parse_args(argv)

    try:
        cfg = Config.load()
        if args.cmd == "pair":
            cmd_pair(cfg)
        elif args.cmd == "run":
            cmd_run(cfg, args.host)
        elif args.cmd == "add-app":
            cfg.apps[validate_name(args.name.lower())] = validate_app_target(args.target)
            print(f"App adicionado. Config: {cfg.save()}")
        elif args.cmd == "add-site":
            cfg.sites[validate_name(args.name.lower())] = validate_site_url(args.url)
            print(f"Site adicionado. Config: {cfg.save()}")
        elif args.cmd == "list":
            print("Apps:", cfg.apps or "(nenhum)")
            print("Sites:", cfg.sites or "(nenhum)")
    except ConfigError as exc:
        sys.exit(f"Erro de configuração: {exc}")


if __name__ == "__main__":
    main()
