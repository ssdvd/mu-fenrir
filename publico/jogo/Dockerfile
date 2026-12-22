# OpenMU oficial + plugin da trava de versão + mensagens em português. Contexto: a raiz do repo (precisa do manifesto do launcher).
FROM munique/openmu:0.10.1@sha256:9df9ec309e6ae3dbeab1695f9923e6890c847db7ec8d4deb888927921599d3ab AS openmu

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
COPY --from=openmu /app /openmu
WORKDIR /src
COPY publico/jogo/trava/ .
RUN dotnet build -c Release -o /saida
WORKDIR /src/idioma
RUN dotnet build -c Release -o /saida-idioma

FROM openmu
# A imagem só conhece o inglês. Sem estes dados o servidor ignora o idioma da conta e responde em inglês.
USER root
RUN apk add --no-cache icu-data-full
USER 1000
COPY --from=build /saida/Fenrir.Trava.dll /app/plugins/
COPY --from=build /saida-idioma/pt/MUnique.OpenMU.GameLogic.resources.dll /app/pt/
COPY publico/site/app/estatico/atualizacao/versao.json /app/plugins/versao.json
