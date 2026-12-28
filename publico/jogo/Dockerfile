# OpenMU oficial + plugin da trava de versão + mercado do site + jogo e painel em português. Contexto: a raiz do repo (precisa do manifesto do launcher).
FROM munique/openmu:0.10.1@sha256:9df9ec309e6ae3dbeab1695f9923e6890c847db7ec8d4deb888927921599d3ab AS openmu

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
COPY --from=openmu /app /openmu
WORKDIR /src
COPY publico/jogo/trava/ .
RUN dotnet build -c Release -o /saida
WORKDIR /src/idioma
RUN dotnet build todas.proj
COPY publico/jogo/idioma-padrao/ /idioma-padrao/
RUN dotnet build /idioma-padrao -c Release -o /saida-padrao
COPY publico/jogo/mercado/ /mercado/
COPY publico/site/app/estatico/noticia-texto.js publico/site/app/estatico/cena.jpg publico/site/app/estatico/season6.jpg publico/site/app/estatico/faixa.jpg /mercado/noticias/
RUN dotnet build /mercado -c Release -o /saida-mercado

FROM openmu
# A imagem só conhece o inglês. Sem estes dados o servidor ignora o idioma da conta e responde em inglês.
USER root
RUN apk add --no-cache icu-data-full
USER 1000
COPY --from=build /saida/Fenrir.Trava.dll /app/plugins/
COPY --from=build /saida-idioma/pt/ /app/pt/
COPY --from=build /saida-padrao/Fenrir.IdiomaPadrao.dll /saida-mercado/Fenrir.Mercado.dll /app/
ENV DOTNET_STARTUP_HOOKS=/app/Fenrir.IdiomaPadrao.dll
# Lado do jogo do mercado do site: endereço novo na API e os comandos de Fenrir Coins.
ENV ASPNETCORE_HOSTINGSTARTUPASSEMBLIES=Fenrir.Mercado
COPY publico/site/app/estatico/atualizacao/versao.json /app/plugins/versao.json
