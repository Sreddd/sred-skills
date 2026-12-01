# Sred Remote

Assistente de voz no iPhone que controla o PC com Windows. Esta pasta tem o **agente do PC** (fase 1 do MVP). O app iOS vem depois.

## Como funciona

```
iPhone ──(rede local, token)──► API local ──► lista fechada de ações ──► Windows
```

- O agente só executa ações de uma **lista fechada** (`sred_agent/actions.py`), com parâmetros validados.
- Apps e sites só abrem se estiverem na **sua lista** (`add-app` / `add-site`).
- Desligar, suspender, fechar janela e digitar texto pedem **confirmação** (uso único, expira em 30 s).
- Só aceita conexões da **rede local**, com **token** (só o hash fica salvo), **limite de requisições** (30/min) e **log de auditoria** em JSON, que não guarda o texto digitado.
- Nenhuma ação usa shell ou monta comando a partir do que o usuário falou.

## Rodando (Windows)

```powershell
cd sred-remote\agent
py -m venv .venv; .venv\Scripts\activate
pip install -e ".[qr,dev]"

python -m sred_agent add-app cs steam://rungameid/730
python -m sred_agent add-site netflix https://www.netflix.com
python -m sred_agent pair      # mostra o QR code e o link de pareamento
python -m sred_agent run       # sobe a API no IP da rede local, porta 8765
```

Na primeira execução, o Windows pergunta se libera a porta no firewall. Libere só para **redes privadas**.

Fora do Windows, o agente sobe em modo simulado: registra as ações, mas não executa nada.

## Testando sem o app iOS

Use o link mostrado pelo `pair` (parâmetro `t` = token):

```bash
curl -X POST http://<ip-do-pc>:8765/v1/say \
  -H "Authorization: Bearer <token>" -H "content-type: application/json" \
  -d '{"text": "próximo episódio"}'
```

Também dá para usar um **Atalho da Siri** com a ação "Obter conteúdo de URL" (POST, cabeçalho `Authorization`, corpo JSON `{"text": "<texto ditado>"}`).

## API

| Método | Rota | Corpo | Resposta |
| --- | --- | --- | --- |
| GET | `/v1/health` | sem corpo | status (não exige token) |
| GET | `/v1/actions` | sem corpo | ações, apps e sites disponíveis |
| POST | `/v1/actions` | `{"action": "volume.up", "params": {"steps": 3}}` | 200 ok · 202 precisa confirmar · 422 inválida |
| POST | `/v1/say` | `{"text": "abre o cs"}` | igual ao anterior; 422 se não entender |
| POST | `/v1/confirm` | `{"confirm_id": "..."}` | executa a ação pendente · 410 expirada |

## Frases reconhecidas (sem IA)

próximo episódio · pausa / continua · próximo / volta · tela cheia · aumenta/abaixa o volume (em N) · muta · abre <app ou site da lista> · fecha a janela · bloqueia · suspende · desliga o PC · digita <texto> · enter / esc / seta pra direita…

## Testes

```bash
cd sred-remote/agent && pytest
```

## Próximos passos

1. Testar o `WindowsBackend` num PC real (teclas de mídia, Shift+N, `os.startfile`).
2. Ícone na bandeja (pystray) e empacotar em `.exe` (PyInstaller), com assinatura de código.
3. Descoberta automática via mDNS.
4. App iOS (SwiftUI + Speech) lendo o QR de pareamento.
