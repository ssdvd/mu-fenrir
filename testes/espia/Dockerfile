# Só o plugin de teste, sem servidor: o ensaio copia a dll para dentro do jogo do ensaio. Nunca vai para a imagem pública.
FROM munique/openmu:0.10.1@sha256:9df9ec309e6ae3dbeab1695f9923e6890c847db7ec8d4deb888927921599d3ab AS openmu

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
COPY --from=openmu /app /openmu
WORKDIR /src
COPY espia.csproj Espia.cs ./
RUN dotnet build -c Release -o /saida

FROM scratch
COPY --from=build /saida/Fenrir.Espia.dll /
