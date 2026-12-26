# Teste das fases de itens, com o gerador de drops da mesma imagem do OpenMU que vai ao ar. Ver testes/ensaio-publico.sh.
FROM munique/openmu:0.10.1@sha256:9df9ec309e6ae3dbeab1695f9923e6890c847db7ec8d4deb888927921599d3ab AS openmu

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
COPY --from=openmu /app /openmu
WORKDIR /src
COPY fases.csproj Program.cs ./
# O sorteio das caixas, o das fitas e o do nível dos anéis são os dos plugins. O contexto "trava" é a pasta publico/jogo/trava.
COPY --from=trava Caixas.cs ConteudoDasCaixas.cs Fitas.cs AneisEPendentes.cs ./
RUN dotnet build -c Release -o /saida

FROM openmu
COPY --from=build /saida/ /app/
# O contexto "backup" é a pasta publico/backup.
COPY --from=backup fases.json /app/fases.json
ENTRYPOINT ["dotnet", "Fenrir.TesteFases.dll", "fases.json"]
