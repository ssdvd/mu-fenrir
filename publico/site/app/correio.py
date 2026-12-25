"""E-mails do site aos jogadores, pela caixa do suporte. Hoje só um: a recuperação de senha."""
import os
import smtplib
import ssl
import time
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from datetime import datetime, timezone
from html import escape

SERVIDOR = os.environ.get("SITE_EMAIL_SERVIDOR", "").strip() or "smtp.hostinger.com"
PORTA = int(os.environ.get("SITE_EMAIL_PORTA", "").strip() or 465)  # TLS desde o começo
CAIXA = os.environ.get("SITE_EMAIL", "").strip() or "suporte@mufenrironline.com.br"
SENHA = os.environ.get("SITE_EMAIL_SENHA", "").strip()  # sem ela a recuperação avisa que ainda não abriu


def ligado() -> bool:
    return bool(SENHA)


def recuperacao(para: str, links: list[tuple[str, str]], origem: str, minutos: int) -> EmailMessage:
    """`links` traz (usuário, endereço): o mesmo e-mail pode ter mais de uma conta, e cada uma tem o seu link."""
    varias = len(links) > 1
    assunto = "Crie uma senha nova no MU Fenrir"
    abertura = ("Recebemos um pedido para recuperar o acesso às contas cadastradas com este e-mail. Escolha qual delas vai ganhar uma senha nova."
                if varias else "Recebemos um pedido para recuperar o acesso à conta cadastrada com este e-mail.")
    prazo = f"{'Cada link vale' if varias else 'O link vale'} por {minutos} minutos e serve uma vez só. Saia do jogo antes de trocar a senha."
    ignore = "Não foi você? Ignore este e-mail: a senha continua a mesma. A equipe nunca pede a sua senha."

    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = assunto, f"MU Fenrir <{CAIXA}>", para
    m["Date"], m["Message-ID"] = format_datetime(datetime.now(timezone.utc)), make_msgid(domain=CAIXA.split("@")[1])
    m["Auto-Submitted"] = "auto-generated"
    m.set_content("\n\n".join([assunto, abertura, *(f"Conta {usuario}:\n{link}" for usuario, link in links), prazo, ignore, f"MU Fenrir\n{origem}"]) + "\n")

    letra = "font-family:Figtree,'Segoe UI',Helvetica,Arial,sans-serif"
    contas = "".join(f"""
<tr><td style="padding:0 32px 14px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#181e2b" style="background:#181e2b;border:1px solid #262e3e;border-radius:6px"><tr><td style="padding:18px 20px 20px;{letra}">
<p style="margin:0 0 14px;font-size:17px;line-height:1.4;color:#98a2b4">Conta <b style="color:#f1ede6">{escape(usuario)}</b></p>
<table role="presentation" cellpadding="0" cellspacing="0"><tr><td bgcolor="#cc3a20" style="background:#cc3a20;border-radius:4px"><a href="{escape(link)}" style="display:inline-block;padding:14px 28px;{letra};font-size:17px;font-weight:700;color:#ffffff;text-decoration:none">Criar senha nova</a></td></tr></table>
<p style="margin:14px 0 0;font-size:14px;line-height:1.5;color:#98a2b4">Se o botão não abrir, copie este endereço no navegador:<br><a href="{escape(link)}" style="color:#ccd2dc;word-break:break-all">{escape(link)}</a></p>
</td></tr></table></td></tr>""" for usuario, link in links)
    m.add_alternative(f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="color-scheme" content="dark"><title>{assunto}</title></head>
<body bgcolor="#07090f" text="#ccd2dc" link="#f1ede6" style="margin:0;padding:0;background:#07090f;color:#ccd2dc">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#07090f" style="background:#07090f"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#0f131d" style="max-width:560px;background:#0f131d;border:1px solid #262e3e;border-radius:6px">
<tr><td bgcolor="#07090f"><a href="{escape(origem)}/"><img src="{escape(origem)}/capa.jpg?v=10" width="560" alt="MU Fenrir" style="display:block;width:100%;height:auto;border:0;border-radius:6px 6px 0 0;{letra};font-size:32px;color:#f1ede6;text-align:center"></a></td></tr>
<tr><td style="padding:28px 32px 20px;{letra}">
<h1 style="margin:0 0 12px;font-size:26px;line-height:1.2;color:#f1ede6">{assunto}</h1>
<p style="margin:0;font-size:16px;line-height:1.6;color:#ccd2dc">{abertura}</p></td></tr>{contas}
<tr><td style="padding:8px 32px 28px;{letra};font-size:15px;line-height:1.6;color:#ccd2dc">
<p style="margin:0 0 12px">{prazo}</p>
<p style="margin:0;color:#98a2b4">{ignore}</p></td></tr>
</table>
<p style="margin:18px 0 0;{letra};font-size:14px;color:#98a2b4">Precisa de ajuda? Responda a este e-mail.</p>
</td></tr></table></body></html>
""", subtype="html")
    return m


def enviar(mensagem: EmailMessage) -> bool:
    """Tenta duas vezes. No registro entra só o tipo do erro: a resposta do servidor pode repetir o endereço do jogador."""
    for vez in range(2):
        try:
            with smtplib.SMTP_SSL(SERVIDOR, PORTA, timeout=20, context=ssl.create_default_context()) as s:
                s.login(CAIXA, SENHA)
                s.send_message(mensagem)
            return True
        except (smtplib.SMTPException, OSError) as erro:
            print("e-mail:", type(erro).__name__, getattr(erro, "smtp_code", ""), flush=True)
            if isinstance(erro, (smtplib.SMTPAuthenticationError, smtplib.SMTPRecipientsRefused)):
                break
            if not vez:
                time.sleep(5)
    return False
