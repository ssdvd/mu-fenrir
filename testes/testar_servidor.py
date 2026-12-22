"""Teste de fumaça: fala o protocolo do MU com o servidor no ar (só biblioteca padrão).

Uso: python testes/testar_servidor.py [ip]
"""
import socket
import sys
import urllib.request

IP = sys.argv[1] if len(sys.argv) > 1 else "127.127.127.127"
PAINEL = "http://127.0.0.1:8090/"


def ler_exato(s, n):
    dados = b""
    while len(dados) < n:
        parte = s.recv(n - len(dados))
        if not parte:
            raise ConnectionError("o servidor fechou a conexão")
        dados += parte
    return dados


def ler_pacote(s):
    """C1/C3 têm tamanho de 1 byte; C2/C4 têm tamanho de 2 bytes."""
    inicio = ler_exato(s, 2)
    if inicio[0] in (0xC1, 0xC3):
        return inicio + ler_exato(s, inicio[1] - 2)
    assert inicio[0] in (0xC2, 0xC4), f"cabeçalho inesperado: {inicio.hex()}"
    inicio += ler_exato(s, 1)
    return inicio + ler_exato(s, int.from_bytes(inicio[1:3], "big") - 3)


def ler_resposta(s):
    """O connect server repete a saudação depois de informar um servidor; ignora."""
    while (pacote := ler_pacote(s)) == bytes.fromhex("c1040001"):
        pass
    return pacote


def testar_connect_server(porta):
    with socket.create_connection((IP, porta), 10) as s:
        s.settimeout(10)
        assert ler_pacote(s)[:4] == bytes.fromhex("c1040001"), "saudação inválida"
        s.sendall(bytes.fromhex("c104f406"))
        lista = ler_pacote(s)
        assert lista[3:5] == bytes.fromhex("f406"), lista.hex()
        total = int.from_bytes(lista[5:7], "big")
        assert total > 0, "nenhum game server na lista"
        ids = [int.from_bytes(lista[7 + 4 * i:9 + 4 * i], "little") for i in range(total)]
        destinos = []
        for id_servidor in ids:
            s.sendall(bytes.fromhex("c106f403") + id_servidor.to_bytes(2, "little"))
            info = ler_resposta(s)
            assert info[2:4] == bytes.fromhex("f403"), info.hex()
            ip = info[4:20].split(b"\0")[0].decode()
            destinos.append((ip, int.from_bytes(info[20:22], "little")))
    print(f"ok connect server {porta}: {destinos}")
    return destinos


def testar_game_server(ip, porta):
    assert ip == IP, f"servidor informa {ip}, esperado {IP}"
    with socket.create_connection((ip, porta), 10) as s:
        s.settimeout(10)
        pacote = ler_pacote(s)
        assert pacote[2:4] == bytes.fromhex("f100"), pacote.hex()
        versao = pacote[7:12].decode("ascii", "replace")
    print(f"ok game server {porta}: versão {versao}")


def testar_painel():
    with urllib.request.urlopen(PAINEL, timeout=15) as r:
        assert r.status == 200
        assert "/login" in r.url, f"painel abriu sem login: {r.url}"
    print("ok painel: exige login")


if __name__ == "__main__":
    destinos = {d for porta in (44405, 44406) for d in testar_connect_server(porta)}
    for destino in sorted(destinos):
        testar_game_server(*destino)
    with socket.create_connection((IP, 45980), 10):
        print("ok chat server 45980")
    testar_painel()
    print("TUDO OK")
