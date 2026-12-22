# OpenMU oficial + plugin da trava de versão. Contexto: a raiz do repo (precisa do manifesto do launcher).
FROM munique/openmu:0.10.1@sha256:9df9ec309e6ae3dbeab1695f9923e6890c847db7ec8d4deb888927921599d3ab AS openmu

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
COPY --from=openmu /app /openmu
WORKDIR /src
COPY publico/jogo/trava/ .
RUN dotnet build -c Release -o /saida

FROM openmu
COPY --from=build /saida/Munin.Trava.dll /app/plugins/
COPY publico/site/app/estatico/atualizacao/versao.json /app/plugins/versao.json
